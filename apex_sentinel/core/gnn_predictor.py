import logging
import torch
import torch.nn as nn
import torch.nn.functional as F
import networkx as nx
from typing import List, Dict, Any, Tuple

logger = logging.getLogger(__name__)

# Try importing DGL, handle if missing
try:
    import dgl
    from dgl.nn import SAGEConv
    DGL_AVAILABLE = True
except ImportError:
    DGL_AVAILABLE = False
    logger.warning("DGL not installed. GNN features will be disabled.")

class GraphSAGE(nn.Module):
    def __init__(self, in_feats, h_feats, num_classes):
        super(GraphSAGE, self).__init__()
        if DGL_AVAILABLE:
            self.conv1 = SAGEConv(in_feats, h_feats, 'mean')
            self.conv2 = SAGEConv(h_feats, num_classes, 'mean')

    def forward(self, g, in_feat):
        if not DGL_AVAILABLE:
            return torch.zeros(in_feat.shape[0], 2)
        h = self.conv1(g, in_feat)
        h = F.relu(h)
        h = self.conv2(g, h)
        return h

class AttackPathPredictor:
    def __init__(self, in_feats=10, hidden_feats=16):
        self.in_feats = in_feats
        if DGL_AVAILABLE:
            self.model = GraphSAGE(in_feats, hidden_feats, 2)
            self.optimizer = torch.optim.Adam(self.model.parameters(), lr=0.01)
        else:
            self.model = None

    def _graph_to_dgl(self, nx_graph: nx.DiGraph):
        """Convert NetworkX attack graph to DGL graph"""
        if not DGL_AVAILABLE:
            return None
        # DGL requires integer node IDs, from_networkx handles relabeling internally
        # but we need to map back later.
        g = dgl.from_networkx(nx_graph)
        g = dgl.add_self_loop(g)
        return g

    def _extract_features(self, nx_graph: nx.DiGraph) -> torch.Tensor:
        """Extract node features from graph"""
        # Feature engineering:
        # 1. Node Type (Target, Service, Vuln) - One Hot
        # 2. Degree centrality
        # 3. Severity (if vuln)
        
        num_nodes = nx_graph.number_of_nodes()
        features = torch.zeros(num_nodes, self.in_feats)
        
        if not DGL_AVAILABLE:
            return features

        for i, (node, data) in enumerate(nx_graph.nodes(data=True)):
            # Simple dummy features for prototype
            # In real impl, map node attributes to vector
            node_type = data.get("type", "unknown")
            if node_type == "target":
                features[i][0] = 1
            elif node_type == "service":
                features[i][1] = 1
            elif node_type == "vulnerability":
                features[i][2] = 1
                severity = data.get("severity", "").lower()
                if severity == "critical": features[i][3] = 1
                elif severity == "high": features[i][4] = 1
            
        return features

    def train(self, historical_graphs: List[nx.DiGraph], labels: List[Dict[str, int]]):
        """
        Train GNN on historical attack graphs
        """
        if not DGL_AVAILABLE:
            return

        self.model.train()
        # Placeholder training loop
        logger.info("Training GNN on historical data...")

    def predict_likely_paths(self, attack_graph: nx.DiGraph) -> List[Tuple[str, float]]:
        """
        Predict most likely attack nodes/paths on the current graph
        Returns list of (node_id, probability)
        """
        if not DGL_AVAILABLE or attack_graph.number_of_nodes() == 0:
            return []

        self.model.eval()
        g = self._graph_to_dgl(attack_graph)
        features = self._extract_features(attack_graph)
        
        with torch.no_grad():
            logits = self.model(g, features)
            probs = F.softmax(logits, dim=1)
            
            # Class 1 = Likely part of attack path
            scores = probs[:, 1]
            
            # Map back to NetworkX nodes
            # dgl.from_networkx uses the order of nx_graph.nodes()
            nodes = list(attack_graph.nodes())
            results = []
            
            for i, score in enumerate(scores):
                results.append((nodes[i], score.item()))
            
            # Sort by probability
            results.sort(key=lambda x: x[1], reverse=True)
            return results
