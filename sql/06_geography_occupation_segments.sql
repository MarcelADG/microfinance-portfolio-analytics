-- Geography and occupation segment performance.
-- The collection priority join uses the rules-based SQL output from
-- 03_collection_priorities.sql.

DROP TABLE IF EXISTS district_performance;
DROP TABLE IF EXISTS village_performance;
DROP TABLE IF EXISTS city_regency_performance;
DROP TABLE IF EXISTS geography_performance;
DROP TABLE IF EXISTS occupation_performance;

CREATE TABLE district_performance AS
WITH loans_with_priority AS (
    SELECT
        fact_loans.*,
        collection_priorities.collection_priority
    FROM fact_loans
    LEFT JOIN collection_priorities
        ON fact_loans.loan_display_id = collection_priorities.loan_display_id
),
rollup AS (
    SELECT
        district,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loans,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loans,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loans,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN estimated_remaining_principal ELSE 0 END) AS high_collection_priority_estimated_remaining_principal,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN 1 ELSE 0 END) AS high_collection_priority_loans,
        AVG(loan_amount) AS average_loan_size
    FROM loans_with_priority
    GROUP BY district
),
ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY estimated_remaining_principal DESC) AS remaining_principal_rank,
        RANK() OVER (ORDER BY high_collection_priority_estimated_remaining_principal DESC) AS high_collection_priority_rank
    FROM rollup
)
SELECT
    district,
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
    late_loans,
    penalty_loans,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    remaining_principal_rank,
    high_collection_priority_rank
FROM ranked;

CREATE TABLE village_performance AS
WITH loans_with_priority AS (
    SELECT
        fact_loans.*,
        collection_priorities.collection_priority
    FROM fact_loans
    LEFT JOIN collection_priorities
        ON fact_loans.loan_display_id = collection_priorities.loan_display_id
),
rollup AS (
    SELECT
        district,
        village,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loans,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loans,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loans,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN estimated_remaining_principal ELSE 0 END) AS high_collection_priority_estimated_remaining_principal,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN 1 ELSE 0 END) AS high_collection_priority_loans,
        AVG(loan_amount) AS average_loan_size
    FROM loans_with_priority
    GROUP BY district, village
),
ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY estimated_remaining_principal DESC) AS remaining_principal_rank,
        RANK() OVER (ORDER BY high_collection_priority_estimated_remaining_principal DESC) AS high_collection_priority_rank
    FROM rollup
)
SELECT
    district,
    village,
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
    late_loans,
    penalty_loans,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    remaining_principal_rank,
    high_collection_priority_rank
FROM ranked;

CREATE TABLE city_regency_performance AS
WITH loans_with_priority AS (
    SELECT
        fact_loans.*,
        collection_priorities.collection_priority
    FROM fact_loans
    LEFT JOIN collection_priorities
        ON fact_loans.loan_display_id = collection_priorities.loan_display_id
),
rollup AS (
    SELECT
        city_regency,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loans,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loans,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loans,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN estimated_remaining_principal ELSE 0 END) AS high_collection_priority_estimated_remaining_principal,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN 1 ELSE 0 END) AS high_collection_priority_loans,
        AVG(loan_amount) AS average_loan_size
    FROM loans_with_priority
    GROUP BY city_regency
),
ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY estimated_remaining_principal DESC) AS remaining_principal_rank,
        RANK() OVER (ORDER BY high_collection_priority_estimated_remaining_principal DESC) AS high_collection_priority_rank
    FROM rollup
)
SELECT
    city_regency,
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
    late_loans,
    penalty_loans,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    remaining_principal_rank,
    high_collection_priority_rank
FROM ranked;

CREATE TABLE geography_performance AS
SELECT
    'District' AS geography_level,
    district AS geography_name,
    NULL AS parent_geography,
    loan_count,
    borrower_count,
    total_disbursed,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    principal_repayment_rate,
    late_loan_rate,
    penalty_loan_rate,
    active_loans,
    late_loans,
    penalty_loans,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    remaining_principal_rank,
    high_collection_priority_rank
FROM district_performance
UNION ALL
SELECT
    'Village' AS geography_level,
    village AS geography_name,
    district AS parent_geography,
    loan_count,
    borrower_count,
    total_disbursed,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    principal_repayment_rate,
    late_loan_rate,
    penalty_loan_rate,
    active_loans,
    late_loans,
    penalty_loans,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    remaining_principal_rank,
    high_collection_priority_rank
FROM village_performance
UNION ALL
SELECT
    'City/Regency' AS geography_level,
    city_regency AS geography_name,
    NULL AS parent_geography,
    loan_count,
    borrower_count,
    total_disbursed,
    principal_repaid,
    total_collected,
    estimated_remaining_principal,
    principal_repayment_rate,
    late_loan_rate,
    penalty_loan_rate,
    active_loans,
    late_loans,
    penalty_loans,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    remaining_principal_rank,
    high_collection_priority_rank
FROM city_regency_performance;

CREATE TABLE occupation_performance AS
WITH loans_with_priority AS (
    SELECT
        fact_loans.*,
        collection_priorities.collection_priority
    FROM fact_loans
    LEFT JOIN collection_priorities
        ON fact_loans.loan_display_id = collection_priorities.loan_display_id
),
rollup AS (
    SELECT
        occupation_category,
        COUNT(DISTINCT loan_display_id) AS loan_count,
        COUNT(DISTINCT borrower_display_id) AS borrower_count,
        SUM(loan_amount) AS total_disbursed,
        SUM(principal_repaid) AS principal_repaid,
        SUM(total_collected) AS total_collected,
        SUM(estimated_remaining_principal) AS estimated_remaining_principal,
        SUM(CASE WHEN estimated_remaining_principal > 0 THEN 1 ELSE 0 END) AS active_loans,
        SUM(CASE WHEN has_late_payment = 1 THEN 1 ELSE 0 END) AS late_loans,
        SUM(CASE WHEN has_penalty = 1 THEN 1 ELSE 0 END) AS penalty_loans,
        SUM(CASE WHEN needs_occupation_review = 1 THEN 1 ELSE 0 END) AS loans_needing_occupation_review,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN estimated_remaining_principal ELSE 0 END) AS high_collection_priority_estimated_remaining_principal,
        SUM(CASE WHEN collection_priority = 'High Collection Priority' THEN 1 ELSE 0 END) AS high_collection_priority_loans,
        AVG(loan_amount) AS average_loan_size
    FROM loans_with_priority
    GROUP BY occupation_category
),
ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY borrower_count DESC) AS borrower_count_rank,
        RANK() OVER (ORDER BY total_disbursed DESC) AS total_disbursed_rank,
        RANK() OVER (ORDER BY estimated_remaining_principal DESC) AS remaining_principal_rank,
        RANK() OVER (ORDER BY high_collection_priority_estimated_remaining_principal DESC) AS high_collection_priority_rank
    FROM rollup
)
SELECT
    occupation_category,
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
    late_loans,
    penalty_loans,
    loans_needing_occupation_review,
    average_loan_size,
    high_collection_priority_estimated_remaining_principal,
    high_collection_priority_loans,
    borrower_count_rank,
    total_disbursed_rank,
    remaining_principal_rank,
    high_collection_priority_rank,
    'Occupation categories are rule-based and reviewable; raw occupation values are preserved in the cleaned workbook, not exported with borrower identifiers.' AS methodology_note
FROM ranked;
