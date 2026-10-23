-- Rules-based collection priority framework.
-- These labels support collections review only. They are not a machine learning
-- model, default probability, credit score, or regulatory risk rating.

DROP TABLE IF EXISTS collection_priorities;
DROP TABLE IF EXISTS collection_priority_summary;
DROP TABLE IF EXISTS collection_priority_framework;

CREATE TABLE collection_priorities AS
WITH active_remaining AS (
    SELECT
        loan_display_id,
        estimated_remaining_principal,
        NTILE(4) OVER (
            ORDER BY estimated_remaining_principal
        ) AS remaining_principal_quartile
    FROM fact_loans
    WHERE estimated_remaining_principal > 0
),
loan_signals AS (
    SELECT
        fact_loans.loan_display_id,
        fact_loans.borrower_display_id,
        fact_loans.loan_type,
        fact_loans.district,
        fact_loans.village,
        fact_loans.occupation_category,
        fact_loans.gender,
        fact_loans.age_band,
        fact_loans.loan_date,
        fact_loans.latest_payment_date,
        fact_loans.latest_due_date,
        fact_loans.loan_amount,
        fact_loans.principal_repaid,
        fact_loans.total_collected,
        fact_loans.estimated_remaining_principal,
        fact_loans.principal_repayment_rate,
        fact_loans.late_installment_count,
        fact_loans.has_late_payment,
        fact_loans.has_penalty,
        fact_loans.penalty_paid,
        fact_loans.max_days_late,
        fact_loans.average_days_late,
        fact_loans.paid_off_flag,
        COALESCE(active_remaining.remaining_principal_quartile, 0) AS remaining_principal_quartile,
        CASE WHEN active_remaining.remaining_principal_quartile = 4 THEN 1 ELSE 0 END AS high_remaining_principal_flag,
        CASE WHEN fact_loans.max_days_late >= 30 THEN 1 ELSE 0 END AS max_days_late_30_plus_flag,
        CASE WHEN fact_loans.has_penalty = 1 OR fact_loans.penalty_paid > 0 THEN 1 ELSE 0 END AS penalty_activity_flag,
        CASE
            WHEN fact_loans.has_late_payment = 1
                OR fact_loans.late_installment_count > 0
                OR fact_loans.max_days_late > 0
            THEN 1
            ELSE 0
        END AS late_payment_activity_flag
    FROM fact_loans
    LEFT JOIN active_remaining
        ON fact_loans.loan_display_id = active_remaining.loan_display_id
),
priority_rules AS (
    SELECT
        *,
        CASE
            WHEN estimated_remaining_principal > 0
                AND late_payment_activity_flag = 1
                AND (
                    high_remaining_principal_flag = 1
                    OR max_days_late_30_plus_flag = 1
                    OR penalty_activity_flag = 1
                )
            THEN 'High Collection Priority'
            WHEN estimated_remaining_principal > 0
            THEN 'Medium Collection Priority'
            ELSE 'Low Collection Priority'
        END AS collection_priority,
        CASE
            WHEN estimated_remaining_principal > 0
                AND late_payment_activity_flag = 1
                AND high_remaining_principal_flag = 1
            THEN 'High remaining principal and observed late-payment activity'
            WHEN estimated_remaining_principal > 0
                AND late_payment_activity_flag = 1
                AND max_days_late_30_plus_flag = 1
            THEN 'Unpaid principal with max days late of at least 30'
            WHEN estimated_remaining_principal > 0
                AND late_payment_activity_flag = 1
                AND penalty_activity_flag = 1
            THEN 'Penalty activity with unpaid principal and late-payment activity'
            WHEN estimated_remaining_principal > 0
                AND late_payment_activity_flag = 1
            THEN 'Unpaid principal with moderate observed late activity'
            WHEN estimated_remaining_principal > 0
            THEN 'Unpaid principal without stronger late or penalty signals'
            ELSE 'Paid off, no estimated remaining principal, or no major unpaid-principal concern'
        END AS collection_priority_reason
    FROM loan_signals
),
ranked_priorities AS (
    SELECT
        *,
        CASE collection_priority
            WHEN 'High Collection Priority' THEN 3
            WHEN 'Medium Collection Priority' THEN 2
            ELSE 1
        END AS priority_level_order,
        (
            CASE WHEN high_remaining_principal_flag = 1 THEN 40 ELSE 0 END
            + CASE WHEN max_days_late_30_plus_flag = 1 THEN 25 ELSE 0 END
            + CASE WHEN penalty_activity_flag = 1 THEN 20 ELSE 0 END
            + CASE WHEN late_payment_activity_flag = 1 THEN 15 ELSE 0 END
            + CASE WHEN estimated_remaining_principal > 0 THEN 10 ELSE 0 END
        ) AS collection_priority_score
    FROM priority_rules
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY priority_level_order DESC,
                 collection_priority_score DESC,
                 estimated_remaining_principal DESC,
                 max_days_late DESC,
                 loan_display_id
    ) AS collection_review_rank,
    RANK() OVER (
        PARTITION BY collection_priority
        ORDER BY estimated_remaining_principal DESC, max_days_late DESC, loan_display_id
    ) AS rank_within_collection_priority,
    loan_display_id,
    borrower_display_id,
    loan_type,
    district,
    village,
    occupation_category,
    gender,
    age_band,
    loan_date,
    latest_payment_date,
    latest_due_date,
    loan_amount,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    principal_repayment_rate,
    late_installment_count,
    max_days_late,
    average_days_late,
    penalty_paid,
    paid_off_flag,
    late_payment_activity_flag,
    high_remaining_principal_flag,
    max_days_late_30_plus_flag,
    penalty_activity_flag,
    remaining_principal_quartile,
    collection_priority,
    collection_priority_score,
    collection_priority_reason,
    'Collection Priority is a transparent rules-based flag for collections review; it is not a machine learning model or validated credit risk score.' AS methodology_note
FROM ranked_priorities;

CREATE TABLE collection_priority_summary AS
WITH high_threshold AS (
    SELECT
        MIN(estimated_remaining_principal) AS high_remaining_principal_threshold
    FROM collection_priorities
    WHERE high_remaining_principal_flag = 1
),
summary AS (
    SELECT
        collection_priority,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(CASE WHEN late_payment_activity_flag = 1 THEN 1 ELSE 0 END) AS loans_with_late_activity,
        SUM(CASE WHEN penalty_activity_flag = 1 THEN 1 ELSE 0 END) AS loans_with_penalty_activity,
        AVG(max_days_late) AS average_max_days_late
    FROM collection_priorities
    GROUP BY collection_priority
)
SELECT
    summary.*,
    high_threshold.high_remaining_principal_threshold,
    'Low Collection Priority may include paid-off loans with historical late or penalty activity.' AS interpretation_note
FROM summary
CROSS JOIN high_threshold;

CREATE TABLE collection_priority_framework AS
SELECT
    'High Collection Priority' AS collection_priority,
    'Estimated Remaining Principal > 0, late-payment activity exists, and at least one stronger signal is present: top-quartile remaining principal, max days late >= 30, or penalty activity.' AS definition,
    'Collections review flag only; not a machine learning model and not a validated credit risk score.' AS caution_note
UNION ALL
SELECT
    'Medium Collection Priority',
    'Estimated Remaining Principal > 0, but stronger high-priority conditions are weaker or absent.',
    'Collections review flag only; not a default probability, credit score, or regulatory risk rating.'
UNION ALL
SELECT
    'Low Collection Priority',
    'Paid off, no estimated remaining principal, or no major late/penalty/unpaid-principal concern.',
    'Low priority can still include historical late or penalty activity on already paid-off loans.';
