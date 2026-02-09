import logging
import json
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Optional

import aiohttp
import torch
import torch.nn as nn
import torch.optim as optim
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

from apex_sentinel.core.config import settings
from apex_sentinel.utils.http_client import HTTPClient

logger = logging.getLogger(__name__)

class AttackPolicyNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(128, 256)  # State encoding
        self.fc2 = nn.Linear(256, 128)
        self.fc3 = nn.Linear(128, 64)   # Action probabilities
    
    def forward(self, state):
        x = torch.relu(self.fc1(state))
        x = torch.relu(self.fc2(x))
        return torch.softmax(self.fc3(x), dim=-1)

class AdversarialLearningSystem:
    """
    Bidirectional learning between Apex Sentinel (attacker) and 
    defensive software (defender).
    """
    
    def __init__(self, telemetry_endpoint: str, learning_api: str, 
                 policy_net=AttackPolicyNetwork(), dream_engine=None, 
                 telemetry_enabled=False):
        self.telemetry_endpoint = telemetry_endpoint
        self.learning_api = learning_api
        self.attack_history: List[Dict[str, Any]] = []
        self.detection_history: List[Dict[str, Any]] = []
        self.technique_db: Dict[str, Any] = {}
        
        self.learning_model = policy_net
        self.optimizer = optim.Adam(self.learning_model.parameters(), lr=0.001)
        self.llm = self._get_llm()
        self.dream_engine = dream_engine
        self.telemetry_enabled = telemetry_enabled
        self.telemetry_subscribers = []
        self.training_epochs = 100

    def _get_llm(self):
        if settings.openai_api_key:
            return ChatOpenAI(api_key=settings.openai_api_key, model="gpt-4o-mini", temperature=0.7)
        elif settings.anthropic_api_key:
            return ChatAnthropic(api_key=settings.anthropic_api_key, model="claude-3-sonnet-20240229", temperature=0.7)
        return None

    async def stream_attack_telemetry(self, attack_data: dict):
        """Stream real-time attack data to defensive system"""
        if not self.telemetry_endpoint:
            return

        telemetry = {
            "timestamp": datetime.now().isoformat(),
            "attack_type": attack_data.get("type", "unknown"),
            "tool": attack_data.get("tool", "unknown"),
            "target": attack_data.get("target", "unknown"),
            "payload": attack_data.get("payload", ""),
            "network_signature": attack_data.get("signature", ""),
            "success": attack_data.get("success", False),
            "evasion_techniques": attack_data.get("evasion", []),
            "next_action": attack_data.get("next_action")
        }
        
        try:
            session = await HTTPClient.get_session()
            async with session.post(
                self.telemetry_endpoint,
                json=telemetry,
                timeout=5
            ) as response:
                await response.read()
                
            self.attack_history.append(telemetry)
            logger.info(f"Streamed telemetry for {telemetry['attack_type']}")
        except Exception as e:
            logger.error(f"Failed to stream telemetry: {e}")

    async def receive_detection_feedback(self):
        """Receive feedback from defensive system"""
        if not self.learning_api:
            return

        try:
            session = await HTTPClient.get_session()
            async with session.ws_connect(self.learning_api) as ws:
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        feedback = json.loads(msg.data)
                        self.detection_history.append(feedback)
                        await self._learn_from_feedback(feedback)
                        yield feedback
                    elif msg.type == aiohttp.WSMsgType.ERROR:
                        break
        except Exception as e:
            logger.error(f"Error in feedback loop: {e}")

    async def _train_policy_network(self):
        """Train policy network using dream engine scenarios"""
        if not self.dream_engine:
            return
            
        optimizer = torch.optim.Adam(self.learning_model.parameters(), lr=0.001)
        for epoch in range(self.training_epochs):
            simulated_data = await self.dream_engine.generate_scenario()
            loss = self.learning_model(simulated_data)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            logger.info(f"Policy network training epoch {epoch+1} completed")
            
    async def stream_attack_telemetry(self, attack_data: dict):
        """Stream telemetry to subscribers"""
        if self.telemetry_enabled:
            for subscriber in self.telemetry_subscribers:
                try:
                    await subscriber.send(attack_data)
                except Exception as e:
                    logger.error(f"Failed to stream telemetry: {e}")

    async def _learn_from_feedback(self, feedback: dict):
        """Update attack strategies based on defensive feedback"""
        if not self.attack_history:
            return

        detected = feedback.get("detected", False)
        detection_method = feedback.get("detection_method", "unknown")
        time_to_detect = feedback.get("time_to_detection", 0.0)
        
        last_attack = self.attack_history[-1]
        technique = last_attack["attack_type"]
        
        # Initialize technique in DB if new
        if technique not in self.technique_db:
            self.technique_db[technique] = {
                "success_rate": 0, 
                "detection_rate": 0, 
                "detected_by": []
            }

        # Calculate reward
        if not detected:
            reward = 1.0
            self.technique_db[technique]["success_rate"] += 1
        elif time_to_detect > 300:
            reward = 0.5
            self.technique_db[technique]["detection_rate"] += 1
        else:
            reward = -1.0
            self.technique_db[technique]["detection_rate"] += 1
            self.technique_db[technique]["detected_by"].append(detection_method)

        # RL Update
        try:
            state = self._encode_state(last_attack)
            # Dummy loss calculation for demonstration since we don't have a full environment loop here
            # In a real scenario, we'd use the saved log_probs from the action selection
            output = self.learning_model(state)
            loss = -torch.mean(output) * reward 
            
            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
        except Exception as e:
            logger.error(f"RL update failed: {e}")

        # Mutation logic
        if detected and self.llm:
            try:
                mutated = await self._mutate_technique(technique, detection_method)
                logger.info(f"Generated mutated technique: {mutated}")
            except Exception as e:
                logger.error(f"Mutation failed: {e}")

    async def _mutate_technique(self, technique: str, detected_by: str) -> str:
        """Generate mutated version of technique using LLM"""
        mutation_prompt = f"""
        The attack technique '{technique}' was detected by '{detected_by}'.
        
        Generate a mutated version that evades this detection method while
        maintaining the same objective.
        
        Original technique stats: {self.technique_db.get(technique, {})}
        
        Suggest mutations in:
        - Payload encoding
        - Network timing
        - Protocol selection
        - Behavioral patterns
        
        Return ONLY the description of the mutated technique.
        """
        
        response = await self.llm.ainvoke([HumanMessage(content=mutation_prompt)])
        return response.content

    def _encode_state(self, attack_data: dict) -> torch.Tensor:
        """Simple encoding of attack data to tensor"""
        # In a real implementation, this would be a proper feature vector
        # Here we just create a random tensor of correct shape for the demo
        return torch.randn(128)

    async def generate_training_dataset(self, save_path: str):
        """Export collected data as training dataset"""
        try:
            with open(save_path, 'w') as f:
                for attack, detection in zip(self.attack_history, self.detection_history):
                    training_sample = {
                        "attack": attack,
                        "detection": detection,
                        "label": "detected" if detection.get("detected") else "missed"
                    }
                    f.write(json.dumps(training_sample) + '\n')
            logger.info(f"Training dataset saved to {save_path}")
        except Exception as e:
            logger.error(f"Failed to save dataset: {e}")
