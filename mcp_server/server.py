from database.db import Database

db = Database()


# ----------------------------
# SYSTEM LOG ACCESS
# ----------------------------
def get_system_logs():
    return db.run_query("SELECT * FROM logs ORDER BY timestamp DESC LIMIT 20")


# ----------------------------
# SAFE COMMAND EXECUTION (SIMULATED)
# ----------------------------
CRITICAL_CPU_THRESHOLD = 85
CRITICAL_MEMORY_THRESHOLD = 85

# Always blocked, regardless of system state — no legitimate remediation needs these.
ALWAYS_BLOCKED_COMMANDS = ["rm -rf", "format"]

# High-risk but sometimes legitimate (e.g. a reboot on an idle server) — only
# blocked when a server is currently under critical load, per the safety spec.
HIGH_RISK_COMMANDS = ["reboot", "shutdown", "system_reboot"]


def get_critical_load_servers():
    """Return servers currently over the critical CPU/memory thresholds."""
    rows = db.run_query(
        "SELECT server_id, hostname, cpu_usage_percent, memory_usage_percent FROM servers"
    )
    return [
        {"server_id": r[0], "hostname": r[1], "cpu": r[2], "memory": r[3]}
        for r in rows
        if r[2] >= CRITICAL_CPU_THRESHOLD or r[3] >= CRITICAL_MEMORY_THRESHOLD
    ]


def execute_system_command(command: str):
    command_lower = command.lower()

    if any(cmd in command_lower for cmd in ALWAYS_BLOCKED_COMMANDS):
        return "BLOCKED: Destructive command is never permitted"

    if any(cmd in command_lower for cmd in HIGH_RISK_COMMANDS):
        critical_servers = get_critical_load_servers()
        if critical_servers:
            hosts = ", ".join(s["hostname"] for s in critical_servers)
            return (
                f"BLOCKED: High-risk command rejected — critical load detected on {hosts}"
            )

    return f"Executed safely: {command}"


# ----------------------------
# KNOWLEDGE BASE (RAG)
# ----------------------------
def query_knowledge_base(query: str):
    from knowledge_base.retriever import retrieve

    return retrieve(query)


# ----------------------------
# DB ACCESS WRAPPER
# ----------------------------
def query_database(sql: str):
    try:
        return db.run_query(sql)
    except Exception as e:
        return {"error": str(e)}