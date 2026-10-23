-- Borrower segmentation with CTEs and window functions.
-- Public examples must use independently fictional input records. A display ID
-- alone does not make a true operational record safe for public publication.

DROP TABLE IF EXISTS borrower_loan_sequences;
DROP TABLE IF EXISTS borrower_segments;

CREATE TABLE borrower_loan_sequences AS
WITH ordered_loans AS (
    SELECT
        loan_display_id,
        borrower_display_id,
        loan_date,
        loan_type,
        district,
        village,
        gender,
        age_band,
        occupation_category,
        loan_amount,
        principal_repaid,
        total_collected,
        estimated_remaining_principal,
        principal_repayment_rate,
        has_late_payment,
        has_penalty,
        max_days_late,
        ROW_NUMBER() OVER (
            PARTITION BY borrower_display_id
            ORDER BY loan_date, loan_display_id
        ) AS borrower_loan_sequence,
        COUNT(*) OVER (
            PARTITION BY borrower_display_id
        ) AS borrower_lifetime_loan_count,
        SUM(loan_amount) OVER (
            PARTITION BY borrower_display_id
        ) AS borrower_lifetime_disbursed,
        SUM(estimated_remaining_principal) OVER (
            PARTITION BY borrower_display_id
        ) AS borrower_lifetime_estimated_remaining_principal,
        MAX(max_days_late) OVER (
            PARTITION BY borrower_display_id
        ) AS borrower_lifetime_max_days_late
    FROM fact_loans
)
SELECT
    *,
    CASE
        WHEN borrower_lifetime_loan_count > 1 THEN 'Repeat borrower'
        ELSE 'First-time borrower'
    END AS borrower_repeat_segment,
    CASE
        WHEN borrower_loan_sequence = 1 THEN 'First observed loan'
        ELSE 'Subsequent observed loan'
    END AS loan_sequence_segment
FROM ordered_loans;

CREATE TABLE borrower_segments AS
WITH borrower_rollup AS (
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
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loan_count,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loan_count,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loan_count,
        MAX(max_days_late) AS max_days_late,
        AVG(CASE WHEN average_days_late IS NOT NULL THEN average_days_late END) AS average_days_late,
        MIN(loan_date) AS first_loan_date,
        MAX(loan_date) AS latest_loan_date
    FROM fact_loans
    GROUP BY borrower_display_id
),
ranked_borrowers AS (
    SELECT
        borrower_rollup.*,
        ROW_NUMBER() OVER (
            ORDER BY estimated_remaining_principal DESC, total_disbursed DESC, borrower_display_id
        ) AS remaining_principal_rank,
        NTILE(4) OVER (
            ORDER BY total_disbursed
        ) AS borrower_disbursed_quartile
    FROM borrower_rollup
)
SELECT
    borrower_display_id,
    gender,
    age_band,
    primary_district,
    primary_village,
    primary_occupation_category,
    loan_count,
    total_disbursed,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    active_loan_count,
    late_loan_count,
    penalty_loan_count,
    max_days_late,
    average_days_late,
    first_loan_date,
    latest_loan_date,
    CASE WHEN total_disbursed > 0 THEN principal_repaid / total_disbursed ELSE NULL END AS principal_repayment_rate,
    CASE WHEN loan_count > 1 THEN 'Repeat borrower' ELSE 'First-time borrower' END AS borrower_segment,
    CASE
        WHEN active_loan_count > 0 AND late_loan_count > 0 THEN 'Unpaid principal with late activity'
        WHEN active_loan_count > 0 THEN 'Unpaid principal, no observed late activity'
        WHEN late_loan_count > 0 THEN 'Paid off with historical late activity'
        ELSE 'Paid off or no major concern'
    END AS monitoring_segment,
    CASE
        WHEN borrower_disbursed_quartile = 4 THEN 'Largest borrower disbursement quartile'
        WHEN borrower_disbursed_quartile = 1 THEN 'Smallest borrower disbursement quartile'
        ELSE 'Middle borrower disbursement quartiles'
    END AS borrower_size_segment,
    remaining_principal_rank
FROM ranked_borrowers;
