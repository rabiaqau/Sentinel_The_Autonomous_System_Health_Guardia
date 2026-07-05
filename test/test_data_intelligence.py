from agents.data_intelligence import ask_database

query = "Show recent logs from Auth-Service"

result = ask_database(query)

print("\n=== SENTINEL NL2SQL OUTPUT ===\n")
print(result)