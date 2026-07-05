import json

from crewai import Agent, Task, Crew

from utils.llm import get_crewai_llm
from database.db import Database

db = Database()

def _new_data_intelligence_agent() -> Agent:
    """Build a fresh Agent instance per task invocation.

    CrewAI Agents cache internal executor state across Crew runs, so reusing
    one Agent object across two sequential Crew().kickoff() calls in the same
    request (SQL generation, then interpretation) leaks instructions from the
    first task into the second. Each pipeline step gets its own instance.
    """
    return Agent(
        role="Data Intelligence Analyst",
        goal=(
            "Translate natural language questions about infrastructure health into correct "
            "SQLite queries against the telemetry schema, and explain results clearly. "
            "Never invent tables, columns, or data that are not in the schema or the query results."
        ),
        backstory=(
            "You are a senior SRE data analyst who is scrupulously honest about the limits of "
            "the data available to you. When a question cannot be answered from the schema, "
            "you say so plainly instead of guessing."
        ),
        llm=get_crewai_llm(),
        verbose=False,
    )


# ----------------------------
# CLEAN SQL OUTPUT
# ----------------------------
def clean_sql(sql: str) -> str:
    sql = sql.strip()
    sql = sql.replace("```sql", "")
    sql = sql.replace("```", "")
    return sql.strip()


# ----------------------------
# FORMAT SCHEMA
# ----------------------------
def format_schema(schema: dict) -> str:
    return "\n".join(
        f"{table}({', '.join(cols)})"
        for table, cols in schema.items()
    )


# ----------------------------
# VALIDATE ONLY TABLE + COLUMN USAGE
# ----------------------------
def validate_sql(sql: str, schema: dict):
    allowed_tables = set(schema.keys())
    allowed_columns = set()

    for cols in schema.values():
        allowed_columns.update(cols)

    # remove punctuation that breaks naive splitting
    cleaned = (
        sql.replace(";", " ")
           .replace(",", " ")
           .replace("(", " ")
           .replace(")", " ")
    )

    tokens = cleaned.split()

    prev_token = None
    for t in tokens:
        token = t.strip()

        # a column/table alias introduced by AS is user-defined, not schema
        if prev_token and prev_token.lower() == "as":
            prev_token = token
            continue

        prev_token = token

        # ignore SQL keywords
        if token.lower() in [
            "select", "from", "where", "order", "by",
            "limit", "and", "or", "asc", "desc", "*",
            "group", "having", "distinct", "as", "not", "is", "null",
            "count", "sum", "avg", "min", "max", "upper", "lower"
        ]:
            continue

        # ignore operators
        if token in ["=", ">", "<", ">=", "<=", "!="]:
            continue

        # valid table
        if token in allowed_tables:
            continue

        # valid column
        if token in allowed_columns:
            continue

        # ignore string literals
        if "'" in token or '"' in token:
            continue

        # ignore numbers
        if token.replace(".", "").isdigit():
            continue

        return False, token

    return True, None


# ----------------------------
# MAIN AGENT
# ----------------------------
def ask_database(question: str):

    schema = db.get_schema()
    schema_text = format_schema(schema)

    sql_task = Task(
        description=(
            "You are a strict SQLite SQL generator.\n\n"
            "RULES:\n"
            "- Output ONLY SQL, nothing else\n"
            "- NO markdown, NO explanations, NO backticks\n"
            "- DO NOT invent tables or columns that are not in the schema below\n"
            "- Text values (e.g. status, severity) may be stored in any case — compare "
            "them case-insensitively, e.g. UPPER(status) = 'OPEN'\n"
            "- If the question CANNOT be answered using only this schema "
            "(e.g. it asks about something not represented in any table/column, "
            "like personal opinions, external facts, or data that isn't stored here), "
            "output exactly: INVALID_QUERY\n\n"
            f"SCHEMA:\n{schema_text}\n\n"
            f"QUESTION:\n{question}\n\n"
            "SQL:"
        ),
        expected_output="A single raw SQL statement, or the literal string INVALID_QUERY",
        agent=_new_data_intelligence_agent(),
    )

    sql_crew = Crew(agents=[sql_task.agent], tasks=[sql_task], verbose=False)
    raw_sql = sql_crew.kickoff().raw
    sql = clean_sql(raw_sql)

    if "INVALID_QUERY" in sql:
        return (
            "I can't answer that from the available data. Sentinel's database only "
            f"contains these tables: {', '.join(schema.keys())}. Please ask a question "
            "about server health, logs, or incidents."
        )

    # VALIDATION (deterministic safety gate, not LLM-based)
    valid, bad_token = validate_sql(sql, schema)

    if not valid:
        return {
            "sql": sql,
            "error": f"Invalid token detected: {bad_token}"
        }

    # EXECUTE
    try:
        rows = db.run_query(sql)
    except Exception as e:
        return {
            "sql": sql,
            "error": str(e)
        }

    rows = rows[:20]

    # INTERPRETATION
    interpret_task = Task(
        description=(
            "You are a senior SRE analyst. Analyze the query results below and answer "
            "the original question.\n\n"
            f"QUESTION:\n{question}\n\n"
            f"DATA:\n{json.dumps(rows)}"
        ),
        expected_output="A Summary, any Anomalies observed, and a Risk Level (LOW/MEDIUM/HIGH).",
        agent=_new_data_intelligence_agent(),
    )

    interpret_crew = Crew(agents=[interpret_task.agent], tasks=[interpret_task], verbose=False)
    analysis = interpret_crew.kickoff().raw

    return {
        "sql": sql,
        "result_count": len(rows),
        "analysis": analysis
    }
