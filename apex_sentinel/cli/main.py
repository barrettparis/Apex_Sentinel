import argparse
import sys
import json
import asyncio
import subprocess
from typing import Optional, Dict, Any, List
from pathlib import Path

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn

from apex_sentinel.utils.logging import setup_logging
from apex_sentinel.core.config import settings
from apex_sentinel.core.orchestrator import Orchestrator
from apex_sentinel.models.core import Target
from apex_sentinel.tools.registry import registry
from apex_sentinel.tools.network.nmap import NmapTool
from apex_sentinel.agents.explorer import explorer_agent
from apex_sentinel.agents.scanner import scanner_agent
from apex_sentinel.agents.attacker import attacker_agent
from apex_sentinel.agents.stealth import stealth_agent
from apex_sentinel.agents.remediator import remediator_agent
from apex_sentinel.agents.quantum import quantum_agent

console = Console()


def display_scan_results(results: Dict[str, Any]) -> None:
    table = Table(
        title="Scan Results",
        show_header=True,
        header_style="bold magenta"
    )
    table.add_column("Port", style="cyan", justify="right")
    table.add_column("State", style="green")
    table.add_column("Service", style="yellow")
    table.add_column("Version", style="white")

    ports_list = results.get("ports", [])
    if not ports_list:
        console.print("[yellow]No open ports found[/yellow]")
        return

    for p in ports_list:
        version = p.get('version') or ''
        table.add_row(str(p['number']), p['state'], p['service'], version)

    console.print(table)


def display_vulnerabilities(vulns: List[Dict[str, Any]]) -> None:
    if not vulns:
        console.print("[green]No significant vulnerabilities found[/green]")
        return

    table = Table(
        title="Vulnerabilities",
        show_header=True,
        header_style="bold red"
    )
    table.add_column("Severity", style="bold")
    table.add_column("ID", style="cyan")
    table.add_column("Description", style="white")

    for v in vulns:
        severity = v.get('severity', 'unknown').upper()
        style = "white"
        if severity == "CRITICAL":
            style = "bold red"
        elif severity == "HIGH":
            style = "red"
        elif severity == "MEDIUM":
            style = "yellow"
        elif severity == "LOW":
            style = "green"

        cve = v.get('cve_id') or v.get('template_id') or 'Unknown'
        desc = v.get('name') or v.get('description') or 'No description'

        table.add_row(severity, cve, desc, style=style)

    console.print(table)


