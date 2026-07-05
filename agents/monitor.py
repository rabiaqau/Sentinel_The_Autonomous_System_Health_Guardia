from crewai import Agent, Task, Crew
from crewai.tools import tool

from utils.llm import get_crewai_llm
from mcp_server.server import get_system_logs


@tool("Get System Logs")
def get_logs_tool() -> str:
    """Fetch the most recent system logs and telemetry from the MCP gateway."""
    return str(get_system_logs())


monitor_agent = Agent(
    role="System Monitor",
    goal="Continuously watch system logs and telemetry to detect anomalies as early as possible",
    backstory=(
        "You are a vigilant Site Reliability Engineer who has seen countless outages "
        "start as small, easy-to-miss signals. You never call something an anomaly "
        "without evidence, and you never miss a real one."
    ),
    tools=[get_logs_tool],
    llm=get_crewai_llm(),
    verbose=False,
)

monitor_task = Task(
    description=(
        "Use the Get System Logs tool to fetch the latest logs, then analyze them for anomalies "
        "such as elevated ERROR/WARN rates or repeated failures."
    ),
    expected_output=(
        "Exactly two lines:\n"
        "- status: NORMAL or ANOMALY\n"
        "- issue: a short description of the anomaly, or 'none' if NORMAL"
    ),
    agent=monitor_agent,
)


def monitor_system() -> str:
    """Run the Monitor Agent and return its raw status report."""
    crew = Crew(agents=[monitor_agent], tasks=[monitor_task], verbose=False)
    result = crew.kickoff()
    return result.raw
