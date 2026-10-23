-- Monthly repayment and collection trends.
-- payment_month_year is stored as YYYY-MM so lexical ordering is chronological.

DROP TABLE IF EXISTS repayment_trends;

CREATE TABLE repayment_trends AS
WITH monthly_payments AS (
    SELECT
        payment_month_year AS month,
        SUM(principal_paid) AS principal_paid,
        SUM(interest_paid) AS interest_paid,
        SUM(penalty_paid) AS penalty_paid,
        SUM(admin_or_other_fee) AS admin_or_other_fee,
        SUM(paid_with_deposit) AS paid_with_deposit,
        SUM(total_paid) AS total_collected,
        SUM(CASE WHEN late_payment_flag = 1 THEN 1 ELSE 0 END) AS late_payment_rows,
        AVG(CASE WHEN days_late > 0 THEN days_late END) AS average_days_late,
        COUNT(*) AS installment_rows
    FROM fact_repayments
    WHERE payment_month_year IS NOT NULL
    GROUP BY payment_month_year
),
monthly_disbursements AS (
    SELECT
        loan_month_year AS month,
        COUNT(DISTINCT loan_display_id) AS loans_disbursed,
        COUNT(DISTINCT borrower_display_id) AS borrowers_disbursed,
        SUM(loan_amount) AS total_disbursed
    FROM fact_loans
    WHERE loan_month_year IS NOT NULL
    GROUP BY loan_month_year
),
month_index AS (
    SELECT month FROM monthly_payments
    UNION
    SELECT month FROM monthly_disbursements
),
combined AS (
    SELECT
        month_index.month,
        COALESCE(monthly_disbursements.loans_disbursed, 0) AS loans_disbursed,
        COALESCE(monthly_disbursements.borrowers_disbursed, 0) AS borrowers_disbursed,
        COALESCE(monthly_disbursements.total_disbursed, 0) AS total_disbursed,
        COALESCE(monthly_payments.principal_paid, 0) AS principal_paid,
        COALESCE(monthly_payments.interest_paid, 0) AS interest_paid,
        COALESCE(monthly_payments.penalty_paid, 0) AS penalty_paid,
        COALESCE(monthly_payments.admin_or_other_fee, 0) AS admin_or_other_fee,
        COALESCE(monthly_payments.paid_with_deposit, 0) AS paid_with_deposit,
        COALESCE(monthly_payments.total_collected, 0) AS total_collected,
        COALESCE(monthly_payments.late_payment_rows, 0) AS late_payment_rows,
        monthly_payments.average_days_late,
        COALESCE(monthly_payments.installment_rows, 0) AS installment_rows
    FROM month_index
    LEFT JOIN monthly_payments
        ON month_index.month = monthly_payments.month
    LEFT JOIN monthly_disbursements
        ON month_index.month = monthly_disbursements.month
),
ranked_months AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY month) AS chronological_month_number,
        RANK() OVER (ORDER BY total_collected DESC) AS collection_volume_rank,
        RANK() OVER (ORDER BY late_payment_rows DESC) AS late_activity_rank
    FROM combined
)
SELECT
    month,
    chronological_month_number,
    loans_disbursed,
    borrowers_disbursed,
    total_disbursed,
    principal_paid,
    interest_paid,
    penalty_paid,
    admin_or_other_fee,
    paid_with_deposit,
    total_collected,
    late_payment_rows,
    average_days_late,
    installment_rows,
    collection_volume_rank,
    late_activity_rank,
    'Latest month may be partial due to the export cutoff date.' AS partial_month_note
FROM ranked_months
ORDER BY month;
