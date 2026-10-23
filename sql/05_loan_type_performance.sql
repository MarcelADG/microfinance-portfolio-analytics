-- Product performance by loan_type/Dvs.
-- loan_type is treated as product type, not branch.

DROP TABLE IF EXISTS loan_type_performance;

CREATE TABLE loan_type_performance AS
WITH loan_type_rollup AS (
    SELECT
        loan_type,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loans,
        SUM(CASE WHEN paid_off_flag = 1 OR estimated_remaining_principal <= 0 THEN 1 ELSE 0 END) AS paid_off_loans,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loans,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loans,
        AVG(loan_amount) AS average_loan_size,
        AVG(CASE WHEN average_days_late IS NOT NULL THEN average_days_late END) AS average_days_late
    FROM fact_loans
    GROUP BY loan_type
),
ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY total_disbursed DESC) AS total_disbursed_rank,
        RANK() OVER (ORDER BY estimated_remaining_principal DESC) AS estimated_remaining_principal_rank,
        RANK() OVER (ORDER BY late_loans DESC) AS late_loan_count_rank
    FROM loan_type_rollup
)
SELECT
    loan_type,
    loan_count,
    borrower_count,
    total_disbursed,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    CASE WHEN total_disbursed > 0 THEN principal_repaid / total_disbursed ELSE NULL END AS principal_repayment_rate,
    CASE WHEN loan_count > 0 THEN CAST(late_loans AS REAL) / loan_count ELSE NULL END AS late_loan_rate,
    CASE WHEN loan_count > 0 THEN CAST(penalty_loans AS REAL) / loan_count ELSE NULL END AS penalty_loan_rate,
    active_loans,
    paid_off_loans,
    average_loan_size,
    average_days_late,
    late_loans,
    penalty_loans,
    total_disbursed_rank,
    estimated_remaining_principal_rank,
    late_loan_count_rank,
    'loan_type/Dvs is product type, not branch.' AS interpretation_note
FROM ranked
ORDER BY loan_type;
