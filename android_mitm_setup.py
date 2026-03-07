import subprocess
import socket
from mitmproxy import http
from mitmproxy import ctx

def get_local_ip() -> str:
    """
    Determines the local IP address of the host machine to be used for the proxy.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Connect to a public DNS server to determine the outgoing interface IP
        # This does not actually establish a connection
        s.connect(('8.8.8.8', 80))
        ip_address = s.getsockname()[0]
    except Exception:
        ip_address = '127.0.0.1'
    finally:
        s.close()
    return ip_address

def execute_adb_command(args: list) -> None:
    """
    Executes an ADB command using subprocess.
    """
    try:
        full_command = ["adb"] + args
        subprocess.run(full_command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        ctx.log.error(f"Failed to execute ADB command: {' '.join(full_command)}")
    except FileNotFoundError:
        ctx.log.error("ADB executable not found. Ensure Android SDK Platform-Tools are installed and in PATH.")

def configure_proxy(ip: str, port: int) -> None:
    """
    Sets the global HTTP proxy on the connected Android device.
    """
    ctx.log.info(f"Configuring Android device proxy to {ip}:{port}...")
    execute_adb_command(["shell", "settings", "put", "global", "http_proxy", f"{ip}:{port}"])

def reset_proxy() -> None:
    """
    Removes the global HTTP proxy from the connected Android device.
    """
    ctx.log.info("Resetting Android device proxy settings...")
    execute_adb_command(["shell", "settings", "put", "global", "http_proxy", ":0"])

def running() -> None:
    """
    Mitmproxy hook: Called when the proxy server starts.
    """
    # Retrieve the port mitmproxy is listening on
    port = ctx.master.options.listen_port
    ip = get_local_ip()
    configure_proxy(ip, port)

def done() -> None:
    """
    Mitmproxy hook: Called when the proxy server shuts down.
    """
    reset_proxy()

def request(flow: http.HTTPFlow) -> None:
    """
    Mitmproxy hook: Called when a request is received.
    Logs the endpoint URL to the console.
    """
    ctx.log.info(f"Endpoint Discovered: {flow.request.method} {flow.request.url}")
