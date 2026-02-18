import asyncio
import logging
import random
import json
from typing import Dict, Any, List
from pathlib import Path
from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class AdversarialDreamEngine:
    """
    Advanced background simulation engine that runs adversarial scenarios
    to improve strategies when the system is idle.
    """
    def __init__(self, gnn_predictor=None, policy_net=None):
        self._task = None
        self.running = False
        self.gnn_predictor = gnn_predictor
        self.policy_net = policy_net
        self.scenario_history = []
        self.learned_strategies = []
        self._load_strategies()

    def _load_strategies(self):
        """Load learned strategies from file"""
        strategies_file = Path(settings.data_dir) / "learned_strategies.json"
        if strategies_file.exists():
            try:
                with open(strategategies_file, "r") as f:
                    self.learned_strategies = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load strategies: {e}")

    def _save_strategies(self):
        """Save learned strategies to file"""
        strategies_file = Path(settings.data_dir) / "learned_strategies.json"
        try:
            with open(strategies_file, "w") as f:
                json.dump(self.learned_strategies, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save strategies: {e}")

    async def start_dreaming(self):
        """Start the background simulation loop."""
        self.running = True
        logger.info("Adversarial Dream Engine initialized")
        # Start the background loop
        self._task = asyncio.create_task(self._dream_loop())

    async def stop_dreaming(self):
        """Stop the background simulation."""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Adversarial Dream Engine stopped")
        self._save_strategies()

    async def generate_scenario(self) -> Dict[str, Any]:
        """Generate realistic attack scenario using GNN"""
        if not self.gnn_predictor or not self.policy_net:
            return self._generate_basic_scenario()

        # Advanced scenario generation with GNN
        try:
            scenario = await self.gnn_predictor.simulate_attack_graph(
                edge_density=random.uniform(0.3, 0.7),
                node_types=["web", "db", "internal", "iot", "mobile"],
                threat_level=self.policy_net.predict_threat_level(),
                complexity=random.choice(["low", "medium", "high"])
            )

            # Add learned strategies to scenario
            if self.learned_strategies:
                scenario["learned_strategies"] = random.sample(
                    self.learned_strategies,
                    k=min(3, len(self.learned_strategies))
                )

            return scenario
        except Exception as e:
            logger.error(f"GNN scenario generation failed: {e}")
            return self._generate_basic_scenario()

    def _generate_basic_scenario(self) -> Dict[str, Any]:
        """Generate basic scenario when GNN is unavailable"""
        return {
            "id": random.randint(1000, 9999),
            "timestamp": asyncio.get_running_loop().time(),
            "target": f"192.168.{random.randint(1, 254)}.{random.randint(1, 254)}",
            "attack_vector": random.choice([
                "SQL Injection", "RCE", "XSS", "CSRF", "LFI", "Directory Traversal"
            ]),
            "initial_access": random.choice([
                "Phishing", "Brute Force", "Zero-Day", "Misconfiguration"
            ]),
            "persistence": random.choice([
                "Registry Run Key", "Scheduled Task", "Service", "Startup Script"
            ]),
            "privilege_escalation": random.choice([
                "Kernel Exploit", "SUID Binary", "Misconfigured Sudo", "Docker Escape"
            ]),
            "defense_evasion": random.choice([
                "Process Injection", "Timestomp", "Fileless Malware", "Rootkit"
            ]),
            "lateral_movement": random.choice([
                "Pass-the-Hash", "WMI", "PsExec", "SMB Relay"
            ]),
            "impact": random.choice([
                "Data Exfiltration", "Ransomware", "Backdoor Installation", "Service Disruption"
            ]),
            "mitigation": random.choice([
                "Patch Management", "Network Segmentation", "MFA", "Security Monitoring"
            ])
        }

    async def _dream_loop(self):
        """Main simulation loop"""
        logger.info("Dream loop started. Processing background scenarios...")
        try:
            while self.running:
                # Generate and process scenario
                scenario = await self.generate_scenario()
                self.scenario_history.append(scenario)

                # Analyze scenario for learning
                await self._analyze_scenario(scenario)

                # Log the 'dream'
                node_count = len(scenario.get('nodes', []))
                logger.debug(f"Dreamt adversarial scenario with {node_count} nodes")

                # Sleep for a shorter interval to keep the engine active but not busy-wait
                await asyncio.sleep(10)

        except asyncio.CancelledError:
            logger.info("Dream loop cancelled")
        except Exception as e:
            logger.error(f"Error in dream loop: {e}")

    async def _analyze_scenario(self, scenario: Dict[str, Any]):
        """Analyze scenario to extract learning points"""
        try:
            # Extract attack patterns
            attack_patterns = {
                "initial_access": scenario.get("initial_access"),
                "persistence": scenario.get("persistence"),
                "privilege_escalation": scenario.get("privilege_escalation"),
                "defense_evasion": scenario.get("defense_evasion"),
                "lateral_movement": scenario.get("lateral_movement")
            }

            # Generate strategy insights
            strategy = {
                "pattern": attack_patterns,
                "effectiveness": random.uniform(0.1, 1.0),
                "timestamp": asyncio.get_running_loop().time()
            }

            # Add to learned strategies
            self.learned_strategies.append(strategy)
            if len(self.learned_strategies) > 100:
                self.learned_strategies = self.learned_strategies[-100:]

        except Exception as e:
            logger.error(f"Failed to analyze scenario: {e}")

    def get_recent_scenarios(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent scenarios for analysis"""
        return self.scenario_history[-limit:]

    def get_strategies(self) -> List[Dict[str, Any]]:
        """Get learned strategies"""
        return self.learned_strategies
