"""Independent, entirely invented SQL fixtures for source integration behavior."""
from pathlib import Path
import sqlite3,unittest

SQL=Path(__file__).resolve().parents[1]/'sql/07_source_integration_demo.sql'

class SourceIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        schema='(transaction_key TEXT,loan_key TEXT,member_key TEXT,origination_date TEXT,receipt_date TEXT,product TEXT,original_principal_idr REAL,principal_idr REAL,signed_cash_idr REAL)'
        for table in ['demo_legacy_activity','demo_incoming_activity']:self.db.execute('CREATE TABLE '+table+schema)
        self.db.execute('CREATE TABLE demo_parameters(legacy_cutoff TEXT,incoming_origin_start TEXT,incoming_cutoff TEXT)')
        self.db.execute("INSERT INTO demo_parameters VALUES('2025-06-30','2025-05-01','2025-12-31')")
        first=('SyntheticActivity_A','SyntheticLoan_A','SyntheticMember_A','2025-06-01','2025-06-15','KF',1000,100,110)
        second=('SyntheticActivity_B','SyntheticLoan_A','SyntheticMember_A','2025-06-01','2025-06-25','KF',1000,100,110)
        changed=tuple('SyntheticLoan_A_Alias' if i==1 else v for i,v in enumerate(second))
        new=('SyntheticActivity_C','SyntheticLoan_C','SyntheticMember_C','2025-05-01','2025-05-31','KF',600,60,70)
        self.db.executemany('INSERT INTO demo_legacy_activity VALUES(?,?,?,?,?,?,?,?,?)',[first,second])
        self.db.executemany('INSERT INTO demo_incoming_activity VALUES(?,?,?,?,?,?,?,?,?)',[first,changed,new])
        self.db.executescript(SQL.read_text())

    def tearDown(self):self.db.close()

    def test_repeated_and_changed_keys_are_not_appended(self):
        self.assertEqual(self.db.execute('SELECT exact_repeats,quarantined_revisions,new_keys,canonical_rows FROM demo_reconciliation').fetchone(),(1,1,1,3))
        self.assertEqual(self.db.execute("SELECT loan_key FROM demo_canonical_activity WHERE transaction_key='SyntheticActivity_B'").fetchone()[0],'SyntheticLoan_A')

    def test_financial_deduplication_preserves_signed_amounts(self):
        self.assertEqual(self.db.execute('SELECT canonical_principal_idr,naive_append_principal_idr,overlap_principal_idr FROM demo_reconciliation').fetchone(),(260,460,200))
        self.assertEqual(self.db.execute('SELECT SUM(signed_cash_idr) FROM demo_canonical_activity').fetchone()[0],290)

    def test_both_aliases_excluded_and_fixed_sample_preserved(self):
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM demo_affected_loans').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT loan_key FROM demo_fixed_eligible_loans').fetchall(),[('SyntheticLoan_C',)])
        self.assertEqual(self.db.execute('SELECT horizon_days,eligible_loans,eligible_original_principal_idr,principal_by_horizon_idr FROM demo_fixed_cohort_horizons ORDER BY horizon_days').fetchall(),[(30,1,600,60),(60,1,600,60),(90,1,600,60)])

if __name__=='__main__':unittest.main()
