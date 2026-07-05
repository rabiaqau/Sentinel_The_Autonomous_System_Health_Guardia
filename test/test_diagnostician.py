from mcp_server.server import get_system_logs
from agents.monitor import monitor_system
from agents.diagnostician import diagnostician_agent

# Step 1: detect issue
monitor_output = monitor_system()

print("\n=== MONITOR OUTPUT ===\n")
print(monitor_output)

# Step 2: diagnose issue
logs = get_system_logs()
diagnosis = diagnostician_agent({"logs": logs})

print("\n=== DIAGNOSIS ===\n")
print(diagnosis)
