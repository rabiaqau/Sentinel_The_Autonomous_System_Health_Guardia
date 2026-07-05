import textwrap

WIDTH = 70


def _wrap(text: str, indent: str = "   ") -> str:
    text = (text or "").strip()
    if not text:
        return indent + "(none)"
    return "\n".join(
        textwrap.fill(line, width=WIDTH, initial_indent=indent, subsequent_indent=indent)
        for line in text.splitlines()
        if line.strip()
    )


def format_run_report(state: dict) -> str:
    """Turn the raw LangGraph state dict from main.py into a readable report."""
    logs = state.get("logs", [])
    error_count = sum(1 for l in logs if len(l) > 3 and l[3] == "ERROR")
    warn_count = sum(1 for l in logs if len(l) > 3 and l[3] == "WARN")
    info_count = sum(1 for l in logs if len(l) > 3 and l[3] == "INFO")

    fix = state.get("fix") or {}
    verified = state.get("verified")
    retry = state.get("retry", 0)

    lines = []
    lines.append("=" * WIDTH)
    lines.append("SENTINEL RUN REPORT".center(WIDTH))
    lines.append("=" * WIDTH)

    lines.append("\n1. MONITOR")
    lines.append(f"   Logs analyzed: {len(logs)}  (ERROR: {error_count}, WARN: {warn_count}, INFO: {info_count})")
    lines.append(_wrap(state.get("monitor_report", "")))

    lines.append("\n2. DIAGNOSIS (root cause)")
    lines.append(_wrap(state.get("issue", "")))

    lines.append("\n3. REMEDIATION")
    lines.append(_wrap(fix.get("proposal", "(no proposal)")))
    lines.append(f"   Result: {fix.get('execution_result') or 'N/A'}")

    lines.append("\n4. VERIFICATION")
    lines.append(f"   Verified:     {'YES' if verified else 'NO'}")
    lines.append(f"   Retries used: {retry}")
    if not verified:
        lines.append(_wrap(
            "Note: remediation is simulated, so it can't actually lower the "
            "error count between retries — ending unverified after the retry "
            "cap is expected, not a failure."
        ))

    lines.append("\n" + "=" * WIDTH)
    return "\n".join(lines)


def format_query_result(question: str, result) -> str:
    """Format ask_database()'s return value for terminal display."""
    lines = []
    lines.append("-" * WIDTH)
    lines.append(f"Q: {question}")
    lines.append("-" * WIDTH)

    if isinstance(result, str):
        lines.append(_wrap(result, indent=""))
    elif isinstance(result, dict) and "error" in result:
        lines.append(f"SQL generated: {result.get('sql', '')}")
        lines.append(f"Error: {result['error']}")
    elif isinstance(result, dict):
        lines.append(f"SQL generated: {result.get('sql', '')}")
        lines.append(f"Rows returned: {result.get('result_count', 0)}")
        lines.append("")
        lines.append(_wrap(result.get("analysis", ""), indent=""))
    else:
        lines.append(str(result))

    lines.append("-" * WIDTH)
    return "\n".join(lines)
