"""One-off script to add the `incidents` table required by the project spec.

Run once: python database/seed_incidents.py
"""
import sqlite3

conn = sqlite3.connect("database/system_telemetry.db")
cur = conn.cursor()

cur.execute("DROP TABLE IF EXISTS incidents")
cur.execute("""
CREATE TABLE incidents (
    incident_id INTEGER PRIMARY KEY,
    server_id TEXT,
    service_name TEXT,
    opened_at TEXT,
    closed_at TEXT,
    severity TEXT,
    root_cause TEXT,
    resolution TEXT,
    status TEXT
)
""")

rows = [
    (1, "SRV-002", "Auth-Service", "2026-06-15 02:14:00", "2026-06-15 03:05:00",
     "HIGH", "Database connection pool exhaustion on db-prod-1 during peak load",
     "Increased connection pool size and restarted Auth-Service", "RESOLVED"),
    (2, "SRV-001", "Auth-Service", "2026-06-20 09:41:00", "2026-06-20 10:02:00",
     "MEDIUM", "Memory saturation causing cascading auth failures",
     "Scaled Auth-Service replicas from 2 to 4", "RESOLVED"),
    (3, "SRV-002", "Auth-Service", "2026-06-27 22:03:00", "2026-06-27 23:47:00",
     "HIGH", "Sustained WARN spike preceding ERROR cascade, root cause traced to slow DB queries",
     "Optimized query indexes on db-prod-1, added query timeout", "RESOLVED"),
    (4, "SRV-002", "Auth-Service", "2026-07-01 14:10:00", None,
     "HIGH", "CPU and memory both above 85% on db-prod-1, elevated error rate ongoing",
     None, "OPEN"),
]

cur.executemany(
    "INSERT INTO incidents VALUES (?,?,?,?,?,?,?,?,?)", rows
)

conn.commit()
print("incidents table created with", len(rows), "rows")

for r in cur.execute("SELECT * FROM incidents").fetchall():
    print(r)

conn.close()
