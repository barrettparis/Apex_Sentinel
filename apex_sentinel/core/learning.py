import logging
import json
import torch
import torch.nn as nn
import torch.optim as optim
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class FederatedModel(nn.Module):
    """Simple neural network for attack success prediction"""
    def __init__(self, input_size=10, hidden_size=20):
        super().__init__()
        self.fc1 = nn.Linear(input_size, hidden_size)
        self.relu = nn.ReLU()
        self.fc2 = nn.Linear(hidden_size, 1)
        self.sigmoid = nn.Sigmoid()

    def forward(self, x):
        out = self.fc1(x)
        out = self.relu(out)
        out = self.fc2(out)
        out = self.sigmoid(out)
        return out

class ContinuousLearningSystem:
    """
    Manages local model training and federated updates.
    Ensures privacy by only sharing model weights, not data.
    """
    def __init__(self, model_dir: str = "models/federated"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(parents=True, exist_ok=True)
        self.local_model_path = self.model_dir / "local_model.pth"
        self.global_model_path = self.model_dir / "global_model.pth"
        
        self.model = FederatedModel()
        self.optimizer = optim.SGD(self.model.parameters(), lr=0.01)
        self.criterion = nn.BCELoss()
        self.dp_sigma = 0.5  # Noise scale for differential privacy
        self.clients = []
        
        self._load_local_model()

    def _load_local_model(self):
        if self.local_model_path.exists():
            try:
                self.model.load_state_dict(torch.load(self.local_model_path))
                logger.info("Loaded local learning model")
            except Exception as e:
                logger.error(f"Failed to load local model: {e}")

    def save_local_model(self):
        try:
            torch.save(self.model.state_dict(), self.local_model_path)
            logger.info("Saved local learning model")
        except Exception as e:
            logger.error(f"Failed to save local model: {e}")

    def train_on_mission(self, mission_data: Dict[str, Any]):
        """
        Train local model on results from a single mission.
        Extracts features from mission report and trains on success/failure.
        """
        logger.info("Training on mission data...")
        
        # Feature extraction (simplified for demo)
        # 1. Num open ports
        # 2. Num vulns
        # 3. Num critical vulns
        # 4. Sandbox mode (encoded)
        # ...
        
        try:
            features = self._extract_features(mission_data)
            label = self._extract_label(mission_data)
            
            # Convert to tensor
            inputs = torch.tensor([features], dtype=torch.float32)
            target = torch.tensor([[label]], dtype=torch.float32)
            
            # Training step
            self.model.train()
            self.optimizer.zero_grad()
            output = self.model(inputs)
            loss = self.criterion(output, target)
            loss.backward()
            self.optimizer.step()
            
            logger.info(f"Training complete. Loss: {loss.item():.4f}")
            self.save_local_model()
            
        except Exception as e:
            logger.error(f"Training failed: {e}")

    def _extract_features(self, data: Dict[str, Any]) -> List[float]:
        """Extract numerical features from mission report"""
        # Placeholder feature extraction
        # In real implementation, this would be robust
        
        explorer = data.get("explorer", {})
        scanner = data.get("scanner", {})
        
        num_ports = len(explorer.get("scan_results", {}).get("ports", []))
        num_vulns = len(scanner.get("vulnerabilities", []))
        
        # Dummy encoding for sandbox mode
        mode = data.get("mode", "docker")
        mode_val = 1.0 if mode == "live" else 0.5
        
        # Pad to input_size=10
        features = [float(num_ports), float(num_vulns), mode_val] + [0.0] * 7
        return features

    def _extract_label(self, data: Dict[str, Any]) -> float:
        """Determine success (1.0) or failure (0.0)"""
        attacker = data.get("attacker", {})
        if attacker.get("success"):
            return 1.0
        return 0.0

    def _apply_dp(self, tensor):
        """Add noise for differential privacy"""
        noise = torch.normal(0, self.dp_sigma, tensor.shape)
        return tensor + noise

    async def federated_update(self):
        """Secure federated aggregation with differential privacy"""
        global_model = self.model.state_dict()
        weighted_updates = []
        
        for client in self.clients:
            client_update = await self._get_secure_update(client)
            weighted_updates.append(client_update * client.weight)
        
        # Apply differential privacy
        aggregate = self._apply_dp(torch.stack(weighted_updates).mean(0))
        global_model += aggregate
        self.model.load_state_dict(global_model)

    async def _get_secure_update(self, client):
        """Placeholder for secure aggregation protocol"""
        return torch.zeros_like(next(self.model.parameters()).data)

    def get_model_update(self) -> Dict[str, Any]:
        """
        Get model weights for federated aggregation.
        This is what would be sent to the central server.
        """
        return {
            "weights": self.model.state_dict(),
            "timestamp": datetime.now().isoformat(),
            "version": "1.0"
        }

    def apply_global_update(self, global_weights: Dict[str, Any]):
        """
        Update local model with aggregated global weights.
        """
        try:
            self.model.load_state_dict(global_weights)
            self.save_local_model()
            logger.info("Applied global model update")
        except Exception as e:
            logger.error(f"Failed to apply global update: {e}")
