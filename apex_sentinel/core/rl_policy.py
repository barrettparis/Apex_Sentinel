import logging
import random
import json
import numpy as np
from typing import Dict, List, Any
from pathlib import Path

logger = logging.getLogger(__name__)

class RLMetaPolicy:
    """
    Reinforcement Learning Meta-Policy for Agent Selection.
    Uses Q-Learning to optimize the sequence of agent execution.
    """
    
    def __init__(self, model_path: str = "rl_policy_qtable.json"):
        self.model_path = Path(model_path)
        self.actions = ["explorer", "scanner", "attacker", "stealth", "remediator", "done"]
        self.q_table = self._load_model()
        self.learning_rate = 0.1
        self.discount_factor = 0.9
        self.epsilon = 0.1  # Exploration rate
        
    def _load_model(self) -> Dict[str, List[float]]:
        if self.model_path.exists():
            try:
                with open(self.model_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load RL model: {e}")
        return {}

    def save_model(self):
        try:
            with open(self.model_path, 'w') as f:
                json.dump(self.q_table, f)
        except Exception as e:
            logger.error(f"Failed to save RL model: {e}")

    def _get_state_key(self, mission_state: Dict[str, Any]) -> str:
        """Convert mission state dict to string key for Q-table"""
        # Extract status of each phase
        e = 1 if mission_state.get("scan_results") else 0
        s = 1 if mission_state.get("vulnerabilities") else 0
        
        att_res = mission_state.get("exploit_results", {})
        a = 1 if att_res and att_res.get("success") else (-1 if att_res and att_res.get("status") == "skipped" else 0)
        
        st_res = mission_state.get("stealth_results", {})
        st = 1 if st_res and st_res.get("results") else (-1 if st_res and st_res.get("status") == "skipped" else 0)
        
        r = 1 if mission_state.get("remediation_report") else 0
        
        return f"E:{e},S:{s},A:{a},St:{st},R:{r}"

    def select_action(self, mission_state: Dict[str, Any]) -> str:
        state_key = self._get_state_key(mission_state)
        
        # Initialize state in Q-table if new
        if state_key not in self.q_table:
            self.q_table[state_key] = [0.0] * len(self.actions)
            
        # Epsilon-greedy selection
        if random.random() < self.epsilon:
            action_idx = random.randint(0, len(self.actions) - 1)
            logger.info(f"RL Policy (Exploration): Selected {self.actions[action_idx]}")
        else:
            action_idx = np.argmax(self.q_table[state_key])
            logger.info(f"RL Policy (Exploitation): Selected {self.actions[action_idx]}")
            
        return self.actions[action_idx]

    def update(self, prev_state: Dict[str, Any], action: str, reward: float, next_state: Dict[str, Any]):
        prev_key = self._get_state_key(prev_state)
        next_key = self._get_state_key(next_state)
        
        if prev_key not in self.q_table:
            self.q_table[prev_key] = [0.0] * len(self.actions)
        if next_key not in self.q_table:
            self.q_table[next_key] = [0.0] * len(self.actions)
            
        if action not in self.actions:
            return

        action_idx = self.actions.index(action)
        
        # Q-learning update rule
        old_value = self.q_table[prev_key][action_idx]
        next_max = np.max(self.q_table[next_key])
        
        new_value = (1 - self.learning_rate) * old_value + \
                    self.learning_rate * (reward + self.discount_factor * next_max)
                    
        self.q_table[prev_key][action_idx] = new_value
        self.save_model()

    def calculate_reward(self, prev_state: Dict[str, Any], next_state: Dict[str, Any], action: str) -> float:
        """Calculate reward based on state transition"""
        reward = 0.0
        
        # Reward for progress
        if not prev_state.get("scan_results") and next_state.get("scan_results"):
            reward += 1.0
        if not prev_state.get("vulnerabilities") and next_state.get("vulnerabilities"):
            reward += 2.0
        
        prev_exploit = prev_state.get("exploit_results", {})
        next_exploit = next_state.get("exploit_results", {})
        if not prev_exploit.get("success") and next_exploit.get("success"):
            reward += 10.0
            
        if not prev_state.get("remediation_report") and next_state.get("remediation_report"):
            reward += 5.0
            
        # Penalty for invalid/redundant moves (heuristic)
        # e.g. running attacker before scanner
        if action == "attacker" and not next_state.get("vulnerabilities"):
            reward -= 2.0
            
        # Penalty for repeating actions without change
        if self._get_state_key(prev_state) == self._get_state_key(next_state) and action != "done":
            reward -= 0.5
            
        return reward