async def scan_command(target: str, ports: str, output: Optional[str]) -> None:
    registry.register(NmapTool())
    tool = registry.get("nmap")

    if not tool:
        console.print("[bold red]Error:[/bold red] Nmap tool not available")
        sys.exit(1)

    try:
        try:
            Target(ip=target, port_range=ports)
        except ValueError:
            try:
                Target(domain=target, port_range=ports)
            except ValueError:
                console.print(
                    "[bold red]Error:[/bold red] Invalid target specified"
                )
                sys.exit(1)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(description=f"Scanning {target}...", total=None)
            result = await tool.execute(target=target, ports=ports)

        console.print(
            Panel(f"[bold]Scan Results for {target}[/bold]", style="blue")
        )
        display_scan_results(result)

        if output:
            out_path = Path(output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            console.print(f"[green]Results saved to {out_path}[/green]")

    except Exception as e:
        console.print(f"[bold red]Scan failed:[/bold red] {e}")
        sys.exit(1)


async def agent_explorer_command(target: str) -> None:
    try:
        console.print(
            f"[bold blue]Starting Explorer Agent on {target}[/bold blue]"
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(
                description="Running Explorer Agent...",
                total=None
            )
            result = await explorer_agent(target)

        console.print(
            Panel("[bold]Explorer Agent Report[/bold]", style="cyan")
        )

        if result.get("scan_results"):
            display_scan_results(result["scan_results"])
        elif result.get("scan_results", {}).get("error"):
            console.print(
                f"[red]Scan Error: {result['scan_results']['error']}[/red]"
            )

        if result.get("analysis"):
            console.print(
                Panel(
                    Markdown(result["analysis"]),
                    title="AI Analysis",
                    style="green"
                )
            )

    except Exception as e:
        console.print(f"[bold red]Agent execution failed:[/bold red] {e}")
        sys.exit(1)


async def agent_scanner_command(target: str) -> None:
    try:
        console.print(
            f"[bold blue]Starting Scanner Agent on {target}[/bold blue]"
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(
                description="Running Scanner Agent...",
                total=None
            )
            result = await scanner_agent(target)

        console.print(Panel("[bold]Scanner Agent Report[/bold]", style="cyan"))

        vulns = result.get("vulnerabilities", [])
        display_vulnerabilities(vulns)

        if result.get("scan_results", {}).get("error"):
            console.print(
                f"[red]Scan Error: {result['scan_results']['error']}[/red]"
            )

        if result.get("analysis"):
            console.print(
                Panel(
                    Markdown(result["analysis"]),
                    title="AI Analysis",
                    style="green"
                )
            )

    except Exception as e:
        console.print(f"[bold red]Agent execution failed:[/bold red] {e}")
        sys.exit(1)


async def agent_attacker_command(target: str) -> None:
    try:
        console.print(
            f"[bold blue]Starting Attacker Agent on {target}[/bold blue]"
        )

        dummy_vulns = [
            {
                "cve_id": "CVE-2017-0144",
                "severity": "critical",
                "description": "EternalBlue SMB Remote Code Execution",
                "affected_service": "microsoft-ds"
            }
        ]

        console.print(
            "[yellow]Note: Using dummy vulnerabilities for CLI agent test.[/yellow]"
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(
                description="Running Attacker Agent...",
                total=None
            )
            result = await attacker_agent(target, dummy_vulns)

        console.print(Panel("[bold]Attacker Agent Report[/bold]", style="red"))

        if result.get("exploit_plan"):
            plan = result['exploit_plan']
            console.print(f"[bold]Exploit Plan:[/bold] {plan.get('module')}")
            console.print(f"[italic]{plan.get('reason')}[/italic]")

        if result.get("exploit_result"):
            console.print("[bold]Exploit Result:[/bold]")
            console.print(result["exploit_result"])

        if result.get("log"):
            console.print("[bold]Logs:[/bold]")
            for entry in result["log"]:
                console.print(f"- {entry}")

    except Exception as e:
        console.print(f"[bold red]Agent execution failed:[/bold red] {e}")
        sys.exit(1)


async def agent_stealth_command(target: str, session_id: Optional[int] = None) -> None:
    try:
        console.print(
            f"[bold blue]Starting Stealth Agent on {target}[/bold blue]"
        )

        if not session_id:
            console.print(
                "[yellow]Warning: No session ID provided. "
                "Simulating session ID 1.[/yellow]"
            )
            session_id = 1

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(
                description="Running Stealth Agent...",
                total=None
            )
            result = await stealth_agent(target, session_id)

        console.print(
            Panel("[bold]Stealth Agent Report[/bold]", style="magenta")
        )

        if result.get("persistence_plan"):
            plan = result['persistence_plan']
            console.print(
                f"[bold]Persistence:[/bold] {plan.get('method')} "
                f"({plan.get('module')})"
            )
            console.print(f"[italic]{plan.get('reason')}[/italic]")

        if result.get("results"):
            console.print("[bold]Execution Results:[/bold]")
            for res in result["results"]:
                status = res.get('data', {}).get('success')
                color = "green" if status else "red"
                console.print(
                    f"- [{color}]{res.get('type', 'unknown').upper()}: "
                    f"{status}[/{color}]"
                )

        if result.get("log"):
            console.print("[bold]Logs:[/bold]")
            for entry in result["log"]:
                console.print(f"- {entry}")

    except Exception as e:
        console.print(f"[bold red]Agent execution failed:[/bold red] {e}")
        sys.exit(1)


async def agent_remediator_command(target: str) -> None:
    try:
        console.print(
            f"[bold blue]Starting Remediator Agent on {target}[/bold blue]"
        )

        dummy_findings = [
            {
                "type": "vulnerability",
                "id": "CVE-2017-0144",
                "severity": "critical",
                "description": "EternalBlue SMB Remote Code Execution"
            },
            {
                "type": "vulnerability",
                "id": "CVE-2021-44228",
                "severity": "critical",
                "description": "Log4Shell Remote Code Execution"
            }
        ]

        console.print(
            "[yellow]Note: Using dummy findings for CLI agent test.[/yellow]"
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(
                description="Running Remediator Agent...",
                total=None
            )
            result = await remediator_agent(target, dummy_findings)

        console.print(
            Panel("[bold]Remediator Agent Report[/bold]", style="green")
        )

        if result.get("prioritized_risks"):
            table = Table(title="Prioritized Risks", show_header=True)
            table.add_column("Level", style="bold")
            table.add_column("ID", style="cyan")
            table.add_column("Justification")

            for risk in result["prioritized_risks"]:
                level = risk.get('risk_level')
                style = "red" if level in ["Critical", "High"] else "yellow"
                table.add_row(
                    level,
                    risk.get('id'),
                    risk.get('justification'),
                    style=style
                )
            console.print(table)

        if result.get("remediation_plan"):
            console.print("\n[bold]Remediation Plan:[/bold]")
            for item in result["remediation_plan"]:
                console.print(
                    f"\n[cyan]{item.get('title')}[/cyan] "
                    f"(Risk: {item.get('risk_id')})"
                )
                for step in item.get('steps', []):
                    console.print(f"  - {step}")
                if item.get('code_snippet'):
                    console.print(
                        Panel(
                            item.get('code_snippet'),
                            title="Code",
                            style="white"
                        )
                    )

        if result.get("executive_report"):
            console.print(
                Panel(
                    Markdown(result["executive_report"]),
                    title="Executive Report",
                    style="blue"
                )
            )

    except Exception as e:
        console.print(f"[bold red]Agent execution failed:[/bold red] {e}")
        sys.exit(1)


async def agent_quantum_command(target: str) -> None:
    try:
        console.print(
            f"[bold blue]Starting Quantum Agent on {target}[/bold blue]"
        )

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(
                description="Running Quantum Agent...",
                total=None
            )
            result = await quantum_agent(target)

        console.print(
            Panel("[bold]Quantum Agent Report[/bold]", style="magenta")
        )

        if result.get("crypto_inventory"):
            console.print("[bold]Crypto Inventory:[/bold]")
            for item in result["crypto_inventory"]:
                console.print(f"- {item}")

        if result.get("vulnerabilities"):
            console.print("\n[bold red]Quantum Vulnerabilities:[/bold red]")
            for v in result["vulnerabilities"]:
                console.print(
                    f"- [red]{v['algorithm']}[/red]: "
                    f"{v['status']} - {v['threat']}"
                )

        if result.get("simulation_result"):
            console.print("\n[bold]Quantum Simulation:[/bold]")
            sim = result["simulation_result"]
            if "error" in sim:
                console.print(f"[red]Error: {sim['error']}[/red]")
            else:
                console.print(f"Circuit: {sim.get('circuit')}")
                console.print(f"Message: {sim.get('message')}")
                console.print(f"Results: {sim.get('results')}")

        if result.get("recommendations"):
            console.print(
                Panel(
                    Markdown(result["recommendations"]),
                    title="PQC Recommendations",
                    style="green"
                )
            )

    except Exception as e:
        console.print(f"[bold red]Agent execution failed:[/bold red] {e}")
        sys.exit(1)


def _print_explorer_summary(report: Dict[str, Any]):
    exp = report.get("explorer", {})
    console.print("\n[bold cyan]Network Reconnaissance[/bold cyan]")
    if "scan_results" in exp:
        display_scan_results(exp["scan_results"])

    if "analysis" in exp:
        console.print(
            Panel(
                Markdown(exp['analysis']),
                title="Recon Analysis",
                style="cyan"
            )
        )


def _print_scanner_summary(report: Dict[str, Any]):
    scan = report.get("scanner", {})
    console.print("\n[bold yellow]Vulnerability Scanning[/bold yellow]")
    if "subdomains" in scan:
        console.print(f"Subdomains found: {len(scan['subdomains'])}")
    if "live_urls" in scan:
        console.print(f"Live URLs: {len(scan['live_urls'])}")

    display_vulnerabilities(scan.get("vulnerabilities", []))

    if "analysis" in scan:
        console.print(
            Panel(
                Markdown(scan['analysis']),
                title="Vuln Analysis",
                style="yellow"
            )
        )


def _print_attack_graph_summary(report: Dict[str, Any]):
    graph = report.get("attack_graph", {})
    if graph:
        console.print("\n[bold white]Attack Graph[/bold white]")
        console.print(f"Nodes: {graph.get('nodes', 0)}")
        console.print(f"Edges: {graph.get('edges', 0)}")
        console.print(
            f"Critical Targets: {len(graph.get('critical_paths', []))}"
        )


def _print_swarm_summary(report: Dict[str, Any]):
    swarm_res = report.get("swarm", {})
    if swarm_res:
        console.print("\n[bold red]Adversarial Swarm Results[/bold red]")
        if swarm_res.get("success"):
            best = swarm_res["best_agent"]
            console.print(
                f"[green]Swarm Success![/green] Best Agent: "
                f"{best['agent_id']} ({best['strategy']})"
            )
            console.print(f"Score: {best['score']:.2f}")
        else:
            console.print("[red]Swarm Failed to Compromise Target[/red]")

        console.print(
            f"Total Agents: {len(swarm_res.get('all_results', []))}"
        )


def _print_attacker_summary(report: Dict[str, Any]):
    attacker = report.get("attacker", {})
    if attacker:
        console.print("\n[bold red]Exploitation Phase[/bold red]")
        if attacker.get("status") == "skipped":
            console.print(
                f"[yellow]Status: Skipped "
                f"({attacker.get('reason')})[/yellow]"
            )
        else:
            plan = attacker.get("exploit_plan", {})
            if plan:
                console.print(
                    f"Target Vuln: {plan.get('cve_id', 'Unknown')}"
                )
                console.print(f"Module: {plan.get('module', 'None')}")

            result = attacker.get("exploit_result", {})
            if result.get("job_id"):
                console.print(
                    f"[bold green]Exploit Launched! "
                    f"Job ID: {result['job_id']}[/bold green]"
                )

            if result.get("session_id"):
                console.print(
                    f"[bold green]Session Opened! "
                    f"ID: {result['session_id']}[/bold green]"
                )

            if "error" in result:
                console.print(
                    f"[bold red]Exploit Failed: {result['error']}[/bold red]"
                )

            if attacker.get("log"):
                console.print("Logs:")
                for log in attacker["log"]:
                    console.print(f"  - {log}")


def _print_stealth_summary(report: Dict[str, Any]):
    stealth = report.get("stealth", {})
    if stealth:
        console.print(
            "\n[bold magenta]Post-Exploitation / Stealth[/bold magenta]"
        )
        if "error" in stealth:
            console.print(f"[red]Error: {stealth['error']}[/red]")
        else:
            plan = stealth.get("persistence_plan", {})
            if plan:
                console.print(
                    f"Persistence: {plan.get('method')} "
                    f"({plan.get('module')})"
                )

            results = stealth.get("results", [])
            if results:
                console.print("Actions Executed:")
                for res in results:
                    status = res.get('data', {}).get('success')
                    color = "green" if status else "red"
                    console.print(
                        f"  - [{color}]{res.get('type', 'unknown').upper()}: "
                        f"{status}[/{color}]"
                    )


def _print_remediator_summary(report: Dict[str, Any]):
    remediator = report.get("remediator", {})
    if remediator:
        console.print("\n[bold green]Remediation Phase[/bold green]")
        if remediator.get("status") == "skipped":
            console.print(
                f"[yellow]Status: Skipped "
                f"({remediator.get('reason')})[/yellow]"
            )
        else:
            if remediator.get("prioritized_risks"):
                console.print(
                    f"Risks Identified: "
                    f"{len(remediator['prioritized_risks'])}"
                )
            if remediator.get("executive_report"):
                console.print(
                    Panel(
                        Markdown(
                            remediator["executive_report"][:1000] + "..."
                        ),
                        title="Executive Summary Preview",
                        style="green"
                    )
                )


def _print_quantum_summary(report: Dict[str, Any]):
    quantum = report.get("quantum", {})
    if quantum:
        console.print(
            "\n[bold magenta]Quantum Security Assessment[/bold magenta]"
        )
        if "error" in quantum:
            console.print(f"[red]Error: {quantum['error']}[/red]")
        else:
            vulns = quantum.get("vulnerabilities", [])
            if vulns:
                console.print(
                    f"[red]Quantum Vulnerabilities: {len(vulns)}[/red]"
                )
                for v in vulns:
                    console.print(
                        f"  - {v.get('algorithm')}: {v.get('threat')}"
                    )

            sim = quantum.get("simulation_result", {})
            if sim and "message" in sim:
                console.print(f"Simulation: {sim['message']}")


async def mission_command(
    target: str,
    output: Optional[str],
    mode: Optional[str] = None,
    swarm: bool = False
) -> None:
    try:
        console.print(
            Panel(
                f"[bold white]Yo! Let's get this party started. "
                f"Target: {target}[/bold white]\n"
                f"Mode: {mode or 'default'}\nSwarm: {swarm}",
                style="blue"
            )
        )

        orchestrator = Orchestrator(sandbox_mode=mode)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=True,
        ) as progress:
            progress.add_task(description="Executing Mission...", total=None)
            report = await orchestrator.run_mission(
                target,
                use_swarm=swarm
            )

        console.print(
            Panel(
                f"[bold green]MISSION ACCOMPLISHED! REPORT FOR: "
                f"{target}[/bold green]",
                style="green"
            )
        )

        _print_explorer_summary(report)
        _print_scanner_summary(report)
        _print_attack_graph_summary(report)
        _print_swarm_summary(report)
        _print_attacker_summary(report)
        _print_stealth_summary(report)
        _print_remediator_summary(report)
        _print_quantum_summary(report)

        # Live Mode Results
        if "live_results" in report:
            console.print("\n[bold red]Live Attack Results[/bold red]")
            console.print_json(data=report["live_results"])

        if output:
            out_path = Path(output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            console.print(f"[green]Full mission report saved to {out_path}[/green]")

    except Exception as e:
        console.print(f"[bold red]Mission failed:[/bold red] {e}")
        sys.exit(1)


def handle_config(args: argparse.Namespace) -> None:
    if args.show:
        console.print("[bold]Current Configuration:[/bold]")
        # Dump settings and mask secrets
        config_dict = settings.model_dump()

        # Helper to serialize SecretStr
        def serialize(v):
            if hasattr(v, 'get_secret_value'):
                return "********"  # Manually mask
            return v

        clean_config = {}
        for k, v in config_dict.items():
            clean_config[k] = serialize(v)

        console.print_json(data=clean_config)
    else:
        console.print("Use --show to display configuration")


def handle_version(args: argparse.Namespace) -> None:
    console.print("[bold blue]Apex Sentinel v0.1.0[/bold blue]")


def handle_scan(args: argparse.Namespace) -> None:
    asyncio.run(scan_command(args.target, args.ports, args.output))


def handle_agent(args: argparse.Namespace) -> None:
    if args.agent_type == "explorer":
        asyncio.run(agent_explorer_command(args.target))
    elif args.agent_type == "scanner":
        asyncio.run(agent_scanner_command(args.target))
    elif args.agent_type == "attacker":
        asyncio.run(agent_attacker_command(args.target))
    elif args.agent_type == "stealth":
        asyncio.run(agent_stealth_command(args.target, args.session))
    elif args.agent_type == "remediator":
        asyncio.run(agent_remediator_command(args.target))
    elif args.agent_type == "quantum":
        asyncio.run(agent_quantum_command(args.target))
    else:
        console.print(
            "[bold red]Error:[/bold red] Please specify an agent type "
            "(e.g., explorer, scanner, attacker, stealth, remediator, quantum)"
        )


def handle_mission(args: argparse.Namespace) -> None:
    asyncio.run(
        mission_command(args.target, args.output, args.mode, args.swarm)
    )


def handle_gui(args: argparse.Namespace) -> None:
    """Launch the Web GUI"""
    host = "127.0.0.1"
    port = 8000
    url = f"http://{host}:{port}"
    
    console.print(Panel(
        f"[bold cyan]INITIALIZING GRAPHICAL INTERFACE[/bold cyan]\n"
        f"Access Point: [underline]{url}[/underline]",
        style="blue"
    ))
    
    # Run the API server via subprocess to avoid library conflicts
    try:
        subprocess.run(
            [
                sys.executable, "-m", "uvicorn",
                "apex_sentinel.api.server:app",
                "--host", host,
                "--port", str(port),
                "--loop", "asyncio",
                "--http", "h11"
            ],
            check=True
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Shutting down GUI...[/yellow]")
    except Exception as e:
        console.print(f"[bold red]Failed to start GUI server:[/bold red] {e}")


def main() -> None:
    setup_logging()

    parser = argparse.ArgumentParser(
        description="Apex Sentinel - Autonomous Penetration Testing Platform"
    )
    subparsers = parser.add_subparsers(
        dest="command",
        help="Available commands"
    )

    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan a target")
    scan_parser.add_argument("target", help="Target IP or domain")
    scan_parser.add_argument(
        "--ports",
        default="1-1000",
        help="Port range (default: 1-1000)"
    )
    scan_parser.add_argument("--output", help="Output file path")

    # Agent command
    agent_parser = subparsers.add_parser(
        "agent",
        help="Run an autonomous agent"
    )
    agent_subparsers = agent_parser.add_subparsers(
        dest="agent_type",
        help="Agent type"
    )

    # Explorer agent
    explorer_parser = agent_subparsers.add_parser(
        "explorer",
        help="Run explorer agent"
    )
    explorer_parser.add_argument("target", help="Target IP or domain")

    # Scanner agent
    scanner_parser = agent_subparsers.add_parser(
        "scanner",
        help="Run scanner agent"
    )
    scanner_parser.add_argument("target", help="Target IP or domain")

    # Attacker agent
    attacker_parser = agent_subparsers.add_parser(
        "attacker",
        help="Run attacker agent"
    )
    attacker_parser.add_argument("target", help="Target IP or domain")

    # Stealth agent
    stealth_parser = agent_subparsers.add_parser(
        "stealth",
        help="Run stealth agent"
    )
    stealth_parser.add_argument("target", help="Target IP or domain")
    stealth_parser.add_argument(
        "--session",
        type=int,
        help="Active session ID"
    )

    # Remediator agent
    remediator_parser = agent_subparsers.add_parser(
        "remediator",
        help="Run remediator agent"
    )
    remediator_parser.add_argument("target", help="Target IP or domain")

    # Quantum agent
    quantum_parser = agent_subparsers.add_parser(
        "quantum",
        help="Run quantum agent"
    )
    quantum_parser.add_argument("target", help="Target IP or domain")

    # Mission command
    mission_parser = subparsers.add_parser("mission", help="Run full mission")
    mission_parser.add_argument(
        "target",
        help="Target IP, domain, or 'auto' for sandbox"
    )
    mission_parser.add_argument("--output", help="Output file path")
    mission_parser.add_argument(
        "--mode",
        help="Sandbox mode (docker, mirage, external, live, local)"
    )
    mission_parser.add_argument(
        "--swarm",
        action="store_true",
        help="Enable adversarial swarm mode"
    )

    # Config command
    config_parser = subparsers.add_parser(
        "config",
        help="Configuration management"
    )
    config_parser.add_argument(
        "--show",
        action="store_true",
        help="Show current configuration"
    )

    # Version command
    subparsers.add_parser("version", help="Show version information")

    # GUI command
    gui_parser = subparsers.add_parser("gui", help="Launch the visual dashboard")

    args = parser.parse_args()

    if args.command == "scan":
        handle_scan(args)
    elif args.command == "agent":
        handle_agent(args)
    elif args.command == "mission":
        handle_mission(args)
    elif args.command == "config":
        handle_config(args)
    elif args.command == "version":
        handle_version(args)
    elif args.command == "gui":
        handle_gui(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
