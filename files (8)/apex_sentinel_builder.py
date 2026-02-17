#!/usr/bin/env python3
"""
Apex Sentinel Automated Builder
Automates the entire Aider workflow for building Apex Sentinel
"""

import pexpect
import sys
import time
import re
import json
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('automation.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class AiderAutomation:
    """Automates Aider to build Apex Sentinel progressively"""
    
    # Patterns to detect in Aider's output
    PATTERNS = {
        'completion': r'I HAVE FINISHED',
        'file_prompt': r'Add .+ to the chat\?',
        'yes_no_prompt': r'\(Y\)es/\(N\)o',
        'continue_prompt': r'Press ENTER to continue',
        'error': r'Error:|Exception:|Failed:',
        'waiting': r'Waiting for',
        'thinking': r'Thinking\.\.\.',
        'token_limit': r'token limit|context too long',
        'api_error': r'API error|rate limit|authentication failed',
        'ready': r'>'  # Aider's prompt
    }
    
    def __init__(
        self,
        model: str = None,
        working_dir: str = ".",
        max_retries: int = 3,
        timeout: int = 600  # 10 minutes per operation
    ):
        # Auto-detect model from environment if not specified
        if model is None:
            model = os.getenv('AIDER_MODEL', 'openrouter/qwen/qwq-32b-preview')
        
        self.model = model
        self.working_dir = Path(working_dir)
        self.max_retries = max_retries
        self.timeout = timeout
        self.child: Optional[pexpect.spawn] = None
        self.current_phase = 0
        self.phases = self._load_phases()
        self.state_file = Path("automation_state.json")
        self.load_state()
        
        # Load the minimal instruction block
        self.instruction_block = self._load_instruction_block()
        
        # Load environment variables from .env if it exists
        self._load_env_file()
    
    def _load_instruction_block(self) -> str:
        """Load the minimal instruction block for Qwen 3"""
        block = """
════════════════════════════════════════════════════════════════════════════
🔴 CRITICAL: NO PLACEHOLDERS - PRODUCTION CODE ONLY 🔴
════════════════════════════════════════════════════════════════════════════

❌ FORBIDDEN:
- NO TODO comments
- NO "pass" in functions
- NO mocked/simulated/fake data
- NO placeholders or stubs
- NO hardcoded sample responses

✅ REQUIRED:
- Complete, working implementations
- Real tool integrations (actual subprocess calls)
- Real database operations (SQLAlchemy queries)
- Real AI calls (OpenAI/Anthropic/Ollama APIs)
- Full error handling (try/except blocks)
- Input validation that actually validates
- All tests must pass

❌ WRONG:
    def exploit(target):
        # TODO: implement
        pass

✅ CORRECT:
    async def exploit(target: str) -> ExploitResult:
        msf = MetasploitClient(host=settings.msf_host)
        try:
            result = msf.modules.use('exploit', module)
            return ExploitResult(success=True, data=result)
        except Exception as e:
            return ExploitResult(success=False, error=str(e))

COMPLETION: Say "I HAVE FINISHED" ONLY when 100% complete with zero placeholders.

════════════════════════════════════════════════════════════════════════════
"""
        return block.strip()
    
    def _load_env_file(self):
        """Load environment variables from .env file if it exists"""
        env_file = Path('.env')
        if env_file.exists():
            logger.info("Loading environment variables from .env file")
            with open(env_file) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        if value:  # Only set if value is not empty
                            os.environ[key] = value
                            logger.debug(f"Loaded env var: {key}")
        else:
            logger.debug("No .env file found, using existing environment variables")
    
    def _load_phases(self) -> List[Dict]:
        """Load build phases from the master plan"""
        # Read the master plan and extract phases
        # For now, we'll define them manually - you can parse from the markdown file
        
        phases = [
            {
                "id": "1.1",
                "name": "Project Structure Setup",
                "instruction": """
Create the complete project structure for Apex Sentinel:

apex_sentinel/
├── core/
│   ├── __init__.py
│   ├── config.py          # Pydantic Settings for configuration
│   ├── orchestrator.py    # Main orchestration logic
│   └── cache.py          # Result caching
├── models/
│   ├── __init__.py
│   └── core.py           # Pydantic models: Target, ScanResult, etc.
├── tools/
│   ├── __init__.py
│   ├── base.py           # BaseTool abstract class
│   ├── registry.py       # Tool registry
│   └── network/
│       ├── __init__.py
│       ├── nmap.py       # Real nmap integration
│       └── nuclei.py     # Real nuclei integration
├── agents/
│   ├── __init__.py
│   ├── base_agent.py     # Base agent class with LLM
│   └── supervisor.py     # Supervisor agent
├── database/
│   ├── __init__.py
│   ├── models.py         # SQLAlchemy ORM models
│   └── session.py        # Database session management
├── api/
│   ├── __init__.py
│   └── server.py         # FastAPI server
├── cli/
│   ├── __init__.py
│   └── main.py           # CLI entry point
├── utils/
│   ├── __init__.py
│   └── logging.py        # Structured logging
├── tests/
│   └── __init__.py
├── requirements.txt
├── README.md
└── .env.example

Create ALL files with complete, working implementations. Use real libraries.
""",
                "max_tokens": 2000,
                "priority": "critical"
            },
            {
                "id": "1.2",
                "name": "Core Configuration & Models",
                "instruction": """
Implement complete, production-ready code for:

1. apex_sentinel/core/config.py
   - Use Pydantic Settings
   - Support multiple AI providers (OpenAI, Anthropic, Ollama, Custom)
   - Database configuration
   - Tool settings
   - Load from .env file

2. apex_sentinel/models/core.py
   - Target model (IP, domain, ports, services)
   - ScanResult model
   - Finding model (severity, CVE, description)
   - ExploitResult model
   - All with Pydantic v2 strict mode

3. apex_sentinel/utils/logging.py
   - Structured JSON logging
   - Log rotation
   - Context-aware logging (scan_id, agent_name)
   - Multiple log levels

Complete implementations only. No placeholders.
""",
                "max_tokens": 2000,
                "priority": "critical"
            },
            {
                "id": "1.3",
                "name": "Database Layer",
                "instruction": """
Implement complete database layer with SQLAlchemy:

1. apex_sentinel/database/models.py
   - Scan model (target, status, results)
   - Finding model (scan_id FK, severity, CVE)
   - Target model (IP, services, risk_score)
   - AgentMemory model (learned patterns)
   - AttackGraph model (graph data as JSON)
   - All relationships configured

2. apex_sentinel/database/session.py
   - Session factory
   - Connection pooling
   - Transaction management
   - Async support with asyncio

3. Set up Alembic migrations
   - Initial migration
   - Migration commands

Complete, working SQLAlchemy code. Must persist data.
""",
                "max_tokens": 2000,
                "priority": "critical"
            },
            {
                "id": "1.4",
                "name": "Tool Base Classes & Registry",
                "instruction": """
Implement the tool system foundation:

1. apex_sentinel/tools/base.py
   - BaseTool abstract class
   - execute() method (async)
   - validate_input() method
   - ToolResult class (success, data, error, metadata)
   - Error handling
   - Logging integration

2. apex_sentinel/tools/registry.py
   - ToolRegistry singleton
   - register_tool() method
   - get_tool() method
   - list_tools() method
   - Auto-discovery of tools
   - Tool dependency checking (verify nmap installed)

Complete implementation with real functionality.
""",
                "max_tokens": 2000,
                "priority": "critical"
            },
            {
                "id": "2.1",
                "name": "Nmap Tool Integration",
                "instruction": """
Implement real Nmap integration:

apex_sentinel/tools/network/nmap.py
- NmapTool class extending BaseTool
- Real subprocess calls to nmap
- Support scan types: syn, connect, version, quick, comprehensive
- Parse XML output using python-nmap or manual XML parsing
- Extract: open ports, services, versions, OS detection
- Handle errors (nmap not installed, permission denied)
- Timeout handling
- Return ToolResult with structured data

Must actually execute nmap and parse real results. No mocking.
""",
                "max_tokens": 1500,
                "priority": "high"
            },
            {
                "id": "2.2",
                "name": "Base Agent Framework",
                "instruction": """
Implement the foundation for AI agents:

1. apex_sentinel/agents/base_agent.py
   - BaseAgent class
   - Initialize LLM (OpenAI/Anthropic/Ollama based on config)
   - reason() method - send prompts to LLM and get responses
   - make_decision() method - AI decision making
   - AgentState Pydantic model (shared state between agents)
   - Memory integration placeholder (will implement later)
   - Structured logging

Must use real LLM APIs. Actual API calls, not simulated responses.
""",
                "max_tokens": 1500,
                "priority": "high"
            },
            {
                "id": "2.3",
                "name": "Supervisor Agent with LangGraph",
                "instruction": """
Implement the Supervisor Agent with LangGraph:

apex_sentinel/agents/supervisor.py
- SupervisorAgent class extending BaseAgent
- Build LangGraph StateGraph workflow
- Nodes: supervisor, recon_agent, exploit_agent, report_agent
- Conditional edges based on next_action
- run_assessment() method - execute full workflow
- AI decision making for which agent to call next
- Track agent history in state

Must use real LangGraph. Actual graph execution, not mocked.
For now, create simple placeholder nodes for recon/exploit/report.
""",
                "max_tokens": 2000,
                "priority": "critical"
            },
            {
                "id": "2.4",
                "name": "Reconnaissance Agent",
                "instruction": """
Implement ReconAgent with real tool execution:

apex_sentinel/agents/recon_agent.py
- ReconAgent class extending BaseAgent
- execute() method:
  1. AI plans reconnaissance strategy
  2. Execute nmap tool (real execution)
  3. Parse results
  4. Update attack_surface in state
- _plan_reconnaissance() - use LLM to create recon plan
- _execute_reconnaissance() - run tools from registry
- _analyze_attack_surface() - AI analyzes findings

Must execute real nmap scans and use real LLM reasoning.
""",
                "max_tokens": 2000,
                "priority": "high"
            },
            {
                "id": "3.1",
                "name": "FastAPI Server & Endpoints",
                "instruction": """
Implement complete FastAPI server:

apex_sentinel/api/server.py
- FastAPI app initialization
- CORS configuration
- WebSocket support for real-time updates
- Endpoints:
  * POST /scan - start new scan
  * GET /scans - list scans from database
  * GET /scans/{id} - get scan details from database
  * POST /settings - update settings (persist to file)
  * GET /settings - get current settings
  * WebSocket /ws - real-time scan updates
- Database integration (SQLAlchemy session)
- Background tasks for scans
- Error handling

Complete, working API. Must interact with database.
""",
                "max_tokens": 2000,
                "priority": "high"
            },
            {
                "id": "3.2",
                "name": "CLI Interface",
                "instruction": """
Implement complete CLI:

apex_sentinel/cli/main.py
- Click-based CLI
- Commands:
  * scan - start scan (calls API or direct execution)
  * list - list past scans
  * report - generate report for scan
  * config - view/edit configuration
- Progress bars for long operations
- Colored output (success=green, error=red)
- JSON output mode
- Error handling

Complete CLI that actually works. Must integrate with core system.
""",
                "max_tokens": 1500,
                "priority": "medium"
            },
            {
                "id": "4.1",
                "name": "Safety Manager",
                "instruction": """
Implement safety and authorization system:

apex_sentinel/core/safety.py
- SafetyManager class
- OperationMode enum (SAFE, UNRESTRICTED)
- set_mode() - with authorization token validation
- authorize_target() - verify target ownership
- can_scan_target() - check if scan allowed
- can_exploit() - check if exploitation allowed
- Blacklist ranges (gov, military, private networks)
- Audit logging for all security operations

Complete implementation with real authorization checks.
""",
                "max_tokens": 1500,
                "priority": "high"
            },
            {
                "id": "5.1",
                "name": "Testing Suite",
                "instruction": """
Implement comprehensive tests:

tests/
├── test_config.py - test configuration loading
├── test_models.py - test Pydantic models
├── test_tools.py - test tool registry and base
├── test_nmap.py - test nmap tool (mock subprocess)
├── test_agents.py - test agent base class
├── test_api.py - test FastAPI endpoints
└── test_database.py - test database models

Use pytest. Real tests that actually test functionality.
Achieve >80% code coverage.
""",
                "max_tokens": 2000,
                "priority": "medium"
            }
        ]
        
        return phases
    
    def load_state(self):
        """Load automation state from file"""
        if self.state_file.exists():
            with open(self.state_file) as f:
                state = json.load(f)
                self.current_phase = state.get('current_phase', 0)
                logger.info(f"Resumed from phase {self.current_phase}")
        else:
            self.current_phase = 0
            logger.info("Starting from phase 0")
    
    def save_state(self):
        """Save automation state to file"""
        with open(self.state_file, 'w') as f:
            json.dump({
                'current_phase': self.current_phase,
                'timestamp': datetime.now().isoformat()
            }, f, indent=2)
    
    def start_aider(self):
        """Start Aider process"""
        logger.info(f"Starting Aider with model: {self.model}")
        
        # Try to find aider command
        aider_cmd = "aider"
        
        # Check if aider is in PATH
        import subprocess
        try:
            subprocess.run(["which", "aider"], check=True, capture_output=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            # aider not in PATH, try python module
            logger.info("aider command not found, using python -m aider.main")
            aider_cmd = "python -m aider.main"
        
        # Build command with appropriate flags for version
        # Newer aider versions support more flags
        cmd_parts = [
            aider_cmd,
            f"--model {self.model}",
            "--subtree-only",
            "--no-stream"
        ]
        
        # Try to add --max-chat-history (only in newer versions)
        cmd = " ".join(cmd_parts)
        
        try:
            self.child = pexpect.spawn(
                cmd,
                cwd=str(self.working_dir),
                timeout=self.timeout,
                encoding='utf-8',
                maxread=10000
            )
            
            # Log all output
            self.child.logfile_read = open('aider_output.log', 'a')
            
            # Wait for Aider to be ready
            index = self.child.expect([self.PATTERNS['ready'], pexpect.TIMEOUT], timeout=30)
            
            if index == 0:
                logger.info("Aider started successfully")
            else:
                # Try alternative command
                logger.warning("Aider didn't start, trying alternative command...")
                self.child.close()
                
                # Try simpler command
                cmd = f"{aider_cmd} --model {self.model}"
                self.child = pexpect.spawn(
                    cmd,
                    cwd=str(self.working_dir),
                    timeout=self.timeout,
                    encoding='utf-8',
                    maxread=10000
                )
                self.child.logfile_read = open('aider_output.log', 'a')
                self.child.expect(self.PATTERNS['ready'], timeout=30)
                logger.info("Aider started with minimal flags")
            
        except Exception as e:
            logger.error(f"Failed to start Aider: {e}")
            logger.error("Make sure Aider is installed: pip install aider-chat")
            raise
    
    def send_instruction(self, instruction: str):
        """Send instruction to Aider"""
        logger.info(f"Sending instruction ({len(instruction)} chars)")
        
        # Combine instruction with the critical requirements block
        full_instruction = f"{instruction}\n\n{self.instruction_block}\n"
        
        try:
            self.child.sendline(full_instruction)
            time.sleep(1)  # Give Aider time to process
        except Exception as e:
            logger.error(f"Failed to send instruction: {e}")
            raise
    
    def wait_for_completion_or_prompt(self) -> str:
        """Wait for completion signal or prompt requiring action"""
        logger.info("Waiting for response...")
        
        patterns = [
            self.PATTERNS['completion'],      # "I HAVE FINISHED"
            self.PATTERNS['file_prompt'],     # Add files to chat?
            self.PATTERNS['yes_no_prompt'],   # (Y)es/(N)o
            self.PATTERNS['continue_prompt'], # Press ENTER
            self.PATTERNS['error'],           # Errors
            self.PATTERNS['token_limit'],     # Token limit exceeded
            self.PATTERNS['api_error'],       # API errors
            pexpect.TIMEOUT                   # Timeout
        ]
        
        try:
            index = self.child.expect(patterns, timeout=self.timeout)
            
            if index == 0:
                # Completion detected
                logger.info("✅ COMPLETION DETECTED: 'I HAVE FINISHED'")
                return "COMPLETED"
            
            elif index == 1:
                # File prompt - auto-accept
                logger.info("📁 File prompt detected - auto-accepting")
                self.child.sendline('y')
                time.sleep(0.5)
                return self.wait_for_completion_or_prompt()  # Continue waiting
            
            elif index == 2:
                # Yes/No prompt - auto-accept
                logger.info("❓ Yes/No prompt detected - auto-accepting")
                self.child.sendline('y')
                time.sleep(0.5)
                return self.wait_for_completion_or_prompt()
            
            elif index == 3:
                # Continue prompt - hit enter
                logger.info("⏭️  Continue prompt detected - hitting enter")
                self.child.sendline('')
                time.sleep(0.5)
                return self.wait_for_completion_or_prompt()
            
            elif index == 4:
                # Error detected
                logger.warning("⚠️  Error detected in output")
                error_context = self.child.before + self.child.after
                logger.warning(f"Error context: {error_context[:500]}")
                return "ERROR"
            
            elif index == 5:
                # Token limit exceeded
                logger.error("🚫 Token limit exceeded - instruction too long")
                return "TOKEN_LIMIT"
            
            elif index == 6:
                # API error
                logger.error("🚫 API error detected")
                return "API_ERROR"
            
            elif index == 7:
                # Timeout
                logger.warning("⏰ Timeout waiting for response")
                return "TIMEOUT"
        
        except Exception as e:
            logger.error(f"Exception while waiting: {e}")
            return "EXCEPTION"
    
    def handle_stuck_state(self, state: str, retry_count: int) -> bool:
        """Handle stuck states with recovery strategies"""
        logger.warning(f"Handling stuck state: {state} (retry {retry_count}/{self.max_retries})")
        
        if retry_count >= self.max_retries:
            logger.error("Max retries exceeded - moving to next phase")
            return False
        
        if state == "ERROR":
            # Try to continue past errors
            logger.info("Attempting to continue past error...")
            self.child.sendline('/exit')
            time.sleep(2)
            self.start_aider()
            return True
        
        elif state == "TIMEOUT":
            # Send interrupt and retry
            logger.info("Sending interrupt...")
            self.child.sendcontrol('c')
            time.sleep(2)
            return True
        
        elif state == "TOKEN_LIMIT":
            # Instruction was too long - skip this phase
            logger.error("Token limit - instruction too complex for model")
            return False
        
        elif state == "API_ERROR":
            # Wait and retry
            logger.info("API error - waiting 30 seconds before retry...")
            time.sleep(30)
            return True
        
        return False
    
    def run_phase(self, phase: Dict) -> bool:
        """Run a single phase"""
        logger.info(f"\n{'='*80}")
        logger.info(f"PHASE {phase['id']}: {phase['name']}")
        logger.info(f"{'='*80}\n")
        
        retry_count = 0
        
        while retry_count < self.max_retries:
            try:
                # Send instruction
                self.send_instruction(phase['instruction'])
                
                # Wait for completion or handle prompts
                result = self.wait_for_completion_or_prompt()
                
                if result == "COMPLETED":
                    logger.info(f"✅ Phase {phase['id']} completed successfully")
                    return True
                
                else:
                    # Handle stuck state
                    if not self.handle_stuck_state(result, retry_count):
                        logger.error(f"❌ Phase {phase['id']} failed after {retry_count} retries")
                        return False
                    
                    retry_count += 1
            
            except Exception as e:
                logger.error(f"Exception in phase {phase['id']}: {e}")
                retry_count += 1
                time.sleep(5)
        
        logger.error(f"❌ Phase {phase['id']} failed - max retries exceeded")
        return False
    
    def run_all_phases(self):
        """Run all phases from current position"""
        logger.info(f"\n{'='*80}")
        logger.info(f"APEX SENTINEL AUTOMATED BUILD")
        logger.info(f"Starting from phase {self.current_phase}")
        logger.info(f"Total phases: {len(self.phases)}")
        logger.info(f"{'='*80}\n")
        
        try:
            # Start Aider
            self.start_aider()
            
            # Run each phase
            for i in range(self.current_phase, len(self.phases)):
                phase = self.phases[i]
                
                success = self.run_phase(phase)
                
                if success:
                    self.current_phase = i + 1
                    self.save_state()
                else:
                    logger.error(f"Phase {phase['id']} failed - stopping automation")
                    break
                
                # Brief pause between phases
                time.sleep(3)
            
            logger.info(f"\n{'='*80}")
            logger.info(f"AUTOMATION COMPLETE")
            logger.info(f"Completed {self.current_phase}/{len(self.phases)} phases")
            logger.info(f"{'='*80}\n")
        
        except KeyboardInterrupt:
            logger.info("\n⏸️  Automation paused by user")
            self.save_state()
        
        except Exception as e:
            logger.error(f"Fatal error: {e}")
            self.save_state()
        
        finally:
            if self.child:
                self.child.close()
    
    def reset(self):
        """Reset automation state"""
        self.current_phase = 0
        self.save_state()
        logger.info("Automation state reset")


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Automate Apex Sentinel build with Aider")
    parser.add_argument('--model', default='openrouter/qwen/qwq-32b-preview', help='AI model to use')
    parser.add_argument('--working-dir', default='.', help='Working directory')
    parser.add_argument('--reset', action='store_true', help='Reset automation state')
    parser.add_argument('--start-from', type=int, help='Start from specific phase number')
    
    args = parser.parse_args()
    
    automation = AiderAutomation(
        model=args.model,
        working_dir=args.working_dir
    )
    
    if args.reset:
        automation.reset()
        logger.info("State reset. Run again without --reset to start.")
        return
    
    if args.start_from is not None:
        automation.current_phase = args.start_from
        automation.save_state()
        logger.info(f"Starting from phase {args.start_from}")
    
    automation.run_all_phases()


if __name__ == '__main__':
    main()
