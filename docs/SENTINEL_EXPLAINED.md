---
title: "Sentinel — The Autonomous System Health Guardian"
subtitle: "A Complete, Plain-English Guide to Every File in the Codebase"
author: "Prepared for Rabia Shaheen"
date: "July 2026"
geometry: margin=1in
fontsize: 11pt
toc: true
toc-depth: 2
colorlinks: true
linkcolor: blue
---

\newpage

# 1. What Sentinel Is, in Plain Language

Imagine you run a small website. Behind the scenes there are servers doing the work —
one server handles web traffic, another runs the database. All day long, these
servers write down everything that happens in **log files**: "request handled OK,"
"warning: running low on memory," "error: database timed out," and so on.

If something goes wrong, a human engineer normally has to:

1. Notice that something is wrong (usually by staring at logs or getting paged at 2am).
2. Figure out *why* it's wrong, often by remembering similar problems from the past.
3. Decide on a fix and apply it, carefully, so they don't make things worse.
4. Check whether the fix actually worked.

**Sentinel automates all four of those steps using AI agents** — small, specialized
programs that each do one job well, the same way a real Site Reliability Engineering
(SRE) team splits work between a monitoring person, an investigator, and someone who
applies fixes.

On top of that, Sentinel also lets a human ask plain-English questions about the
infrastructure — like *"which servers are overloaded right now?"* — and get a real,
accurate answer without writing any SQL.

This document walks through **every single file** in the project, explains what it
does, why it exists, and how it connects to everything else — written so that
someone who did not write the code (or is relearning it) can follow along.

## 1.1 The Four Agents

Sentinel is built around four "agents." An agent, in this context, is not a robot —
it's a small AI-powered worker with one job, built using a framework called
**CrewAI**. Each agent has:

