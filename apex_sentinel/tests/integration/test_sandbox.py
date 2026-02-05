import pytest
import docker
from apex_sentinel.sandbox.docker_manager import DockerSandboxManager

@pytest.mark.asyncio
async def test_docker_network_creation():
    try:
        client = docker.from_env()
        client.ping()
    except:
        pytest.skip("Docker not available")

    manager = DockerSandboxManager()
    network = await manager.create_isolated_network()
    
    assert network is not None
    assert manager.network_name in [n.name for n in client.networks.list()]
    
    await manager.cleanup()
    assert manager.network_name not in [n.name for n in client.networks.list()]
