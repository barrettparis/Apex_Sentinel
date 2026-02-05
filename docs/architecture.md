# Apex Sentinel Architecture

## Overview

Apex Sentinel is built upon the **LangGraph** framework, enabling stateful, multi-turn interactions between LLM-driven agents. Unlike linear automation scripts, Apex Sentinel uses a graph-based orchestration model where a "Supervisor" node dynamically routes tasks to specialized agents based on the evolving context of the penetration test.

## Core Components

### 1. The Orchestrator (`MastermindOrchestrator`)
Located in `apex_sentinel/core/orchestrator.py`, this is the entry point for missions. It initializes the `MissionState` and compiles the LangGraph workflow.

*   **Supervisor Node**: An LLM node that analyzes the `MissionState` (history, scan results, vulnerabilities) and decides the `next_agent`.
*   **Routing Logic**: Conditional edges in the graph route execution to the selected agent (Explorer, Scanner, Attacker, etc.).

### 2. The Agents
Each agent is a sub-graph or a specialized function designed for a specific phase of the Cyber Kill Chain.

*   **Explorer**: Wraps `NmapTool`. Responsible for host discovery and port scanning.
*   **Scanner**: Wraps `NucleiTool`, `SubfinderTool`, and `HttpxTool`. Responsible for web application vulnerability discovery.
*   **Attacker**: Interfaces with Metasploit (via `pymetasploit3`) or custom exploit logic. It requires explicit human approval or a safe sandbox mode to execute.
*   **Stealth**: Handles post-exploitation tasks like persistence and log evasion simulation.
*   **Remediator**: Aggregates findings from all previous agents to generate a prioritized remediation report.
*   **Quantum**: Analyzes cryptographic posture for Post-Quantum Cryptography (PQC) compliance.

### 3. Sandbox Management
Safety is paramount. Apex Sentinel abstracts the target environment via the `SandboxManager`.

*   **Docker Mode**: Uses the Docker SDK to spawn isolated containers (e.g., `vulnerables/web-dvwa`) on a custom internal network (`apex_sentinel_isolated`).
*   **Mirage Mode**: Generates complex, multi-container network topologies.
*   **External Mode**: Connects to pre-provisioned labs via SSH or VPN.
*   **Live Mode**: (Experimental) Allows interaction with real networks, guarded by strict authorization files and "kill switches".

### 4. Data Flow

1.  **Initialization**: User starts a mission via CLI.
2.  **Sandbox Setup**: The Orchestrator spins up the requested environment.
3.  **Loop**:
    *   Supervisor reads state -> Selects Agent.
    *   Agent executes tools -> Updates State (e.g., adds open ports, found CVEs).
    *   Control returns to Supervisor.
4.  **Termination**: When the Supervisor determines the mission is complete (or remediation is done), the graph terminates.
5.  **Reporting**: Results are aggregated into a JSON report and displayed via the Rich CLI.

## Directory Structure