- A **role** (who it is — e.g. "System Monitor")
- A **goal** (what it's trying to achieve)
- A **backstory** (context that shapes how it reasons)
- A set of **tools** (the only actions it's allowed to take)

The four agents are:

| Agent | Job |
|---|---|
| **Monitor** | Reads recent logs and decides: is anything abnormal happening? |
| **Diagnostician** | If something's wrong, figures out *why*, using a history of past incidents |
| **Remediation** | Proposes a safe fix and — carefully — applies it |
| **Data Intelligence** | Answers plain-English questions by writing and running real SQL |

## 1.2 The Two Other Big Pieces

Besides the four agents, two more pieces hold everything together:

- **LangGraph** — a tool for building a *workflow* out of steps, including loops. It's
  what makes Sentinel go "Monitor -> Diagnose -> Remediate -> Verify, and if Verify
  fails, go back and try diagnosing again" instead of just running once and stopping.
- **The MCP Server** (short for "MCP gateway") — a single, central module that is the
  *only* place allowed to touch real system resources: the log database, the
  knowledge base, and the "command execution" system. No agent is allowed to reach
  around it. This matters because it's much easier to enforce safety rules (like
  "never run `rm -rf`") in one guarded doorway than to scatter that logic across four
  different agents.

\newpage

# 2. The Big Picture: How a Run Actually Works

When you run the program, here is the exact sequence of events:

1. **Monitor** pulls the latest 20 log entries and asks: is this NORMAL or an
   ANOMALY?
2. **Diagnostician** looks at how many ERROR/WARNING logs there are, searches a
   knowledge base of past incidents for anything similar, and writes a plain-English
   explanation of the likely root cause.
3. **Remediation** reads that root cause and proposes a fix — for example, "scale up
   the service" — then tries to actually run it. Before anything runs, it passes
   through a safety check that can block dangerous commands.
4. **Verify** checks whether the problem actually went away.
5. If it didn't, and Sentinel hasn't already retried twice, it loops back to step 2
   and tries again. After two retries, it gives up and reports the final state.

This is the "self-healing loop" the project is built around, and it is drawn out
visually in `docs/sentinel_diagram.html` and `docs/ARCHITECTURE.md`, alongside this
document.

Separately, at any time, you can ask the **Data Intelligence** agent a question in
English — this doesn't go through the loop above; it's an independent request/response
tool.

\newpage

# 3. Folder-by-Folder, File-by-File

The project is organized like this:

```
sentinel/
├── main.py                        entry point — runs the whole loop once
├── agents/                        the four AI agents
│   ├── monitor.py
│   ├── diagnostician.py
│   ├── remediation.py
│   └── data_intelligence.py
├── graph/
│   └── sentinel_graph.py          the LangGraph workflow that wires agents together
├── mcp_server/
│   └── server.py                  the single gateway to logs, DB, KB, commands
├── database/
│   ├── db.py                      thin SQLite wrapper
│   ├── system_telemetry.db        the actual data (servers, logs, incidents)
│   └── seed_incidents.py          one-off script that created the incidents table
├── knowledge_base/
│   ├── incidents.txt              hand-written notes on known failure patterns
│   └── retriever.py               turns the knowledge base into a searchable index
├── utils/
│   ├── config.py                  environment variables + tracing setup
│   ├── llm.py                     builds the AI model every agent uses
│   └── logger.py                  logging setup (available, not yet wired in)
├── test_*.py                      six small scripts to test each piece by hand
├── requirements.txt               Python packages this project needs
├── commands.txt                   setup commands for a new machine
└── .env                           your API keys (never shared/committed)
```

We'll go through every one of these, in the order the code actually runs — starting
with the foundation (config, database, MCP gateway), then the four agents, then the
workflow that ties them together, then the entry point.

\newpage

## 3.1 `utils/config.py` — Setup and Observability

**What it's for:** loading your API keys from the `.env` file, and turning on
"observability" (a fancy word for *being able to see what the AI actually did,
step by step, after the fact*) if you've set one up.

```python
def setup_observability():
    api_key = os.getenv("LANGCHAIN_API_KEY")
    if not api_key:
        return False          # no key? do nothing, run normally

    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGCHAIN_PROJECT", "sentinel")
    ...
    import litellm
    litellm.success_callback.append("langsmith")
    return True
```

**In plain terms:** if you never set up a LangSmith account (a free service for
watching what AI agents did), this function quietly does nothing, and the whole
project runs exactly the same. If you *do* add a key, every AI call — from all four
agents — gets recorded and becomes viewable on smith.langchain.com, which is exactly
what the assignment asks for as a required screenshot.

The one subtle detail: Sentinel's agents talk to the AI model through a library
called `litellm` (which CrewAI uses internally), not directly through LangChain. So
this function has to register the tracer with *both* systems, or half the calls
would go untracked.

---

## 3.2 `utils/llm.py` — The Model Factory

**What it's for:** one single place that says "here is which AI model to use, and
how creative it should be allowed to be."

```python
def get_crewai_llm():
    return LLM(model="gpt-4o-mini", temperature=0, api_key=api_key)
```

Every one of the four agents calls this function to get its model. `temperature=0`
means "be as consistent and literal as possible, don't get creative" — appropriate
for a system that's generating SQL queries and safety-relevant commands, where you
want predictability, not creative writing.

---

## 3.3 `utils/logger.py` — Logging (Available, Not Yet Used)

**What it's for:** sets up Python's standard logging so that, later, any part of the
code could write structured log lines instead of plain `print()` statements. It's
defined but not currently called from anywhere else — it's there for when you want
to add more detailed run-by-run logging.

\newpage

## 3.4 `database/db.py` — Talking to the Database

**What it's for:** the *only* class in the whole project that speaks directly to the
SQLite database file. Everything else asks this class to do database work on its
behalf.

```python
class Database:
    def __init__(self, db_path="database/system_telemetry.db"):
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()

    def run_query(self, query: str):
        self.cursor.execute(query)
        return self.cursor.fetchall()

    def get_schema(self):
        # reads SQLite's own internal tables to build:
        # {"servers": ["server_id", "hostname", ...], "logs": [...], "incidents": [...]}
```

`run_query()` is simple: hand it any SQL text, get back the rows. `get_schema()` is
more interesting — it automatically reads the database's own structure (table and
column names) rather than having them typed out by hand somewhere. This matters a
lot for the Data Intelligence agent (section 3.10): it's what lets that agent know
exactly which tables and columns are real, so it can be stopped from inventing ones
that don't exist.

