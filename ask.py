"""Interactive CLI for the Data Intelligence agent.

Run it, type a question in plain English, get a real SQL-backed answer.
Type 'quit' or 'exit' to stop.
"""
from utils.config import setup_observability

setup_observability()

from agents.data_intelligence import ask_database
from utils.display import format_query_result

print("Sentinel Data Intelligence")
print("Ask a question about your infrastructure (servers, logs, incidents).")
print("Type 'quit' or 'exit' to stop.\n")

while True:
    try:
        question = input("Ask> ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        break

    if not question:
        continue
    if question.lower() in ("quit", "exit"):
        break

    result = ask_database(question)
    print()
    print(format_query_result(question, result))
    print()
