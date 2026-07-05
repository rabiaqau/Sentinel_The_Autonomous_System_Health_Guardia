import sqlite3


class Database:
    def __init__(self, db_path="database/system_telemetry.db"):
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()

    # ----------------------------
    # Execute SQL safely
    # ----------------------------
    def run_query(self, query: str):
        self.cursor.execute(query)
        return self.cursor.fetchall()

    # ----------------------------
    # Get compact schema (IMPORTANT FIX)
    # ----------------------------
    def get_schema(self):
        tables = self.cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()

        schema = {}

        for table in tables:
            table_name = table[0]

            columns = self.cursor.execute(
                f"PRAGMA table_info({table_name});"
            ).fetchall()

            # COMPACT FORMAT (critical for LLM token safety)
            # Example: logs: id, timestamp, service, message
            schema[table_name] = [col[1] for col in columns]

        return schema