---

## 3.5 `database/system_telemetry.db` — The Actual Data

This is not code, it's the data file itself — a small SQLite database with three
tables:

- **`servers`** — 2 rows. `web-prod-1` is healthy (45% CPU). `db-prod-1` is **under
  critical load** (88.5% CPU, 92.3% memory) — this one matters a lot later, because
  it's what makes the safety guardrail actually trigger when tested.
- **`logs`** — 5,000 rows of sample Auth-Service log entries, a mix of INFO, WARNING,
  and ERROR levels.
- **`incidents`** — 4 rows describing past (and one ongoing) incident. **This table
  did not exist in the original project** — the assignment specifically requires it,
  so it was added, with entries that tie back to the real server and log data (for
  example, an incident describing exactly the high-CPU/high-memory situation
  `db-prod-1` is currently in).

---

## 3.6 `database/seed_incidents.py` — How the Incidents Table Was Built

**What it's for:** a one-time setup script (you don't need to run it again unless you
want to reset the data). It creates the `incidents` table and inserts four realistic
rows: two resolved incidents matching the notes in `knowledge_base/incidents.txt`,
and one currently-open incident describing the live critical-load condition.

\newpage

## 3.7 `knowledge_base/incidents.txt` — Hand-Written Institutional Knowledge

**What it's for:** three short sentences of plain-English domain knowledge, written
by a human, describing patterns engineers have learned over time:

> "Auth-Service failures often occur due to database connection spikes or memory
> saturation during peak load."

This is the "textbook" half of what the Diagnostician agent learns from. The
`incidents` table (above) is the "case history" half. Both get fed into the same
search system, described next.

---

## 3.8 `knowledge_base/retriever.py` — The Knowledge Search Engine (RAG)

**What it's for:** this is the piece that lets the Diagnostician agent search past
knowledge *by meaning*, not just by exact keyword match. The technique is called
**RAG — Retrieval-Augmented Generation** — a very common pattern in modern AI systems:
instead of an AI model trying to remember everything, you store your own documents in
a searchable index, and the AI looks things up before answering, the same way a
person would search their notes before answering a question.

Here's how it works, step by step:

1. `_load_documents()` reads `incidents.txt` and also pulls every row from the
   `incidents` table, turning each into a sentence like: *"Incident on SRV-002
   (Auth-Service), severity HIGH, status RESOLVED. Root cause: Database connection
   pool exhaustion... Resolution: Increased connection pool size..."*
2. `_get_collection()` converts each of those sentences into a list of numbers (an
   "embedding") using an OpenAI model, and stores them in a small local database
   called **Chroma**, saved to disk in `knowledge_base/chroma_store/`. This only
   happens once — if the data's already there, it's reused instead of rebuilt.
3. `retrieve(query, k=3)` takes a new question, turns it into numbers the same way,
   and finds the 3 stored sentences whose numbers are "closest" — which in practice
   means *closest in meaning*, not just matching words.

**Why this matters:** when tested with the query *"Auth-Service memory database
failure,"* it correctly found all three relevant historical entries, even though none
of them used that exact phrase. This is what lets the Diagnostician reason from real
precedent instead of guessing.

*Note: if you ever edit `incidents.txt` or add new rows to the `incidents` table,
call `reindex()` (or delete the `chroma_store` folder) so the search index picks up
the change — it does not update automatically.*

\newpage

## 3.9 `mcp_server/server.py` — The Gateway (and the Safety Rules)

**What it's for:** the single door through which every agent must pass to touch
anything real. The assignment specifically requires this: *"The MCP Server must act
as the only entry point for agents to interact with the system."* It exposes exactly
four functions:

- `get_system_logs()` — the most recent 20 log entries.
- `execute_system_command(command)` — tries to run a proposed fix, but only after
  passing it through safety rules (below).
- `query_knowledge_base(query)` — hands off to the search engine described above.
- `query_database(sql)` — runs raw SQL and safely reports errors instead of crashing.

### The Safety Rules, Explained

This is one of the most important parts of the whole project, because it's what
stops an AI agent from doing something destructive.

