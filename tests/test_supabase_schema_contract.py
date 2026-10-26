import re
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "202610260001_initial.sql"


class SupabaseSchemaContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text()

    def test_every_declared_table_enables_rls(self):
        tables = re.findall(r"create table if not exists public\.([a-z_]+)", self.sql)
        self.assertGreaterEqual(len(tables), 6)
        for table in tables:
            self.assertRegex(self.sql, rf"alter table public\.{table} enable row level security")
            self.assertRegex(self.sql, rf"create policy .* on public\.{table}")

    def test_health_tables_require_purpose_specific_consent(self):
        self.assertIn("c.purpose = 'cloud_medication_schedules'", self.sql)
        self.assertIn("c.purpose = consent_purpose", self.sql)
        self.assertIn("encrypted_payload text not null", self.sql)

    def test_service_role_key_is_server_only(self):
        shipped = "\n".join(
            path.read_text(errors="replace")
            for root in (ROOT / "src", ROOT / "src-tauri")
            for path in root.rglob("*")
            if path.is_file() and "target" not in path.parts
        )
        self.assertNotIn("SUPABASE_SERVICE_ROLE_KEY", shipped)


if __name__ == "__main__":
    unittest.main()
