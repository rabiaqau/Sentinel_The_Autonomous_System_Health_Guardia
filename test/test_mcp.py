from mcp_server.server import get_system_logs, execute_system_command, query_knowledge_base, query_database

print(get_system_logs()[:3])
print(execute_system_command("restart service"))       # safe -> executed
print(execute_system_command("rm -rf /"))               # always blocked
print(execute_system_command("sudo reboot"))             # high-risk, blocked if any server is under critical load
print(query_knowledge_base("Auth-Service memory failure"))
print(query_database("SELECT COUNT(*) FROM logs"))
