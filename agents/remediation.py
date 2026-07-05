import re

from crewai import Agent, Task, Crew
from crewai.tools import tool

from utils.llm import get_crewai_llm
from mcp_server.server import execute_system_command


@tool("Execute System Command")
def execute_command_tool(command: str) -> str:
    """Execute a proposed remediation command through the safety-checked MCP gateway."""
    return execute_system_command(command)


remediation_agent_def = Agent(
    role="Remediation Specialist",
    goal="Propose the safest possible fix for a diagnosed root cause, and never suggest destructive actions",
    backstory=(
        "You are the SRE on call responsible for fixing production issues without making "
        "them worse. You always prefer the least destructive option (scaling, restarting a "
        "single service, clearing a cache) over blunt instruments like reboots or shutdowns."
    ),
    llm=get_crewai_llm(),
    verbose=False,
)

remediation_task = Task(
    description=(
        "You received the following root cause analysis:\n\n{diagnosis}\n\n"
        "Propose a safe fix. NEVER propose destructive commands (reboot, shutdown, rm -rf, format)."
    ),
    expected_output=(
        "Exactly two lines:\n"
        "- action: short description of the fix\n"
        "- command: a short system command for the fix, or NO_ACTION if none is needed"
    ),
    agent=remediation_agent_def,
)


def _extract_command(text: str) -> str | None:
    match = re.search(r"command:\s*(.+)", text, re.IGNORECASE)
    if not match:
        return None
    command = match.group(1).strip().strip("`").strip()
    return command


def remediate(diagnosis: str):
    """Propose a fix for `diagnosis` and execute it (if safe) via the MCP gateway."""
    crew = Crew(agents=[remediation_agent_def], tasks=[remediation_task], verbose=False)
    result = crew.kickoff(inputs={"diagnosis": diagnosis})
    proposal = result.raw

    command = _extract_command(proposal)

    if not command or command.upper() == "NO_ACTION":
        return {"proposal": proposal, "command": "NO_ACTION", "execution_result": None}

    execution_result = execute_command_tool.run(command=command)

    return {
        "proposal": proposal,
        "command": command,
        "execution_result": execution_result,
    }
