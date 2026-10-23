#!/usr/bin/env python3
"""Generate public demo data from an invented fixed-seed simulation.

Never opens company workbooks, private marts, or existing dashboard data.
Distribution choices are invented, not fitted to any company population.
"""
from pathlib import Path
import argparse,hashlib,json
import numpy as np
import pandas as pd
import export_dashboard_data as ex
from synthetic_member_history import build_synthetic_source_demo

ROOT=Path(__file__).resolve().parents[1]
SEED=94731
LABEL='SYNTHETIC: fictional demonstration; no company or customer data'

def segment(loan,field):
    rows=[]
    for value,g in loan.groupby(field):
        amount=float(g.loan_amount.sum());principal=float(g.principal_repaid.sum())
        rows.append({field:value,'segment_field':field,'segment_value':value,'borrower_count':g.borrower_id.nunique(),'loan_count':len(g),'total_disbursed':amount,'principal_repaid':principal,'estimated_remaining_principal':float(g.estimated_remaining_principal.sum()),'principal_repayment_rate':principal/amount,'late_payment_rate':float(g.has_late_payment.mean()),'penalty_loan_rate':float(g.has_penalty.mean()),'average_loan_size':float(g.loan_amount.mean()),'average_days_late':float(g.average_days_late.mean())})
    return pd.DataFrame(rows)

