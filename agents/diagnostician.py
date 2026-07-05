from crewai import Agent, Task, Crew
from crewai.tools import tool

from utils.llm import get_crewai_llm
from mcp_server.server import query_knowledge_base


@tool("Query Knowledge Base")
def query_kb_tool(query: str) -> str:
    """Search the incident knowledge base for context relevant to a query."""
    return query_knowledge_base(query)


diagnostician_agent_def = Agent(
    role="Root Cause Diagnostician",
    goal="Determine the most likely root cause of a detected anomaly using historical incident knowledge",
    backstory=(
        "You are a senior SRE who has diagnosed hundreds of production incidents. "
        "You always ground your root-cause analysis in the knowledge base rather than "
        "guessing, and you say so plainly when the evidence is inconclusive."
    ),
    tools=[query_kb_tool],
    llm=get_crewai_llm(),
    verbose=False,
)


def diagnostician_agent(state: dict) -> dict:
    """LangGraph node: reads state['logs'], returns {'issue': <root cause text>}."""
    logs = state.get("logs", [])

    error_count = len([l for l in logs if "ERROR" in str(l)])
    warn_count = len([l for l in logs if "WARN" in str(l)])

    task = Task(
        description=(
            "An anomaly was detected in the system logs.\n\n"
            f"LOG SUMMARY:\n- ERROR count: {error_count}\n- WARN count: {warn_count}\n\n"
            "Use the Query Knowledge Base tool (search for terms like 'Auth-Service', "
            "'error', 'memory', 'database') to find relevant historical incidents, "
            "then determine the most likely root cause of the current anomaly."
        ),
        expected_output=(
            "A single short paragraph naming the most likely root cause, referencing "
            "the historical incident pattern it matches. If the evidence is weak, say so."
        ),
        agent=diagnostician_agent_def,
    )

    crew = Crew(agents=[diagnostician_agent_def], tasks=[task], verbose=False)
    result = crew.kickoff()

    return {"issue": result.raw}