```python
ALWAYS_BLOCKED_COMMANDS = ["rm -rf", "format"]
HIGH_RISK_COMMANDS = ["reboot", "shutdown", "system_reboot"]

def execute_system_command(command):
    if any(cmd in command.lower() for cmd in ALWAYS_BLOCKED_COMMANDS):
        return "BLOCKED: Destructive command is never permitted"

    if any(cmd in command.lower() for cmd in HIGH_RISK_COMMANDS):
        if get_critical_load_servers():   # real query against the servers table
            return "BLOCKED: High-risk command rejected — critical load detected"

    return f"Executed safely: {command}"
```

There are **two tiers of protection**, on purpose:

1. **Always blocked, no exceptions** — things like `rm -rf` (delete everything) or
   `format` (wipe a disk). There's never a legitimate reason for an automated agent to
   run these, so they're refused no matter what.
2. **Blocked only under certain conditions** — things like `reboot` or `shutdown`.
   These aren't inherently evil (rebooting an idle server might be fine), but they're
   dangerous *if the system is already under heavy load*, because a reboot at the
   wrong moment can make an outage much worse. So this tier runs a real, live check
   against the `servers` table: is any server currently over 85% CPU or memory? If
   yes, the command is blocked. If no, it's allowed.

This second rule is not hypothetical — because `db-prod-1` is seeded at 88.5% CPU and
92.3% memory in the actual database, if you try `execute_system_command("sudo
reboot")` right now, you will genuinely see it get blocked, because the code checked
real data and found a real problem.

\newpage

## 3.10 `agents/monitor.py` — Agent #1: The Watcher

**What it's for:** decide, from recent logs, whether anything is wrong.

The pattern used here is the same one repeated for all four agents, so it's worth
understanding once, carefully:

```python
@tool("Get System Logs")
def get_logs_tool():
    return str(get_system_logs())        # the ONLY way this agent can see logs

monitor_agent = Agent(
    role="System Monitor",
    goal="Continuously watch system logs and telemetry to detect anomalies...",
    tools=[get_logs_tool],
    llm=get_crewai_llm(),
)

monitor_task = Task(
    description="Use the Get System Logs tool ... analyze for anomalies",
    expected_output="- status: NORMAL or ANOMALY\n- issue: ...",
    agent=monitor_agent,
)

def monitor_system():
    crew = Crew(agents=[monitor_agent], tasks=[monitor_task])
    return crew.kickoff().raw
```

Four ingredients, every time:

- A **tool** — a small Python function wrapped with `@tool`, which is the *only*
  action the agent is allowed to take. Here, that's "fetch logs."
- An **Agent** — its identity: what it's called, what it's trying to do, which tools
  it's allowed to use.
- A **Task** — the actual instructions for this specific run, and what shape the
  answer should take.
- A **Crew** — CrewAI's term for "one or more agents assigned to one or more tasks,
  run together." Here it's the simplest possible case: one agent, one task.

`monitor_system()` is the plain Python function that the rest of the codebase
actually calls — nothing outside this file needs to know CrewAI is even involved.

---

## 3.11 `agents/diagnostician.py` — Agent #2: The Investigator

**What it's for:** figure out *why* something is wrong, using the knowledge base
(section 3.8) instead of guessing.

```python
def diagnostician_agent(state):
    logs = state.get("logs", [])
    error_count = len([l for l in logs if "ERROR" in str(l)])
    warn_count  = len([l for l in logs if "WARN" in str(l)])

    task = Task(description=f"...ERROR={error_count}, WARN={warn_count}...",
                agent=diagnostician_agent_def)
    result = Crew(agents=[diagnostician_agent_def], tasks=[task]).kickoff()
    return {"issue": result.raw}
```

This function is directly plugged into the workflow (section 3.13) as one of its
steps — it's called with the shared "state" (a dictionary carrying logs and other
info between steps) and returns an update to that state.

**Before this project was refactored**, this file didn't call an AI model at all — it
just picked a canned sentence from a fixed list based on simple counting (`if
error_count > 5: issue = "..."`). Now, those counts are only used as *evidence handed
to the agent*, which genuinely searches the knowledge base and writes its own
reasoning. When tested, it correctly connected the live anomaly to two matching
historical incidents about memory saturation and connection pool exhaustion.