def generate(output):
    rng=np.random.default_rng(SEED);cutoff=pd.Timestamp('2025-12-31');rows=[]
    n_loans=480;n_members=320
    members=list(range(n_members))+rng.integers(0,n_members,n_loans-n_members).tolist()
    counts=pd.Series(members).value_counts().to_dict()
    for i,member in enumerate(members):
        product=str(rng.choice(['KF','KM','BREG']));term=3 if product=='BREG' else int(rng.choice([6,12,18]))
        amount=int(rng.integers(6,121))*125000
        date=pd.Timestamp('2024-01-01')+pd.Timedelta(days=int(rng.integers(0,685)))
        category=['Agriculture (demo)','Retail (demo)','Services (demo)','Manufacturing (demo)','Needs review (demo)'][member%5]
        activity=[];remaining=amount
        for period in range(1,term+1):
            due=date+pd.DateOffset(months=period);delay=int(rng.choice([-5,0,0,3,12] if period==1 else [-5,0,0,0,3,12,35,65]));receipt=max(date,due+pd.Timedelta(days=delay))
            if receipt>cutoff:continue
            if period>1 and rng.random()<.09:continue
            principal=min(remaining,round(amount/term)) if product=='KF' else remaining if period==term else 0
            remaining-=principal;interest=round(amount*.012) if product!='BREG' or period==term else 0;penalty=2500*max(delay,0) if delay>10 else 0
            activity.append({'borrower_id':f'DEMO-M{member:04d}','loan_id':f'DEMO-L{i:05d}','loan_date':date,'loan_type':product,'loan_amount':amount,'payment_date':receipt,'due_date':due,'days_late':max(delay,0),'installment_id':f'DEMO-T{i:05d}-{period:02d}','principal_paid':principal,'interest_paid':interest,'penalty_paid':penalty,'total_paid':principal+interest+penalty,'village':f'Demo Village {member%12+1:02d}','district':f'Demo District {member%4+1:02d}','city_regency':f'Demo Region {member%2+1:02d}','gender':['Female','Male','Unknown / Missing'][member%3],'age_band':['20-29','30-39','40-49','50-59','60+'][member%5],'occupation_category':category,'borrower_loan_count':counts[member],'repeat_borrower_flag':counts[member]>1,'loan_month_year':date.strftime('%Y-%m'),'payment_month_year':receipt.strftime('%Y-%m'),'late_payment_flag':delay>0,'has_penalty_flag':penalty>0,'needs_occupation_review':category=='Needs review (demo)'})
        if not activity:raise AssertionError('Every invented loan needs a demo observation')
        paid=sum(r['principal_paid'] for r in activity)
        for r in activity:r.update(estimated_remaining_principal=amount-paid,principal_repayment_rate=paid/amount,paid_off_flag=amount-paid==0)
        rows.extend(activity)
    cleaned=pd.DataFrame(rows);loan=ex.build_loan_level(cleaned);loan,_,_=ex.attach_display_ids(loan)
    loan.loan_display_id=loan.loan_display_id.str.replace('Loan_','SyntheticLoan_',regex=False);loan.borrower_display_id=loan.borrower_display_id.str.replace('Borrower_','SyntheticBorrower_',regex=False)
    product=ex.add_penalty_rates(segment(loan,'loan_type').drop(columns='penalty_loan_rate'),loan)
    monthly=ex.build_monthly(cleaned,loan,pd.DataFrame({'loan_month_year':sorted(cleaned.loan_month_year.unique())}),pd.DataFrame({'payment_month_year':sorted(cleaned.payment_month_year.unique())}))
    collection=ex.build_collection_priorities(loan);summary=ex.build_summary(cleaned,loan,product,['Generated synthetic records'])
    summary['metadata'].update(source_workbook='Synthetic generator; seed 94731; no workbook read',exported_at='2025-12-31T00:00:00',data_classification=LABEL,privacy_note='All records are invented: identifiers, places, dates, amounts and profiles.',latest_month_partial_note='Synthetic observation cutoff: 2025-12-31.')
    repeat_count=sum(c>1 for c in counts.values())
    repeats=pd.DataFrame([{'section':'repeat_borrower_summary','metric':k,'value':v} for k,v in {'borrower_count':n_members,'repeat_borrower_count':repeat_count,'repeat_borrower_rate':repeat_count/n_members,'average_loans_per_borrower':n_loans/n_members}.items()])
    demos=pd.concat([segment(loan,f) for f in ['gender','age_band','occupation_category']],ignore_index=True)
    borrowers=ex.build_borrower_segments(loan,repeats,demos,pd.DataFrame(),pd.DataFrame())
    geo={name:ex.records(segment(loan,field)) for name,field in [('district_summary','district'),('village_summary','village'),('city_regency_summary','city_regency')]};geo.update(ranked_views=[],collection_priority_top_districts=collection['top_districts_high_priority'])
    occ=segment(loan,'occupation_category');rules=[]
    for r in ex.records(occ):rules.append({**r,'occupation_standardization_rule':'Invented category assignment','needs_occupation_review':r['occupation_category']=='Needs review (demo)','raw_value_count':1,'source_rows':r['loan_count'],'source_member_count':r['borrower_count']})
    occupation={'category_summary':ex.records(occ),'top_views':[],'values_needing_review':[{'occupation_raw':'DEMO_UNMAPPED_LABEL','occupation_clean':'DEMO_UNMAPPED_LABEL','occupation_category':'Needs review (demo)','borrower_count':int(loan.loc[loan.needs_occupation_review,'borrower_id'].nunique()),'loan_count':int(loan.needs_occupation_review.sum()),'needs_occupation_review':True}],'standardization_rule_summary':rules,'methodology_note':'All occupation labels and distributions are invented for this demonstration.'}
    quality={'summary_cards':{'data_quality_warning_count':1,'member_quality_warning_count':0,'balance_validation_issue_count':0,'data_dictionary_columns':len(cleaned.columns)},'data_quality_report':[{'category':'Synthetic provenance','check':'No company source read','value':'PASS','severity':'info','notes':'Generated from seed94731 without private inputs.'},{'category':'Demonstration','check':'Invented unmapped occupation','value':int(loan.needs_occupation_review.sum()),'severity':'warning','notes':'Illustrates a review queue, not a company exception.'}],'member_data_quality':[{'quality_check':'Fictional member universe','value':n_members,'severity':'info','explanation':'Generated identifiers and profiles only.'}],'loan_balance_validation_summary':[{'validation_check':'Synthetic principal identity','issue_count':0,'severity':'info','explanation':'Original minus generated principal equals remaining.'}],'data_dictionary':[{'column_name':c,'description':'Synthetic demonstration field','data_type':str(cleaned[c].dtype)} for c in cleaned.columns if c not in ['borrower_id','loan_id']],'automation_log':[{'timestamp':'2025-12-31T00:00:00','history_file':'Generated in memory','member_file':'Generated in memory','output_file':'dashboard/public/data/*.json','rows_processed':len(cleaned),'data_quality_warning_count':1}],'privacy_controls':[LABEL,'Generator never reads company workbooks, databases or existing data files.','Invented places use Demo prefixes; display identifiers use Synthetic prefixes.']}
    definitions={'definitions':[{'kpi_name':'total_disbursed','calculation':'Count fictional original amount once per generated loan','notes_limitations':LABEL},{'kpi_name':'estimated_remaining_principal','calculation':'Fictional original minus generated principal receipts','notes_limitations':'Demonstrates a derivation, not an official balance.'},{'kpi_name':'late_loan_rate','calculation':'Loans with any positive invented delay / generated loans','notes_limitations':'No current arrears or default interpretation.'}]}
    assumptions={'assumptions':[{'topic':'Synthetic data','assumption_or_limitation':LABEL},{'topic':'No calibration','assumption_or_limitation':'Counts, amounts, dates, places and distributions are invented rather than estimated from company data.'},{'topic':'Collection rules','assumption_or_limitation':'Heuristic demonstration only, not a validated credit score.'}],'estimated_remaining_principal_definition':'Fictional original principal minus generated principal receipts.','latest_month_partial_note':'Synthetic cutoff: 2025-12-31.'}
    payloads={'portfolio_summary.json':summary,'monthly_trends.json':monthly,'loan_type_performance.json':{'note':'Illustrative product codes in a synthetic sample.','scorecard':ex.records(product)},'collection_priorities.json':collection,'borrower_segments.json':borrowers,'geography_summary.json':geo,'occupation_summary.json':occupation,'data_quality_summary.json':quality,'kpi_definitions.json':definitions,'assumptions.json':assumptions}
    payloads['source_integration_demo.json']=build_synthetic_source_demo(cleaned)
    output.mkdir(parents=True,exist_ok=True)
    for name,payload in payloads.items():payload['data_classification']=LABEL;ex.write_json(output/name,payload)
    checks={'loan_count':len(loan)==n_loans,'borrower_count':loan.borrower_id.nunique()==n_members,'principal_identity':abs(summary['kpis']['total_disbursed']-summary['kpis']['principal_repaid']-summary['kpis']['estimated_remaining_principal'])<.01,'monthly_principal_tie':abs(sum(r['principal_paid'] for r in monthly['repayment_segments'])-summary['kpis']['principal_repaid'])<.01,'monthly_disbursement_tie':abs(sum(r['total_disbursed'] for r in monthly['disbursement_segments'])-summary['kpis']['total_disbursed'])<.01,'product_disbursement_tie':abs(product.total_disbursed.sum()-summary['kpis']['total_disbursed'])<.01,'collection_population_tie':len(collection['loans'])==n_loans,'all_ids_synthetic':all(r['loan_display_id'].startswith('SyntheticLoan_') and r['borrower_display_id'].startswith('SyntheticBorrower_') for r in collection['loans']),'all_places_fictional':all(r['district'].startswith('Demo District ') for r in collection['loans'])}
    checks={k:bool(v) for k,v in checks.items()}
    if not all(checks.values()):raise AssertionError(checks)
    manifest={'data_classification':LABEL,'generator':'scripts/generate_synthetic_demo.py','seed':SEED,'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'company_inputs_read':False,'calibrated_to_company_data':False,'kpis':summary['kpis'],'checks':checks,'files_sha256':{name:hashlib.sha256((output/name).read_bytes()).hexdigest() for name in payloads}}
    ex.write_json(output/'synthetic_manifest.json',manifest)
    print(json.dumps({'synthetic_loans':n_loans,'synthetic_borrowers':n_members,'synthetic_activity_rows':len(cleaned),'checks_passed':sum(checks.values()),'output':str(output)}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',type=Path,default=ROOT/'dashboard/public/data');args=parser.parse_args();generate(args.output_dir.resolve())
