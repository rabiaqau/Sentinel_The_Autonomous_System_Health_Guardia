from utils.config import setup_observability

setup_observability()

from graph.sentinel_graph import app
from utils.display import format_run_report

result = app.invoke({
    "logs": [],
    "monitor_report": "",
    "issue": "",
    "fix": None,
    "verified": False,
    "retry": 0
})

print()
print(format_run_report(result))