---

## 3.12 `agents/remediation.py` — Agent #3: The Fixer

**What it's for:** propose a safe fix for the diagnosed problem, then actually try to
apply it — through the safety gateway.

```python
def remediate(diagnosis):
    result = Crew(agents=[remediation_agent_def], tasks=[remediation_task]) \
                .kickoff(inputs={"diagnosis": diagnosis})
    command = _extract_command(result.raw)     # plain regex, not another AI call

    if not command or command.upper() == "NO_ACTION":
        return {"proposal": result.raw, "command": "NO_ACTION", "execution_result": None}

    execution_result = execute_command_tool.run(command=command)  # -> safety rules
    return {"proposal": result.raw, "command": command, "execution_result": execution_result}
```

One design choice worth calling out: **`_extract_command()` uses plain text pattern
matching (regex), not another AI call**, to pull the actual proposed command out of
the agent's answer. This matters because the *previous* version of this file never
even looked at what the AI proposed — it always ran a hardcoded placeholder command
called `"simulated_fix"`, no matter what the agent actually suggested. That meant the
safety rules in the MCP gateway were never really being tested against real agent
output. Now, whatever the agent actually proposes is what gets checked and run.

---

## 3.13 `agents/data_intelligence.py` — Agent #4: The Analyst

**What it's for:** let a person ask a plain-English question and get back a real
answer, grounded in a real SQL query against the real database — never a guess.

This is the most involved agent, because it runs in four clear steps:

**Step 1 — Write the SQL.** The agent is given the *exact, real* database structure
(from `db.get_schema()` in section 3.4) and told: only use tables/columns that
actually exist; compare text case-insensitively; and if the question can't be
answered from this data at all, respond with the special phrase `INVALID_QUERY`
instead of guessing.

**Step 2 — Double-check the SQL, without AI.** `validate_sql()` is a plain Python
function (no AI involved) that walks through every word in the generated SQL and
checks: is this a normal SQL keyword, a real table/column name, a number, a quoted
value, or a name introduced by `AS`? If it finds *anything* it doesn't recognize, it
refuses to run the query. This is a safety net that works even if the AI model
ignores its instructions — a second, independent line of defense.

**Step 3 — Run it.** The validated query is executed for real, capped at 20 rows so
a huge result can't be accidentally returned.

**Step 4 — Explain the results.** A second AI step reads the *actual returned rows*
(not just the question) and writes a short Summary, notes any Anomalies, and assigns
a Risk Level.

### Answering honestly when it can't answer

```python
if "INVALID_QUERY" in sql:
    return ("I can't answer that from the available data. Sentinel's database only "
             f"contains these tables: {', '.join(schema.keys())}. ...")
```

Tested live with *"What is the CEO's favorite color?"* — the agent correctly says it
can't answer, instead of making something up. This satisfies the assignment's
specific requirement for "graceful degradation."

### A real bug that was found and fixed

While testing this agent, a genuine bug turned up: the *same* AI agent object was
being reused for both Step 1 (write SQL) and Step 4 (explain results) within one
request. It turns out CrewAI agents quietly remember some internal state between
runs, so occasionally Step 4 would answer with the leftover instruction from Step 1
(`"INVALID_QUERY"`) even when the actual data was perfectly normal. The fix was to
build a **fresh agent object for each step** — same personality/instructions, but no
shared memory between them. This is the kind of subtle bug you only catch by actually
running the code multiple times and checking the real output, which is exactly what
was done here.

Two smaller bugs were also found and fixed the same way:

- The safety-check step (`validate_sql`) didn't recognize counting functions like
  `COUNT(*)` or `GROUP BY`, so any "how many X per Y" question failed even with
  perfectly correct SQL. Fixed by teaching it to recognize those.
- A generated query compared text like `status = 'open'` against data stored as
  `'OPEN'` — and since SQLite treats those as different strings, it silently returned
  zero results. Fixed by instructing the AI to always compare text case-insensitively.

\newpage

