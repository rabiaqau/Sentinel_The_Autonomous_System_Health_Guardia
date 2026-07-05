Sentinel: The Autonomous System Health Guardian 
Welcome

Welcome to Sentinel, a hands-on project where you will build an intelligent autonomous system capable of monitoring infrastructure, diagnosing failures, suggesting recovery actions, and answering operational questions using natural language.

Instead of building a single AI assistant, you will design a team of specialized AI agents that collaborate together just like a real Site Reliability Engineering (SRE) team. Throughout this project, you will learn how modern AI systems combine reasoning, orchestration, databases, retrieval systems, and production workflows into one intelligent platform.

Project Overview

Modern cloud platforms generate enormous amounts of telemetry every second. Logs, metrics, alerts, and incidents constantly flow through the system, making it impossible for human engineers to manually investigate every issue.

Sentinel is designed to solve this challenge.

It continuously monitors the health of the infrastructure, investigates abnormal behavior, determines the most likely root cause, recommends safe remediation actions, and verifies whether the problem has been resolved. At the same time, Sentinel serves as an intelligent data assistant, allowing administrators to ask questions about their infrastructure in plain English without writing SQL queries.

Project Purpose

The primary purpose of this project is to demonstrate how multiple AI agents can collaborate to solve complex operational problems autonomously.

Rather than relying on one large model to perform every task, each agent is responsible for a specific role. This separation of responsibilities makes the system easier to maintain, more reliable, and closer to how real production AI systems are designed.

By the end of this project, you will have built a complete autonomous monitoring platform that can reason about infrastructure events while also providing intelligent access to operational data.

Learning Goals

This project is designed to expose you to several modern AI engineering concepts that are widely used in production systems.

You will learn how to build a multi-agent architecture using CrewAI, orchestrate complex workflows with LangGraph, implement Retrieval-Augmented Generation (RAG) for knowledge-based reasoning, translate natural language into SQL queries, design an MCP server as the central communication gateway, and add production-grade safety mechanisms and observability.

More importantly, you will understand how all of these technologies work together inside a real-world AI application instead of studying them individually.

What You Will Build

During this project, you will build an autonomous platform composed of four specialized AI agents that communicate and collaborate to solve infrastructure problems.

The system begins by monitoring logs and telemetry for unusual behavior. Once an anomaly is detected, another agent investigates the issue using a knowledge base to identify the likely cause. A remediation agent then proposes or simulates corrective actions while respecting predefined safety rules. Finally, a verification stage determines whether the issue has been resolved or whether another diagnostic cycle is required.

Alongside this self-healing workflow, Sentinel also includes a data intelligence interface capable of converting natural language questions into SQL queries, enabling users to explore infrastructure data without knowing SQL.

System Architecture

The architecture follows a modular design where every component has a clearly defined responsibility.

The AI agents focus exclusively on reasoning and decision-making. The MCP server acts as the secure gateway between the agents and external resources such as system logs, the knowledge base, and the SQL database. LangGraph orchestrates the interactions between the agents and manages the system's self-healing workflow. Finally, LangSmith records every step of execution to provide complete visibility into the reasoning process.

This modular architecture reflects how enterprise AI systems are commonly designed for scalability, maintainability, and security.

Project Objectives

By completing Sentinel, you will create a system capable of detecting infrastructure anomalies, diagnosing root causes using external knowledge, proposing safe remediation strategies, verifying recovery, and continuously repeating the process whenever necessary.

The system will also answer infrastructure-related questions in natural language by automatically generating SQL queries against a telemetry database. When users ask questions outside the available database schema, the system should respond honestly and gracefully instead of inventing information.

These objectives emphasize both technical correctness and responsible AI behavior.

Expected Deliverables

At the end of the project, you will produce three major deliverables.

The first deliverable is a fully modular Sentinel codebase containing the CrewAI agents, LangGraph workflow, MCP server, database connector, retrieval pipeline, and supporting components.

The second deliverable is a technical post-mortem report describing a simulated infrastructure incident. The report should explain how the agents detected the issue, what evidence they collected, which SQL queries supported the investigation, and how the final remediation resolved the problem.

The final deliverable is a visual architecture diagram illustrating both the hierarchy of the AI agents and the LangGraph workflow, clearly showing how information flows through the system from monitoring to verification.

Development Approach

This project will be developed incrementally rather than building everything at once.

We will first establish the overall project structure before implementing each component individually. Every agent will be developed and tested independently, followed by the MCP server, the retrieval system, the natural language SQL interface, the LangGraph orchestration, and finally the production safety features and observability.

This step-by-step approach mirrors professional software development practices and ensures that every component is fully understood before integrating it into the complete Sentinel platform.

Final Note

Sentinel is more than an AI chatbot or a monitoring dashboard. It is a complete autonomous operations platform that combines multiple AI techniques into a single intelligent system. By the end of this project, you will have implemented an architecture that closely resembles modern AI-powered operational platforms used to monitor, investigate, and maintain complex cloud-native environments.