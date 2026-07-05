from mcp_server.server import get_system_logs
from agents.monitor import monitor_system
from agents.diagnostician import diagnostician_agent
from agents.remediation import remediate

# Step 1: detect issue
monitor_output = monitor_system()

print("\n=== MONITOR ===\n", monitor_output)

# Step 2: diagnose
logs = get_system_logs()
diagnosis = diagnostician_agent({"logs": logs})

print("\n=== DIAGNOSIS ===\n", diagnosis)

# Step 3: remediate
remediation = remediate(diagnosis["issue"])

print("\n=== REMEDIATION ===\n", remediation)
