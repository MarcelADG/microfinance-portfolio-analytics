-- Portfolio KPI calculation from sanitized loan-level facts.
-- This script intentionally uses loan-level CTEs so repeated installment rows do
-- not double-count original loan amounts.

DROP TABLE IF EXISTS portfolio_kpis;

CREATE TABLE portfolio_kpis AS
WITH loan_base AS (
    SELECT
        loan_display_id,
        borrower_display_id,
        loan_amount,
        principal_repaid,
        total_collected,
        estimated_remaining_principal,
        has_late_payment,
        has_penalty
    FROM fact_loans
),
aggregate_kpis AS (
    SELECT
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loans,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loans,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loans,
        AVG(loan_amount) AS average_loan_size
    FROM loan_base
)
SELECT
    'portfolio_total' AS metric_scope,
    total_disbursed,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    loan_count,
    borrower_count,
    active_loans,
    CASE WHEN total_disbursed > 0 THEN principal_repaid / total_disbursed ELSE NULL END AS principal_repayment_rate,
    CASE WHEN loan_count > 0 THEN CAST(late_loans AS REAL) / loan_count ELSE NULL END AS late_loan_rate,
    CASE WHEN loan_count > 0 THEN CAST(penalty_loans AS REAL) / loan_count ELSE NULL END AS penalty_loan_rate,
    average_loan_size,
    late_loans,
    penalty_loans,
    'Loan amount counted once per loan; repayment metrics are derived from exported transaction history.' AS methodology_note
FROM aggregate_kpis;
