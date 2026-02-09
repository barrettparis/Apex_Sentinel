import requests
import socket
import time

def run_full_diagnostics():
    checks = {
        'port_open': False,
        'api_response': False,
        'server_process': False
    }
    
    # Check port state
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.connect(('localhost', 8000))
        checks['port_open'] = True
    except ConnectionRefusedError:
        print("🛑 Port 8000 is closed")
    
    # Check API response
    try:
        r = requests.get('http://localhost:8000/test', timeout=5)
        checks['api_response'] = r.status_code == 200
    except Exception as e:
        print(f"❌ API Error: {type(e).__name__} - {str(e)}")
    
    # Check process (Unix/Linux)
    try:
        import psutil
        apex_found = any('apex-sentinel' in p.name().lower() 
                       or 'python' in p.name().lower()
                       for p in psutil.process_iter(attrs=['name']))
        checks['server_process'] = apex_found
    except ImportError:
        print("⚠️ psutil not installed - skipping process check")
    
    # Final diagnosis
    if not checks['port_open'] and checks['server_process']:
        print("\n❓ Server is running but not listening on port 8000.\nCheck network configuration.")
    
    if not checks['server_process']:
        print("\n❌ Server process not found. Did you start it?")
    
    if checks['port_open'] and checks['api_response']:
        print("\n✅ Server is OK - Check browser firewall/antivirus")
    
    print("\nDiagnostic Summary:")
    for k, v in checks.items():
        print(f"- {k.replace('_', ' ').title()}: {'✅' if v else '❌'}")

if __name__ == "__main__":
    print("🚀 Running Diagnostic Suite...")
    run_full_diagnostics()
