import sqlite3
import unittest
from pathlib import Path


class LocalSchemaTests(unittest.TestCase):
    def test_local_migration_creates_required_tables(self):
        migration = Path(__file__).parents[1] / "db" / "migrations" / "001_initial.sql"
        connection = sqlite3.connect(":memory:")
        try:
            connection.executescript(migration.read_text())
            tables = {
                row[0]
                for row in connection.execute("select name from sqlite_master where type = 'table'")
            }
            self.assertTrue({
                "tasks", "consent_records", "medication_reviews", "medication_schedules",
                "screen_time_rules", "app_state", "sync_outbox"
            }.issubset(tables))
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
