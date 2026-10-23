-- Base SQL analytics schema for the microfinance portfolio.
-- Source tables are loaded by scripts/load_excel_to_sqlite.py from the cleaned workbook.

DROP VIEW IF EXISTS fact_installments;
DROP VIEW IF EXISTS fact_repayments;
DROP VIEW IF EXISTS fact_loans;
DROP VIEW IF EXISTS dim_borrowers_or_segments;

CREATE VIEW fact_installments AS
SELECT
    installment_row_number,
    loan_display_id,
    borrower_display_id,
    loan_date,
    loan_month_year,
    payment_date,
    payment_month_year,
    due_date,
    loan_type,
    loan_subtype,
    CAST(loan_amount AS REAL) AS loan_amount,
    CAST(term_months AS INTEGER) AS term_months,
    CAST(days_late AS REAL) AS days_late,
    CAST(installment_period AS INTEGER) AS installment_period,
    CAST(principal_paid AS REAL) AS principal_paid,
    CAST(interest_paid AS REAL) AS interest_paid,
    CAST(penalty_paid AS REAL) AS penalty_paid,
    CAST(admin_or_other_fee AS REAL) AS admin_or_other_fee,
    CAST(paid_with_deposit AS REAL) AS paid_with_deposit,
    CAST(total_paid AS REAL) AS total_paid,
    village,
    district,
    city_regency,
    gender,
    age_band,
    occupation_category,
    CAST(estimated_remaining_principal AS REAL) AS estimated_remaining_principal,
    CAST(principal_repayment_rate AS REAL) AS source_principal_repayment_rate,
    CAST(paid_off_flag AS INTEGER) AS paid_off_flag,
    CAST(borrower_loan_count AS INTEGER) AS source_borrower_loan_count,
    CAST(repeat_borrower_flag AS INTEGER) AS source_repeat_borrower_flag,
    CAST(late_payment_flag AS INTEGER) AS late_payment_flag,
    CAST(has_penalty_flag AS INTEGER) AS has_penalty_flag,
    CAST(needs_occupation_review AS INTEGER) AS needs_occupation_review
FROM stg_installments;

CREATE VIEW fact_repayments AS
SELECT
    installment_row_number,
    loan_display_id,
    borrower_display_id,
    payment_date,
    payment_month_year,
    due_date,
    loan_type,
    district,
    village,
    occupation_category,
    gender,
    age_band,
    principal_paid,
    interest_paid,
    penalty_paid,
    admin_or_other_fee,
    paid_with_deposit,
    total_paid,
    days_late,
    late_payment_flag,
    has_penalty_flag
FROM fact_installments
WHERE payment_month_year IS NOT NULL;

CREATE VIEW fact_loans AS
WITH loan_rollup AS (
    SELECT
        loan_display_id,
        MIN(borrower_display_id) AS borrower_display_id,
        MIN(loan_date) AS loan_date,
        MIN(loan_month_year) AS loan_month_year,
        MIN(loan_type) AS loan_type,
        MIN(loan_subtype) AS loan_subtype,
        MAX(loan_amount) AS loan_amount,
        MAX(term_months) AS term_months,
        MIN(village) AS village,
        MIN(district) AS district,
        MIN(city_regency) AS city_regency,
        MIN(gender) AS gender,
        MIN(age_band) AS age_band,
        MIN(occupation_category) AS occupation_category,
        SUM(principal_paid) AS principal_repaid,
        SUM(interest_paid) AS interest_paid,
        SUM(penalty_paid) AS penalty_paid,
        SUM(total_paid) AS total_collected,
        MAX(estimated_remaining_principal) AS estimated_remaining_principal,
        MAX(paid_off_flag) AS paid_off_flag,
        SUM(CASE WHEN late_payment_flag = 1 THEN 1 ELSE 0 END) AS late_installment_count,
        MAX(CASE WHEN late_payment_flag = 1 THEN 1 ELSE 0 END) AS has_late_payment,
        MAX(CASE WHEN has_penalty_flag = 1 OR penalty_paid > 0 THEN 1 ELSE 0 END) AS has_penalty,
        MAX(COALESCE(days_late, 0)) AS max_days_late,
        AVG(CASE WHEN days_late > 0 THEN days_late END) AS average_days_late,
        COUNT(*) AS installment_rows,
        MAX(payment_date) AS latest_payment_date,
        MAX(due_date) AS latest_due_date,
        MAX(source_borrower_loan_count) AS source_borrower_loan_count,
        MAX(source_repeat_borrower_flag) AS source_repeat_borrower_flag,
        MAX(needs_occupation_review) AS needs_occupation_review
    FROM fact_installments
    GROUP BY loan_display_id
)
SELECT
    *,
    CASE WHEN loan_amount > 0 THEN principal_repaid / loan_amount ELSE NULL END AS principal_repayment_rate,
    CASE WHEN estimated_remaining_principal > 0 THEN 0 ELSE 1 END AS calculated_paid_off_flag
FROM loan_rollup;

CREATE VIEW dim_borrowers_or_segments AS
WITH sequenced_loans AS (
    SELECT
        fact_loans.*,
        ROW_NUMBER() OVER (
            PARTITION BY borrower_display_id
            ORDER BY loan_date, loan_display_id
        ) AS borrower_loan_sequence,
        COUNT(*) OVER (
            PARTITION BY borrower_display_id
        ) AS borrower_lifetime_loan_count
    FROM fact_loans
),
borrower_rollup AS (
    SELECT
        borrower_display_id,
        MIN(gender) AS gender,
        MIN(age_band) AS age_band,
        MIN(district) AS primary_district,
        MIN(village) AS primary_village,
        MIN(occupation_category) AS primary_occupation_category,
        COUNT(*) AS loan_count,
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(has_late_payment) AS late_loans,
        SUM(has_penalty) AS penalty_loans,
        MAX(max_days_late) AS max_days_late,
        MIN(loan_date) AS first_loan_date,
        MAX(loan_date) AS latest_loan_date
    FROM sequenced_loans
    GROUP BY borrower_display_id
)
SELECT
    *,
    CASE WHEN total_disbursed > 0 THEN principal_repaid / total_disbursed ELSE NULL END AS principal_repayment_rate,
    CASE WHEN loan_count > 1 THEN 'Repeat borrower' ELSE 'First-time borrower' END AS borrower_segment,
    CASE
        WHEN estimated_remaining_principal > 0 AND late_loans > 0 THEN 'Unpaid principal with late activity'
        WHEN estimated_remaining_principal > 0 THEN 'Unpaid principal, no observed late activity'
        WHEN late_loans > 0 THEN 'Paid off with historical late activity'
        ELSE 'Paid off or no major concern'
    END AS monitoring_segment
FROM borrower_rollup;
