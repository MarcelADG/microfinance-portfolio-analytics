-- SYNTHETIC demonstration. Tables are supplied from an invented in-memory sample.
-- No company data, metrics or operational definitions are embedded here.
CREATE TABLE demo_quarantine AS
SELECT i.transaction_key,l.loan_key legacy_loan_key,i.loan_key incoming_loan_key,
 i.principal_idr,i.signed_cash_idr,'loan assignment changed; retain earlier version and review both aliases' disposition
FROM demo_incoming_activity i JOIN demo_legacy_activity l USING(transaction_key)
WHERE i.loan_key<>l.loan_key OR i.member_key<>l.member_key OR i.origination_date<>l.origination_date
 OR i.receipt_date<>l.receipt_date OR i.product<>l.product OR i.original_principal_idr<>l.original_principal_idr
 OR i.principal_idr<>l.principal_idr OR i.signed_cash_idr<>l.signed_cash_idr;
CREATE TABLE demo_affected_loans AS
SELECT legacy_loan_key loan_key FROM demo_quarantine UNION SELECT incoming_loan_key FROM demo_quarantine;
CREATE TABLE demo_new_activity AS
SELECT i.* FROM demo_incoming_activity i WHERE NOT EXISTS(SELECT 1 FROM demo_legacy_activity l WHERE l.transaction_key=i.transaction_key);
CREATE TABLE demo_canonical_activity AS
SELECT * FROM demo_legacy_activity UNION ALL SELECT * FROM demo_new_activity;
CREATE TABLE demo_reconciliation AS
SELECT (SELECT COUNT(*) FROM demo_legacy_activity) legacy_rows,
 (SELECT COUNT(*) FROM demo_incoming_activity) incoming_rows,
 (SELECT COUNT(*) FROM demo_incoming_activity i JOIN demo_legacy_activity l USING(transaction_key)) overlap_keys,
 (SELECT COUNT(*) FROM demo_incoming_activity i JOIN demo_legacy_activity l USING(transaction_key))-(SELECT COUNT(*) FROM demo_quarantine) exact_repeats,
 (SELECT COUNT(*) FROM demo_quarantine) quarantined_revisions,
 (SELECT COUNT(*) FROM demo_new_activity) new_keys,
 (SELECT COUNT(*) FROM demo_canonical_activity) canonical_rows,
 (SELECT SUM(principal_idr) FROM demo_legacy_activity) legacy_principal_idr,
 (SELECT SUM(principal_idr) FROM demo_new_activity) admitted_principal_idr,
 (SELECT SUM(principal_idr) FROM demo_canonical_activity) canonical_principal_idr,
 (SELECT SUM(principal_idr) FROM demo_legacy_activity)+(SELECT SUM(principal_idr) FROM demo_incoming_activity) naive_append_principal_idr,
 (SELECT SUM(i.principal_idr) FROM demo_incoming_activity i JOIN demo_legacy_activity l USING(transaction_key)) overlap_principal_idr,
 (SELECT SUM(i.signed_cash_idr) FROM demo_incoming_activity i JOIN demo_legacy_activity l USING(transaction_key)) overlap_signed_cash_idr;
CREATE TABLE demo_source_summary AS
SELECT 'Synthetic earlier extract' source,COUNT(*) activities,COUNT(DISTINCT loan_key) loan_identifiers,
 MIN(origination_date) origination_min,MAX(origination_date) origination_max,MAX(receipt_date) receipt_cutoff FROM demo_legacy_activity
UNION ALL SELECT 'Synthetic incoming extract',COUNT(*),COUNT(DISTINCT loan_key),MIN(origination_date),MAX(origination_date),MAX(receipt_date) FROM demo_incoming_activity;
CREATE TABLE demo_prior_book_coverage AS
WITH earlier AS(
 SELECT loan_key,MAX(original_principal_idr)-SUM(principal_idr) earlier_derived_remaining_idr
 FROM demo_legacy_activity GROUP BY loan_key
)
SELECT CASE WHEN EXISTS(SELECT 1 FROM demo_incoming_activity i WHERE i.loan_key=e.loan_key) THEN 'Identifier present in incoming' ELSE 'Identifier absent from incoming' END coverage,
 COUNT(*) earlier_positive_remaining_loan_ids,SUM(earlier_derived_remaining_idr) earlier_derived_remaining_idr
FROM earlier e WHERE earlier_derived_remaining_idr>.01 GROUP BY 1;
CREATE TABLE demo_incoming_loans AS
SELECT loan_key,MIN(member_key) member_key,MIN(origination_date) origination_date,MIN(product) product,MAX(original_principal_idr) original_principal_idr
FROM demo_incoming_activity GROUP BY loan_key;
CREATE TABLE demo_fixed_eligible_loans AS
SELECT * FROM demo_incoming_loans l
WHERE original_principal_idr>0 AND date(origination_date,'+90 days')<=(SELECT incoming_cutoff FROM demo_parameters)
AND NOT EXISTS(SELECT 1 FROM demo_affected_loans a WHERE a.loan_key=l.loan_key);
CREATE TABLE demo_cohort_eligibility AS
SELECT COUNT(*) incoming_observed_loan_ids,
 SUM(date(origination_date,'+90 days')>(SELECT incoming_cutoff FROM demo_parameters)) insufficient_calendar_age,
 SUM(EXISTS(SELECT 1 FROM demo_affected_loans a WHERE a.loan_key=l.loan_key)) assignment_conflict_ids,
 (SELECT COUNT(*) FROM demo_fixed_eligible_loans) fixed_eligible_loan_ids
FROM demo_incoming_loans l;
CREATE TABLE demo_fixed_cohort_horizons AS
WITH horizons(days) AS(VALUES(30),(60),(90)),loans AS(
 SELECT l.*,h.days,
 SUM(CASE WHEN a.receipt_date>=l.origination_date AND a.receipt_date<=date(l.origination_date,'+'||h.days||' days') THEN a.principal_idr ELSE 0 END) principal_by_horizon_idr
 FROM demo_fixed_eligible_loans l CROSS JOIN horizons h LEFT JOIN demo_canonical_activity a USING(loan_key)
 GROUP BY l.loan_key,h.days
)
SELECT product,days horizon_days,COUNT(*) eligible_loans,SUM(original_principal_idr) eligible_original_principal_idr,
 SUM(principal_by_horizon_idr) principal_by_horizon_idr,
100.0*SUM(principal_by_horizon_idr)/NULLIF(SUM(original_principal_idr),0) principal_receipt_ratio_pct
FROM loans GROUP BY product,days;
