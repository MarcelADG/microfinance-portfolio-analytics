"""Source integration methods demonstrated using generated records only.

Inputs are the in-memory fictional sample created by generate_synthetic_demo.
No company sources, company metrics, fitted parameters or private paths are read.
"""
from pathlib import Path
import hashlib,sqlite3
import pandas as pd

LABEL='SYNTHETIC: independently invented source-integration scenario'
ROOT=Path(__file__).resolve().parents[1]
SQL=ROOT/'sql/07_source_integration_demo.sql'

def records(frame):
    return [{k:(None if pd.isna(v) else v.item() if hasattr(v,'item') else v) for k,v in row.items()} for row in frame.to_dict('records')]

def build_synthetic_source_demo(generated):
    """Reconcile deliberately different extracts of the invented sample.

    The fixed scenario dates and injected revision are teaching fixtures, not
    estimates of an institution's reporting conventions or exception rates.
    """
    source=generated[['installment_id','loan_id','borrower_id','loan_date','payment_date','loan_type','loan_amount','principal_paid','total_paid']].copy()
    source=source.rename(columns={'installment_id':'transaction_key','loan_id':'loan_key','borrower_id':'member_key','loan_date':'origination_date','payment_date':'receipt_date','loan_type':'product','loan_amount':'original_principal_idr','principal_paid':'principal_idr','total_paid':'signed_cash_idr'})
    source['transaction_key']=['SyntheticActivity_'+str(i+1).zfill(6) for i in range(len(source))]
    # Match the existing dashboard's generated display-ID mapping, so a loan
    # keeps the same fictional identifier across the baseline and this scenario.
    loan_map={key:f'SyntheticLoan_{i:06d}' for i,key in enumerate(sorted(source.loan_key.unique()),1)}
    member_map={key:f'SyntheticBorrower_{i:06d}' for i,key in enumerate(sorted(source.member_key.unique()),1)}
    source['loan_key']=source.loan_key.map(loan_map)
    source['member_key']=source.member_key.map(member_map)
    legacy_cutoff=pd.Timestamp('2025-06-30');incoming_start=pd.Timestamp('2025-05-01');cutoff=pd.Timestamp('2025-12-31')
    legacy=source[source.receipt_date.le(legacy_cutoff)].copy()
    incoming=source[source.origination_date.ge(incoming_start)&source.receipt_date.le(cutoff)].copy()
    # Controlled test fixture: one observed activity changes loan assignment.
    # Choose an invented loan having exactly one key repeated across extracts.
    overlap=incoming[incoming.transaction_key.isin(set(legacy.transaction_key))]
    counts=overlap.groupby('loan_key').size();candidates=counts[counts.eq(1)].index.tolist()
    if not candidates:raise AssertionError('Synthetic revision fixture needs one repeated key')
    revised=candidates[0]
    incoming.loc[incoming.loan_key.eq(revised),'loan_key']=revised+'_CandidateAlias'
    for frame in [legacy,incoming]:
        for col in ['origination_date','receipt_date']:frame[col]=frame[col].dt.strftime('%Y-%m-%d')
    con=sqlite3.connect(':memory:')
    legacy.to_sql('demo_legacy_activity',con,index=False);incoming.to_sql('demo_incoming_activity',con,index=False)
    pd.DataFrame([{'legacy_cutoff':legacy_cutoff.strftime('%Y-%m-%d'),'incoming_origin_start':incoming_start.strftime('%Y-%m-%d'),'incoming_cutoff':cutoff.strftime('%Y-%m-%d')}]).to_sql('demo_parameters',con,index=False)
    con.executescript(SQL.read_text())
    tables={name:pd.read_sql_query('SELECT * FROM '+name,con) for name in ['demo_source_summary','demo_reconciliation','demo_quarantine','demo_prior_book_coverage','demo_fixed_cohort_horizons','demo_cohort_eligibility']}
    r=tables['demo_reconciliation'].iloc[0]
    fixed=tables['demo_fixed_cohort_horizons'];q=[]
    def check(name,actual,expected,tolerance=0):q.append({'check':name,'observed':float(actual),'expected':float(expected),'passed':abs(float(actual)-float(expected))<=tolerance})
    check('Legacy source keys unique',legacy.transaction_key.nunique(),len(legacy));check('Incoming source keys unique',incoming.transaction_key.nunique(),len(incoming))
    check('Incoming dispositions partition source',r.exact_repeats+r.quarantined_revisions+r.new_keys,len(incoming))
    check('Canonical row identity',r.canonical_rows,len(legacy)+r.new_keys)
    check('Controlled reassignment detected',r.quarantined_revisions,1)
    check('Canonical principal identity',r.canonical_principal_idr,r.legacy_principal_idr+r.admitted_principal_idr,.01)
    check('Naive append duplication measured',r.naive_append_principal_idr-r.canonical_principal_idr,r.overlap_principal_idr,.01)
    check('Same source ingested again admits zero rows',con.execute('SELECT COUNT(*) FROM demo_incoming_activity i WHERE NOT EXISTS(SELECT 1 FROM demo_canonical_activity c WHERE c.transaction_key=i.transaction_key)').fetchone()[0],0)
    check('Common eligible sample size across horizons',fixed.groupby('product').eligible_loans.nunique().max(),1)
    check('Common original-principal denominator across horizons',fixed.groupby('product').eligible_original_principal_idr.nunique().max(),1)
    check('Both conflict aliases excluded',con.execute('SELECT COUNT(*) FROM demo_fixed_eligible_loans f JOIN demo_affected_loans a USING(loan_key)').fetchone()[0],0)
    # Independent boundary fixture: include receipt ages 0 and30, exclude -1 and31.
    check('Calendar window includes day0 and dayH',con.execute('WITH events(age,principal) AS(VALUES(-1,100),(0,11),(30,27),(31,200)) SELECT SUM(principal) FROM events WHERE age>=0 AND age<=30').fetchone()[0],38)
    check('No calendar-immature fixed-cohort loans',con.execute("SELECT COUNT(*) FROM demo_fixed_eligible_loans WHERE date(origination_date,'+90 days')>(SELECT incoming_cutoff FROM demo_parameters)").fetchone()[0],0)
    if not all(x['passed'] for x in q):raise AssertionError(q)
    payload={'data_classification':LABEL,'scenario':{'input':'Generated fictional records only; no private files opened','base_generator_seed':94731,'legacy_receipt_cutoff':'2025-06-30','incoming_origination_start':'2025-05-01','incoming_receipt_cutoff':'2025-12-31','injected_fixture':'One incoming key is deliberately reassigned to a candidate loan alias. This is an invented test case.','independence':'Scenario dates and record distributions are invented; no company data or statistics calibrated the sample.','sql_file':'sql/07_source_integration_demo.sql','sql_sha256':hashlib.sha256(SQL.read_bytes()).hexdigest(),'methods_module_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},'source_summary':records(tables['demo_source_summary']),'reconciliation':records(tables['demo_reconciliation'])[0],'quarantine':records(tables['demo_quarantine']),'prior_book_coverage':records(tables['demo_prior_book_coverage']),'fixed_cohort_horizons':records(fixed),'cohort_eligibility':records(tables['demo_cohort_eligibility']),'checks':q,'decisions':['Keep the earlier observed version, ignore exact repeats, quarantine changed incoming versions and admit genuinely new keys.','A candidate loan alias requires source-owner review. Exclude both affected identifiers from cohort analysis until resolved.','An incoming origination slice cannot establish a latest balance for the older book. Coverage figures refer to the synthetic earlier snapshot.','Use one common 90-day-eligible observed loan sample for day30/day60/day90 comparisons. Day0 through dayH are inclusive.','These are recorded principal-receipt ratios in an invented observed sample, not contractual arrears, default probabilities or causal product comparisons.']}
    con.close();return payload
