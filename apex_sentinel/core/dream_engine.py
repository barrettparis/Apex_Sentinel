import asyncio
import logging
import random

logger = logging.getLogger(__name__)

class AdversarialDreamEngine:
    """
    Background simulation engine that runs adversarial scenarios 
    to improve strategies when the system is idle.
    """
    def __init__(self, gnn_predictor=None, policy_net=None):
        self._task = None
        self.running = False
        self.gnn_predictor = gnn_predictor
        self.policy_net = policy_net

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

    async def generate_scenario(self):
        """Generate realistic attack scenario using GNN"""
        if not self.gnn_predictor or not self.policy_net:
            return {}
            
        return await self.gnn_predictor.simulate_attack_graph(
            edge_density=random.uniform(0.3, 0.7),
            node_types=["web", "db", "internal"],
            threat_level=self.policy_net.predict_threat_level()
        )

    async def _dream_loop(self):
        """Main simulation loop"""
        logger.info("Dream loop started. Processing background scenarios...")
        try:
            while self.running:
                # Active simulation logic
                if self.gnn_predictor and self.policy_net:
                    scenario = await self.generate_scenario()
                    if scenario:
                        # Log the 'dream' - in production this would update weights
                        node_count = len(scenario.get('nodes', []))
                        logger.debug(f"Dreamt adversarial scenario with {node_count} nodes")
                
                # Sleep for a shorter interval to keep the engine active but not busy-wait
                await asyncio.sleep(10) 
                
        except asyncio.CancelledError:
            logger.info("Dream loop cancelled")
        except Exception as e:
            logger.error(f"Error in dream loop: {e}")
