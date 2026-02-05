import argparse
import sys
import logging
import json
import asyncio
from typing import Optional
from pathlib import Path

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

async def scan_command(target: str, ports: str, output: str):
    # Register tools
    registry.register(NmapTool())
    tool = registry.get("nmap")
    
    if not tool:
        logging.error("Nmap tool not available")
        sys.exit(1)
        
    try:
        # Validate target input via model
        try:
            Target(ip=target, port_range=ports)
        except ValueError:
            try:
                Target(domain=target, port_range=ports)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting scan on {target}")
        result = await tool.execute(target=target, ports=ports)
        
        # Print results
        print("\n" + "="*60)
        print(f"HEY! HERE ARE THE SCAN RESULTS FOR {target}")
        print("="*60)
        
        ports_list = result.get("ports", [])
        if ports_list:
            print(f"{'PORT':<10} {'STATE':<10} {'SERVICE':<20} {'VERSION'}")
            print("-" * 60)
            for p in ports_list:
                version = p.get('version') or ''
                print(f"{p['number']:<10} {p['state']:<10} {p['service']:<20} {version}")
        else:
            print("No open ports found")
        print("="*60 + "\n")
        
        if output:
            out_path = Path(output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            logging.info(f"Results saved to {out_path}")
            
    except Exception as e:
        logging.error(f"Scan failed: {e}")
        sys.exit(1)

async def agent_explorer_command(target: str):
    try:
        # Validate target input via model
        try:
            Target(ip=target)
        except ValueError:
            try:
                Target(domain=target)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting Explorer Agent on {target}")
        result = await explorer_agent(target)
        
        print("\n" + "="*60)
        print(f"WHAT'S UP? EXPLORER AGENT REPORT FOR {target}")
        print("="*60)
        
        if result.get("scan_results"):
            print("\n[SCAN RESULTS]")
            scan_res = result["scan_results"]
            if "ports" in scan_res:
                print(f"Open Ports: {len(scan_res['ports'])}")
                for p in scan_res['ports']:
                    print(f"- {p['number']}/{p['state']} ({p['service']})")
            elif "error" in scan_res:
                print(f"Scan Error: {scan_res['error']}")
        
        if result.get("analysis"):
            print("\n[AI ANALYSIS]")
            print(result["analysis"])
            
        print("\n" + "="*60)

    except Exception as e:
        logging.error(f"Agent execution failed: {e}")
        sys.exit(1)

async def agent_scanner_command(target: str):
    try:
        # Validate target input via model
        try:
            Target(ip=target)
        except ValueError:
            try:
                Target(domain=target)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting Scanner Agent on {target}")
        result = await scanner_agent(target)
        
        print("\n" + "="*60)
        print(f"YO! SCANNER AGENT REPORT FOR {target}")
        print("="*60)
        
        vulns = result.get("vulnerabilities", [])
        if vulns:
            print(f"\n[VULNERABILITIES FOUND: {len(vulns)}]")
            for v in vulns:
                severity = v.get('severity', 'unknown').upper()
                cve = v.get('cve_id') or v.get('template_id') or 'Unknown'
                print(f"- [{severity}] {cve}: {v.get('name', 'No name')}")
        elif result.get("scan_results", {}).get("error"):
             print(f"Scan Error: {result['scan_results']['error']}")
        else:
            print("\nNo vulnerabilities found.")
        
        if result.get("analysis"):
            print("\n[AI ANALYSIS]")
            print(result["analysis"])
            
        print("\n" + "="*60)

    except Exception as e:
        logging.error(f"Agent execution failed: {e}")
        sys.exit(1)

async def agent_attacker_command(target: str):
    try:
        # Validate target
        try:
            Target(ip=target)
        except ValueError:
            try:
                Target(domain=target)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting Attacker Agent on {target}")
        
        # For CLI testing, we need to simulate vulnerabilities or run a scan first
        # Here we'll just pass a dummy vulnerability to test the flow if no scan data
        dummy_vulns = [
            {
                "cve_id": "CVE-2017-0144",
                "severity": "critical",
                "description": "EternalBlue SMB Remote Code Execution",
                "affected_service": "microsoft-ds"
            }
        ]
        
        print("Note: Using dummy vulnerabilities for CLI agent test.")
        result = await attacker_agent(target, dummy_vulns)
        
        print("\n" + "="*60)
        print(f"ATTACKER AGENT REPORT FOR {target}")
        print("="*60)
        
        if result.get("exploit_plan"):
            print(f"\n[EXPLOIT PLAN]")
            print(f"Module: {result['exploit_plan'].get('module')}")
            print(f"Reason: {result['exploit_plan'].get('reason')}")
            
        if result.get("exploit_result"):
            print(f"\n[EXPLOIT RESULT]")
            print(result["exploit_result"])
            
        if result.get("log"):
            print(f"\n[LOGS]")
            for entry in result["log"]:
                print(f"- {entry}")
            
        print("\n" + "="*60)

    except Exception as e:
        logging.error(f"Agent execution failed: {e}")
        sys.exit(1)

async def agent_stealth_command(target: str, session_id: Optional[int] = None):
    try:
        # Validate target
        try:
            Target(ip=target)
        except ValueError:
            try:
                Target(domain=target)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting Stealth Agent on {target}")
        
        if not session_id:
            print("Warning: No session ID provided. Stealth agent requires an active session.")
            print("Simulating session ID 1 for testing...")
            session_id = 1

        result = await stealth_agent(target, session_id)
        
        print("\n" + "="*60)
        print(f"STEALTH AGENT REPORT FOR {target}")
        print("="*60)
        
        if result.get("persistence_plan"):
            print(f"\n[PERSISTENCE PLAN]")
            print(f"Method: {result['persistence_plan'].get('method')}")
            print(f"Module: {result['persistence_plan'].get('module')}")
            print(f"Reason: {result['persistence_plan'].get('reason')}")
            
        if result.get("results"):
            print(f"\n[EXECUTION RESULTS]")
            for res in result["results"]:
                print(f"- {res['type'].upper()}: {res['data'].get('status')} - {res['data'].get('details')}")
            
        if result.get("log"):
            print(f"\n[LOGS]")
            for entry in result["log"]:
                print(f"- {entry}")
            
        print("\n" + "="*60)

    except Exception as e:
        logging.error(f"Agent execution failed: {e}")
        sys.exit(1)

async def agent_remediator_command(target: str):
    try:
        # Validate target
        try:
            Target(ip=target)
        except ValueError:
            try:
                Target(domain=target)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting Remediator Agent on {target}")
        
        # Dummy findings for CLI test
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
        
        print("Note: Using dummy findings for CLI agent test.")
        result = await remediator_agent(target, dummy_findings)
        
        print("\n" + "="*60)
        print(f"REMEDIATOR AGENT REPORT FOR {target}")
        print("="*60)
        
        if result.get("prioritized_risks"):
            print(f"\n[PRIORITIZED RISKS]")
            for risk in result["prioritized_risks"]:
                print(f"- [{risk.get('risk_level')}] {risk.get('id')}: {risk.get('justification')}")
                
        if result.get("remediation_plan"):
            print(f"\n[REMEDIATION PLAN]")
            for item in result["remediation_plan"]:
                print(f"\nRisk: {item.get('risk_id')}")
                print(f"Title: {item.get('title')}")
                print("Steps:")
                for step in item.get('steps', []):
                    print(f"  - {step}")
                if item.get('code_snippet'):
                    print(f"Code:\n{item.get('code_snippet')}")
        
        if result.get("executive_report"):
            print(f"\n[EXECUTIVE REPORT]")
            print(result["executive_report"])
            
        print("\n" + "="*60)

    except Exception as e:
        logging.error(f"Agent execution failed: {e}")
        sys.exit(1)

async def agent_quantum_command(target: str):
    try:
        # Validate target
        try:
            Target(ip=target)
        except ValueError:
            try:
                Target(domain=target)
            except ValueError:
                logging.error("Invalid target specified")
                sys.exit(1)

        logging.info(f"Starting Quantum Agent on {target}")
        
        result = await quantum_agent(target)
        
        print("\n" + "="*60)
        print(f"QUANTUM AGENT REPORT FOR {target}")
        print("="*60)
        
        if result.get("crypto_inventory"):
            print(f"\n[CRYPTO INVENTORY]")
            for item in result["crypto_inventory"]:
                print(f"- {item}")
                
        if result.get("vulnerabilities"):
            print(f"\n[QUANTUM VULNERABILITIES]")
            for v in result["vulnerabilities"]:
                print(f"- {v['algorithm']}: {v['status']} - {v['threat']}")
        
        if result.get("simulation_result"):
            print(f"\n[QUANTUM SIMULATION]")
            sim = result["simulation_result"]
            if "error" in sim:
                print(f"Error: {sim['error']}")
            else:
                print(f"Circuit: {sim.get('circuit')}")
                print(f"Message: {sim.get('message')}")
                print(f"Results: {sim.get('results')}")
        
        if result.get("recommendations"):
            print(f"\n[PQC RECOMMENDATIONS]")
            print(result["recommendations"])
            
        print("\n" + "="*60)

    except Exception as e:
        logging.error(f"Agent execution failed: {e}")
        sys.exit(1)

async def mission_command(target: str, output: Optional[str], mode: Optional[str] = None):
    try:
        # Validate target (allow "auto" for sandbox modes)
        if target.lower() != "auto":
            try:
                Target(ip=target)
            except ValueError:
                try:
                    Target(domain=target)
                except ValueError:
                    logging.error("Invalid target specified")
                    sys.exit(1)

        logging.info(f"Initializing Mission for {target} in {mode or 'default'} mode")
        # Pass the CLI mode override to the Orchestrator
        orchestrator = Orchestrator(sandbox_mode=mode)
        report = await orchestrator.run_mission(target)
        
        print("\n" + "="*80)
        print(f"MISSION ACCOMPLISHED! REPORT FOR: {target}")
        print("="*80)
        
        # Explorer Summary
        exp = report.get("explorer", {})
        print(f"\n[NETWORK RECONNAISSANCE]")
        if "scan_results" in exp and "ports" in exp["scan_results"]:
            ports = exp["scan_results"]["ports"]
            print(f"Open Ports: {len(ports)}")
            for p in ports:
                print(f"  {p['number']}/{p['state']} - {p['service']}")
        
        if "analysis" in exp:
            print(f"\nAnalysis:\n{exp['analysis']}")

        # Scanner Summary
        scan = report.get("scanner", {})
        print(f"\n[VULNERABILITY SCANNING]")
        if "subdomains" in scan:
            print(f"Subdomains found: {len(scan['subdomains'])}")
        if "live_urls" in scan:
            print(f"Live URLs: {len(scan['live_urls'])}")
            
        vulns = scan.get("vulnerabilities", [])
        if vulns:
            print(f"\nVulnerabilities Found: {len(vulns)}")
            for v in vulns[:10]:  # Show top 10
                print(f"  [{v.get('severity', 'unknown')}] {v.get('cve_id') or 'ID'}: {v.get('name', 'No Name')}")
            if len(vulns) > 10:
                print(f"  ... and {len(vulns)-10} more")
        
        if "analysis" in scan:
            print(f"\nAnalysis:\n{scan['analysis']}")

        # Attack Graph Summary
        graph = report.get("attack_graph", {})
        if graph:
            print(f"\n[ATTACK GRAPH]")
            print(f"Nodes: {graph.get('nodes', 0)}")
            print(f"Edges: {graph.get('edges', 0)}")
            print(f"Critical Targets: {len(graph.get('critical_paths', []))}")

        # Attacker Summary
        attacker = report.get("attacker", {})
        if attacker:
            print(f"\n[EXPLOITATION PHASE]")
            if attacker.get("status") == "skipped":
                print(f"Status: Skipped ({attacker.get('reason')})")
            else:
                plan = attacker.get("exploit_plan", {})
                if plan:
                    print(f"Target Vuln: {plan.get('cve_id', 'Unknown')}")
                    print(f"Module: {plan.get('module', 'None')}")
                
                result = attacker.get("exploit_result", {})
                if result.get("job_id"):
                    print(f"Exploit Launched! Job ID: {result['job_id']}")
                elif "error" in result:
                    print(f"Exploit Failed: {result['error']}")
                
                if attacker.get("log"):
                    print("Logs:")
                    for log in attacker["log"]:
                        print(f"  - {log}")
        
        # Stealth Summary
        stealth = report.get("stealth", {})
        if stealth:
            print(f"\n[POST-EXPLOITATION / STEALTH]")
            if "error" in stealth:
                print(f"Error: {stealth['error']}")
            else:
                plan = stealth.get("persistence_plan", {})
                if plan:
                    print(f"Persistence: {plan.get('method')} ({plan.get('module')})")
                
                results = stealth.get("results", [])
                if results:
                    print("Actions Executed:")
                    for res in results:
                        print(f"  - {res.get('type', 'unknown').upper()}: {res.get('data', {}).get('status')}")

        # Remediator Summary
        remediator = report.get("remediator", {})
        if remediator:
            print(f"\n[REMEDIATION PHASE]")
            if remediator.get("status") == "skipped":
                print(f"Status: Skipped ({remediator.get('reason')})")
            else:
                if remediator.get("prioritized_risks"):
                    print(f"Risks Identified: {len(remediator['prioritized_risks'])}")
                if remediator.get("executive_report"):
                    print("\n--- Executive Summary ---")
                    # Print first 500 chars of report
                    print(remediator["executive_report"][:500] + "...\n(See full report in output file)")

        # Quantum Summary
        quantum = report.get("quantum", {})
        if quantum:
            print(f"\n[QUANTUM SECURITY ASSESSMENT]")
            if "error" in quantum:
                print(f"Error: {quantum['error']}")
            else:
                vulns = quantum.get("vulnerabilities", [])
                if vulns:
                    print(f"Quantum Vulnerabilities: {len(vulns)}")
                    for v in vulns:
                        print(f"  - {v.get('algorithm')}: {v.get('threat')}")
                
                sim = quantum.get("simulation_result", {})
                if sim and "message" in sim:
                    print(f"Simulation: {sim['message']}")

        # Live Mode Results
        if "live_results" in report:
            print(f"\n[LIVE ATTACK RESULTS]")
            print(json.dumps(report["live_results"], indent=2))

        print("="*80 + "\n")

        if output:
            out_path = Path(output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            logging.info(f"Full mission report saved to {out_path}")

    except Exception as e:
        logging.error(f"Mission failed: {e}")
        sys.exit(1)

def handle_scan(args):
    asyncio.run(scan_command(args.target, args.ports, args.output))

def handle_agent(args):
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
        logging.error("Please specify an agent type (e.g., explorer, scanner, attacker, stealth, remediator, quantum)")

def handle_mission(args):
    asyncio.run(mission_command(args.target, args.output, args.mode))

def handle_config(args):
    if args.show:
        logging.info("Current Configuration:")
        # Dump settings and mask secrets
        config_dict = settings.model_dump()
        for key in config_dict:
            if any(secret in key.lower() for secret in ['key', 'password', 'token', 'secret']):
                config_dict[key] = "********"
        
        print(json.dumps(config_dict, indent=2, default=str))
    else:
        logging.info("Use --show to display configuration")

def handle_version(args):
    print("Apex Sentinel v0.1.0")

def main():
    setup_logging()
    
    parser = argparse.ArgumentParser(description="Apex Sentinel - Autonomous Penetration Testing Platform")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan a target")
    scan_parser.add_argument("target", help="Target IP or domain")
    scan_parser.add_argument("--ports", default="1-1000", help="Port range (default: 1-1000)")
    scan_parser.add_argument("--output", help="Output file path")
    
    # Agent command
    agent_parser = subparsers.add_parser("agent", help="Run an autonomous agent")
    agent_subparsers = agent_parser.add_subparsers(dest="agent_type", help="Agent type")
    
    # Explorer agent
    explorer_parser = agent_subparsers.add_parser("explorer", help="Run explorer agent")
    explorer_parser.add_argument("target", help="Target IP or domain")
    
    # Scanner agent
    scanner_parser = agent_subparsers.add_parser("scanner", help="Run scanner agent")
    scanner_parser.add_argument("target", help="Target IP or domain")
    
    # Attacker agent
    attacker_parser = agent_subparsers.add_parser("attacker", help="Run attacker agent")
    attacker_parser.add_argument("target", help="Target IP or domain")
    
    # Stealth agent
    stealth_parser = agent_subparsers.add_parser("stealth", help="Run stealth agent")
    stealth_parser.add_argument("target", help="Target IP or domain")
    stealth_parser.add_argument("--session", type=int, help="Active session ID")
    
    # Remediator agent
    remediator_parser = agent_subparsers.add_parser("remediator", help="Run remediator agent")
    remediator_parser.add_argument("target", help="Target IP or domain")
    
    # Quantum agent
    quantum_parser = agent_subparsers.add_parser("quantum", help="Run quantum agent")
    quantum_parser.add_argument("target", help="Target IP or domain")
    
    # Mission command
    mission_parser = subparsers.add_parser("mission", help="Run full mission")
    mission_parser.add_argument("target", help="Target IP, domain, or 'auto' for sandbox")
    mission_parser.add_argument("--output", help="Output file path")
    mission_parser.add_argument("--mode", help="Sandbox mode (docker, mirage, external, live, local)")
    
    # Config command
    config_parser = subparsers.add_parser("config", help="Configuration management")
    config_parser.add_argument("--show", action="store_true", help="Show current configuration")
    
    # Version command
    subparsers.add_parser("version", help="Show version information")
    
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
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
