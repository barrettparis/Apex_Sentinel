import logging
import asyncio
import random
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

from apex_sentinel.agents.attacker import attacker_agent
from apex_sentinel.core.config import settings

logger = logging.getLogger(__name__)

class SwarmResult(BaseModel):
    agent_id: str
    strategy: str
    success: bool
    score: float
    details: Dict[str, Any]

class AdversarialSwarm:
    """
    Manages a swarm of competing attacker agents with different strategies.
    """
    def __init__(self, target: str, vulnerabilities: List[Dict[str, Any]]):
        self.target = target
        self.vulnerabilities = vulnerabilities
        self.strategies = [
            "aggressive", "stealthy", "brute_force", "social_engineering", "exploit_focused"
        ]

    async def spawn_swarm(self, count: int = 3) -> Dict[str, Any]:
        """Spawn multiple attacker agents with different strategies"""
        logger.info(f"Spawning adversarial swarm with {count} agents...")
        
        tasks = []
        for i in range(count):
            # Assign a random strategy if we have more agents than strategies
            strategy = self.strategies[i % len(self.strategies)]
            agent_id = f"swarm_agent_{i}_{strategy}"
            tasks.append(self._run_swarm_agent(agent_id, strategy))
        
        # Run all in parallel
        results = await asyncio.gather(*tasks)
        
        # Analyze results
        successful_agents = [r for r in results if r.success]
        
        if not successful_agents:
            logger.warning("Swarm failed to compromise target.")
            return {
                "success": False,
                "best_agent": None,
                "all_results": [r.model_dump() for r in results]
            }
            
        # Select best performing strategy
        best_result = max(successful_agents, key=lambda x: x.score)
        logger.info(f"Swarm success! Best agent: {best_result.agent_id} ({best_result.strategy})")
        
        return {
            "success": True,
            "best_agent": best_result.model_dump(),
            "all_results": [r.model_dump() for r in results]
        }

    async def _run_swarm_agent(self, agent_id: str, strategy: str) -> SwarmResult:
        """Run a single agent with a specific strategy bias"""
        logger.info(f"Starting {agent_id}...")
        
        # In a full implementation, we would modify the agent's prompt/config based on strategy
        # For now, we run the standard attacker agent but simulate strategy impact
        
        try:
            # We pass the strategy as a context hint if the agent supported it
            # Here we just run the standard agent
            result = await attacker_agent(self.target, self.vulnerabilities)
            
            success = result.get("exploit_result", {}).get("job_id") is not None
            
            # Calculate score based on strategy alignment (simulated)
            score = 0.0
            if success:
                base_score = 100.0
                # Add variance based on strategy "effectiveness"
                strategy_bonus = random.uniform(0, 20)
                score = base_score + strategy_bonus
            
            return SwarmResult(
                agent_id=agent_id,
                strategy=strategy,
                success=success,
                score=score,
                details=result
            )
            
        except Exception as e:
            logger.error(f"Agent {agent_id} failed: {e}")
            return SwarmResult(
                agent_id=agent_id,
                strategy=strategy,
                success=False,
                score=0.0,
                details={"error": str(e)}
            )