## 3.14 `graph/sentinel_graph.py` — The Workflow That Ties Everything Together

**What it's for:** this is the "spine" of the whole self-healing loop — the part that
decides *what happens after what*, including the retry logic. It's built using
**LangGraph**, a tool designed specifically for building step-by-step AI workflows,
including ones with loops.

First, it defines the shared "state" — the information that gets passed from one step
to the next, like a clipboard everyone writes on:

```python
class SentinelState(TypedDict):
    logs: list
    monitor_report: str
    issue: str
    fix: dict | None
    verified: bool
    retry: int
```

Then it defines five small steps ("nodes"), each one just a thin wrapper calling into
the real agent files described above:

```python
def monitor_node(state):   return {"logs": get_system_logs(), "monitor_report": monitor_system(), "issue": ""}
def diagnose_node(state):  return diagnostician_agent(state)
def remediate_node(state): return {"fix": remediate(state["issue"])}
def verify_node(state):
    error_count = len([l for l in get_system_logs() if "ERROR" in str(l)])
    return {"verified": error_count <= 3}
def retry_node(state):     return {"retry": state.get("retry", 0) + 1}
```

Notice that `verify_node` is **not** an AI call — it's a plain fact-check against real
data. That's intentional: you don't want to ask an AI's *opinion* about whether a
problem is fixed, you want to check the actual system.

Finally, it wires the steps together in the exact shape the assignment asks for:

```
Monitor -> Diagnose -> Remediate -> Verify
                                    │
                    ┌───────────────┴───────────────┐
              verified, or already          not verified, and
              retried twice                  fewer than 2 retries
                    │                                │
                   END                    Retry (count += 1) -> back to Diagnose
```

**Before the refactor**, this file had its own separate, fake copy of monitor/diagnose/
remediate/verify logic that never called the real agent files at all — so the
LangGraph workflow and the four "real" agents were two disconnected implementations
that happened to sit in the same project. Now, every step here genuinely calls the
corresponding agent.

