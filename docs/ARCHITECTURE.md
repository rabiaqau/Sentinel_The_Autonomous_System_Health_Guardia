# Sentinel — Architecture & Workflow

## Agent hierarchy & MCP gateway

```mermaid
flowchart TB
    subgraph Agents["CrewAI Agents"]
        M["Monitor Agent<br/>detect anomalies"]
        D["Diagnostician Agent<br/>RAG root-cause analysis"]
        R["Remediation Agent<br/>propose + execute safe fixes"]
        Q["Data Intelligence Agent<br/>NL2SQL"]
    end

    MCP["MCP Server (gateway)<br/>get_system_logs · execute_system_command<br/>query_knowledge_base · query_database"]

    M --> MCP
    D --> MCP
    R --> MCP
    Q --> MCP

    MCP --> Logs["System Logs & Telemetry<br/>(SQLite: logs)"]
    MCP --> KB["Knowledge Base<br/>(Chroma RAG: incidents.txt + incidents table)"]
    MCP --> DB["SQL Database<br/>(servers · logs · incidents)"]
    MCP --> Exec["System Command Execution<br/>(simulated, safety-checked)"]
```

## LangGraph self-healing workflow

```mermaid
flowchart LR
    Monitor --> Diagnose --> Remediate --> Verify
    Verify -- "verified OR retry>=2" --> End(["END"])
    Verify -- "NOT verified AND retry<2" --> Retry["Retry (retry += 1)"]
    Retry -.-> Diagnose
```

See `sentinel_diagram.html` for a rendered, presentation-ready version of both diagrams.
