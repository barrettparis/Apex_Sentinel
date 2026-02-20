import logging
import docker
import asyncio
import functools
import tarfile
import io
import os
from docker.errors import DockerException, APIError
from docker.types import IPAMConfig, IPAMPool
from typing import Any, List, Tuple

logger = logging.getLogger(__name__)

class DockerSandboxManager:
    def __init__(self):
        try:
            self.client = docker.from_env()
            self.client.ping()
            logger.info("Connected to Docker daemon")
            
            # Log Docker connection details
            logger.info(f"🐳 Docker Connection Test:")
            logger.info(f" - Version: {self.client.version()}")
            logger.info(f" - Endpoint: {self.client.api.base_url}")
            logger.info(f" - Networks: {[n.name for n in self.client.networks.list()]}")
        except DockerException as e:
            logger.error(f"Failed to connect to Docker daemon: {e}")
            raise RuntimeError("Docker is not running or not accessible") from e
            
        self.network_name = "apex_sentinel_isolated"
        self.containers: List[Any] = []

    async def _run_blocking(self, func, *args, **kwargs):
        """Run blocking Docker calls in a separate thread"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, functools.partial(func, *args, **kwargs))

    async def create_isolated_network(self) -> Any:
        """Create isolated Docker network with custom subnet"""
        try:
            # Check if network exists
            networks = await self._run_blocking(self.client.networks.list, names=[self.network_name])
            if networks:
                logger.info(f"Network {self.network_name} already exists")
                return networks[0]

            logger.info(f"Creating isolated network: {self.network_name}")
            ipam_pool = IPAMPool(subnet='172.28.0.0/16')
            ipam_config = IPAMConfig(pool_configs=[ipam_pool])
            
            network = await self._run_blocking(
                self.client.networks.create,
                self.network_name,
                driver="bridge",
                ipam=ipam_config,
                internal=True,  # No internet access
                check_duplicate=True
            )
            return network
        except APIError as e:
            logger.error(f"Failed to create network: {e}")
            raise

    async def _ensure_image(self, image: str):
        """Ensure Docker image exists locally"""
        try:
            await self._run_blocking(self.client.images.get, image)
        except docker.errors.ImageNotFound:
            logger.info(f"Pulling image {image}...")
            await self._run_blocking(self.client.images.pull, image)

    async def spawn_vulnerable_target(self, vuln_type: str = "web") -> Any:
        """
        Spawn a vulnerable container for testing
        Options: web (DVWA)
        """
        image_map = {
            "web": "vulnerables/web-dvwa",
        }
        
        image = image_map.get(vuln_type, "vulnerables/web-dvwa")
        name = f"target_{vuln_type}"
        
        try:
            logger.info(f"Spawning vulnerable target: {name} ({image})")
            
            # Check if image exists locally, pull if not
            await self._ensure_image(image)

            # Remove existing container if present
            try:
                old = await self._run_blocking(self.client.containers.get, name)
                logger.info(f"Removing existing container {name}")
                await self._run_blocking(old.remove, force=True)
            except docker.errors.NotFound:
                pass

            container = await self._run_blocking(
                self.client.containers.run,
                image,
                detach=True,
                network=self.network_name,
                name=name,
                ports={'8000/tcp': 8000},  # Critical addition for web vulnerability testing
                restart_policy={"Name": "on-failure"}
            )
            self.containers.append(container)
            
            # Reload to get IP address
            await self._run_blocking(container.reload)
            ip = container.attrs['NetworkSettings']['Networks'][self.network_name]['IPAddress']
            logger.info(f"Target spawned at {ip}")
            
            return container
        except APIError as e:
            logger.error(f"Failed to spawn target: {e}")
            raise

    async def spawn_attacker_container(self) -> Any:
        """Spawn container with security tools"""
        image = "kalilinux/kali-rolling"
        name = "attacker"
        
        try:
            logger.info(f"Spawning attacker container: {name}")
            
            await self._ensure_image(image)

            try:
                old = await self._run_blocking(self.client.containers.get, name)
                await self._run_blocking(old.remove, force=True)
            except docker.errors.NotFound:
                pass

            container = await self._run_blocking(
                self.client.containers.run,
                image,
                detach=True,
                network=self.network_name,
                name=name,
                tty=True, # Keep running
                command="/bin/bash"
            )
            self.containers.append(container)
            return container
        except APIError as e:
            logger.error(f"Failed to spawn attacker: {e}")
            raise

    async def copy_to_container(self, container_name: str, src_content: bytes, dest_path: str):
        """Copy bytes content to a file inside the container"""
        try:
            container = await self._run_blocking(self.client.containers.get, container_name)
            
            # Create tar archive in memory
            tar_stream = io.BytesIO()
            with tarfile.open(fileobj=tar_stream, mode='w') as tar:
                tar_info = tarfile.TarInfo(name=os.path.basename(dest_path))
                tar_info.size = len(src_content)
                tar.addfile(tar_info, io.BytesIO(src_content))
            
            tar_stream.seek(0)
            
            # Docker API expects a tar archive
            dir_path = os.path.dirname(dest_path)
            await self._run_blocking(container.put_archive, dir_path, tar_stream)
            logger.info(f"Copied file to {container_name}:{dest_path}")
        except Exception as e:
            logger.error(f"Failed to copy file to container: {e}")
            raise

    async def execute_command(self, container_name: str, command: str) -> Tuple[int, str]:
        """Execute command in a container and return (exit_code, output)"""
        try:
            container = await self._run_blocking(self.client.containers.get, container_name)
            logger.info(f"Executing in {container_name}: {command}")
            
            exec_result = await self._run_blocking(container.exec_run, command)
            output = exec_result.output.decode('utf-8') if exec_result.output else ""
            return exec_result.exit_code, output
        except Exception as e:
            logger.error(f"Command execution failed: {e}")
            raise

    async def cleanup(self):
        """Remove all containers and network"""
        logger.info("Cleaning up sandbox environment...")
        
        for container in self.containers:
            try:
                logger.info(f"Removing container {container.name}")
                # Check if container exists/is running before stopping
                try:
                    await self._run_blocking(container.reload)
                    if container.status == 'running':
                        await self._run_blocking(container.stop, timeout=5)
                except docker.errors.NotFound:
                    pass # Already gone
                
                await self._run_blocking(container.remove, force=True)
            except Exception as e:
                logger.warning(f"Error removing container {container.name}: {e}")
        
        self.containers = []
        
        try:
            # Prune networks
            networks = await self._run_blocking(self.client.networks.list, names=[self.network_name])
            if networks:
                logger.info(f"Removing network {self.network_name}")
                await self._run_blocking(networks[0].remove)
        except Exception as e:
            logger.warning(f"Error removing network: {e}")