**One thing worth understanding about the retry loop:** because
`execute_system_command()` in the MCP gateway is intentionally simulated (per the
assignment's own instructions — it never really changes anything), the error count
never actually goes down. So `verify_node` will keep saying "not verified," and the
loop will run through `Diagnose -> Remediate -> Verify -> Retry` **twice**, and then
correctly stop. That's not a bug — it's the retry-and-give-up behavior working
exactly as designed, just against a simulated environment where the "fix" can't
really take effect.

\newpage

## 3.15 `main.py` — Where It All Starts

```python
from utils.config import setup_observability
setup_observability()

from graph.sentinel_graph import app

result = app.invoke({
    "logs": [], "monitor_report": "", "issue": "",
    "fix": None, "verified": False, "retry": 0,
})
print(result)
```

This is the whole entry point: turn on tracing if configured, load the compiled
workflow, run it once starting from an empty state, and print whatever the final
state ended up being. Running `python main.py` is how you see the entire loop play
out end to end.

---

## 3.16 The `test_*.py` Files

Six small, standalone scripts, one per piece, meant to be run by hand while
developing — not a formal test suite, just quick "does this still work" checks:

- `test_db.py` — confirms the database connection works at all.
- `test_mcp.py` — exercises the gateway directly: fetch logs, try a safe command, try
  a blocked one, search the knowledge base, run a raw query.
- `test_monitor.py` — runs just the Monitor agent.
- `test_diagnostician.py` — runs Monitor then Diagnostician.
- `test_remediation.py` — runs Monitor, Diagnostician, then Remediation.
- `test_data_intelligence.py` — asks the Data Intelligence agent one question.

Two of these (`test_diagnostician.py` and `test_remediation.py`) were **broken**
before this refactor — they called a function named `diagnose()` that never actually
existed in `agents/diagnostician.py` (the real function was always called
`diagnostician_agent`, and it expects different input). Both have been corrected and
now run successfully.

---

## 3.17 Setup Files: `requirements.txt`, `commands.txt`, `.env`

- **`requirements.txt`** lists every Python package the project needs — `crewai`,
  `langgraph`, `chromadb` (the search engine), `langsmith` (for tracing), and a few
  others. A few listed packages (`sqlalchemy`, `pandas`, `pypdf`) aren't actually used
  by any current code — they're just headroom in case you extend the project later.
- **`commands.txt`** is the copy-pasteable setup recipe for a brand-new machine. It
  had a small typo (it created an environment called `sentinel_project` but then told
  you to activate one called `sentinel_clean`) — this has been corrected.
- **`.env`** holds your secrets: your OpenAI API key (required for everything to
  work), a flag that silences an unrelated CrewAI popup, and an optional LangSmith key
  for tracing. This file should never be shared publicly or committed somewhere
  public, since it contains your real API key.

\newpage

# 4. What Was Actually Broken, and What Was Fixed

For a quick-reference summary, here is everything that was found and corrected:

1. **The workflow and the agents were disconnected.** `graph/sentinel_graph.py` had
   its own fake copy of the logic and never called the real `agents/*.py` files at
   all. *Fixed — every step now calls the real agent.*
2. **A required database table was missing.** The assignment requires `servers`,
   `logs`, and `incidents` tables; only the first two existed. *Fixed — added and
   seeded with realistic data.*
3. **No real "AI team" framework was used.** All four "agents" were just plain
   functions calling the AI model directly, not actual CrewAI agents. *Fixed — all
   four rebuilt as real CrewAI Agents/Tasks/Crews.*
4. **The Diagnostician didn't really investigate anything.** It picked a canned
   sentence from a fixed if/else ladder — no AI reasoning, no real knowledge search.
   *Fixed — real vector search (RAG) over a knowledge base, with AI reasoning over
   what it finds.*
5. **Out-of-scope questions weren't handled gracefully.** The code checked for a
   special phrase the AI was never actually told to produce. *Fixed — the AI is now
   explicitly instructed when and how to say "I can't answer that."*
6. **The safety rule was a fixed list, not aware of real system state.** Dangerous
   commands were always blocked outright, rather than being blocked specifically
   during a real "critical load" condition as the assignment asks. *Fixed — the
   gateway now checks live server data before deciding.*
7. **The Remediation agent's proposed fix was never actually checked.** The code
   always ran a fake placeholder command instead of whatever the AI proposed, so the
   safety rules were never really being tested. *Fixed — the real proposed command is
   extracted and passed through the safety check.*
8. **Two test files were broken** (calling a function that didn't exist). *Fixed.*
9. **No tracing/observability was wired up.** *Fixed — LangSmith support added,
   activates automatically once you add your own key.*
10. **A subtle CrewAI bug caused incorrect answers.** Reusing one AI agent object
    across two sequential steps caused instructions from the first step to leak into
    the second. *Fixed — each step now gets its own fresh agent.*
11. **The SQL safety-checker rejected valid queries** (like counting rows) and a
    case-sensitivity mismatch caused some correct questions to silently return zero
    results. *Both fixed.*

# 5. What's Left for You Personally

Everything above is done and has been tested by actually running it. The one
remaining item needs *your own* action, because it requires a personal account:

- **LangSmith tracing** — sign up for a free account at smith.langchain.com, create
  an API key, and paste it into `.env` as `LANGCHAIN_API_KEY`. Then run
  `python test_data_intelligence.py` again and take a screenshot of the resulting
  trace on the LangSmith website — this is one of the assignment's required
  deliverables.

# 6. How to Run It

```bash
conda activate sentinel_project
cd ~/Desktop/sentinel

python main.py                    # run the full self-healing loop once
python test_monitor.py            # or run just one piece at a time
python test_data_intelligence.py  # ask a natural-language question
```

Every run makes real calls to OpenAI's API, so each one takes roughly 20–40 seconds
and does cost a small amount of API credit. The knowledge-base search index is only
built once and reused after that.

# 7. Where the Other Deliverables Are

- `POSTMORTEM.md` — a written incident report, built from real output of an actual
  run of this system (not invented).
- `docs/ARCHITECTURE.md` and `docs/sentinel_diagram.html` — the visual diagram of the
  agent hierarchy, the MCP gateway, and the LangGraph workflow.
- This document — a complete explanation of the code itself.
