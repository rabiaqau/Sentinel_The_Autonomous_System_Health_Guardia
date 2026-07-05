from typing import TypedDict, Literal, Optional

from langgraph.graph import StateGraph, END

from mcp_server.server import get_system_logs
from agents.monitor import monitor_system
from agents.diagnostician import diagnostician_agent
from agents.remediation import remediate


# ----------------------------
# STATE
# ----------------------------
class SentinelState(TypedDict):
    logs: list
    monitor_report: str
    issue: str
    fix: Optional[dict]
    verified: bool
    retry: int


# ----------------------------
# MONITOR AGENT
# ----------------------------
def monitor_node(state: SentinelState):
    logs = get_system_logs()
    report = monitor_system()

    return {
        "logs": logs,
        "monitor_report": report,
        "issue": "",
    }


# ----------------------------
# DIAGNOSTIC AGENT
# ----------------------------
def diagnose_node(state: SentinelState):
    return diagnostician_agent(state)


# ----------------------------
# REMEDIATION AGENT
# ----------------------------
def remediate_node(state: SentinelState):
    fix = remediate(state["issue"])
    return {"fix": fix}


# ----------------------------
# VERIFICATION AGENT
# ----------------------------
def verify_node(state: SentinelState):
    logs = get_system_logs()
    error_count = len([l for l in logs if "ERROR" in str(l)])

    # NOTE: remediation is simulated (mcp_server.execute_system_command never
    # actually mutates system state), so verification will keep failing until
    # the retry cap is hit. This mirrors the spec's "Read-only/Simulated"
    # requirement for execute_system_command.
    if error_count > 3:
        return {"verified": False}
    return {"verified": True}


# ----------------------------
# ROUTER (LOOP CONTROL)
# ----------------------------
def route(state: SentinelState) -> Literal["retry", "__end__"]:
    if not state["verified"] and state["retry"] < 2:
        return "retry"
    return "__end__"


# ----------------------------
# RETRY NODE
# ----------------------------
def retry_node(state: SentinelState):
    return {"retry": state.get("retry", 0) + 1}


# ----------------------------
# BUILD GRAPH
# ----------------------------
graph = StateGraph(SentinelState)

graph.add_node("monitor", monitor_node)
graph.add_node("diagnose", diagnose_node)
graph.add_node("remediate", remediate_node)
graph.add_node("verify", verify_node)
graph.add_node("retry", retry_node)

graph.set_entry_point("monitor")

graph.add_edge("monitor", "diagnose")
graph.add_edge("diagnose", "remediate")
graph.add_edge("remediate", "verify")

graph.add_conditional_edges(
    "verify",
    route,
    {
        "retry": "retry",
        "__end__": END
    }
)

graph.add_edge("retry", "diagnose")

app = graph.compile()
