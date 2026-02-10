import logging
import random
import networkx as nx
import docker
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class MirageGenerator:
    """
    Generates deceptive network topologies and honeypots (Mirages) 
    to confuse adversaries or test scanner logic.
    """
    def __init__(self):
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            logger.warning(f"Docker not available for MirageGenerator: {e}")
            self.docker_client = None

    async def generate_topology(self, complexity: str = "medium") -> Dict[str, Any]:
        """
        Generates a random network topology graph using NetworkX.
        """
        logger.info(f"Generating mirage topology with complexity: {complexity}")
        
        # Determine node count based on complexity
        n_nodes = 5
        if complexity == "medium":
            n_nodes = 15
        elif complexity == "high":
            n_nodes = 50

        # Generate a Barabasi-Albert scale-free graph (realistic network topology)
        G = nx.barabasi_albert_graph(n=n_nodes, m=2)
        
        # Assign random attributes to nodes
        node_types = ["web_server", "database", "workstation", "router"]
        for i in G.nodes():
            G.nodes[i]["type"] = random.choice(node_types)
            G.nodes[i]["ip"] = f"192.168.1.{100+i}"

        # Convert to node-link data format
        return nx.node_link_data(G)

    async def deploy_honeypot(self, service_type: str) -> str:
        """
        Deploys a real Docker container acting as a honeypot.
        """
        if not self.docker_client:
            logger.error("Cannot deploy honeypot: Docker client not connected")
            return "0.0.0.0"

        logger.info(f"Deploying honeypot for service: {service_type}")
        
        image_map = {
            "web": "nginx:alpine",
            "db": "redis:alpine",
            "ssh": "linuxserver/openssh-server"
        }
        
        image = image_map.get(service_type, "alpine:latest")
        
        try:
            # Run container detached
            container = self.docker_client.containers.run(
                image, 
                detach=True,
                ports={'80/tcp': None, '6379/tcp': None, '2222/tcp': None}, # Publish all to random ports
                labels={"type": "mirage_honeypot"}
            )
            
            # Reload to get network settings
            container.reload()
            
            # In a real scenario, we'd return the bridge IP or the mapped port
            # For now, return the Container ID and status
            short_id = container.id[:12]
            logger.info(f"Honeypot deployed: {short_id} ({image})")
            return f"container:{short_id}"
            
        except Exception as e:
            logger.error(f"Failed to deploy honeypot: {e}")
            raise
