import uvicorn
import os
import sys

def main():
    """
    Entry point for Apex Sentinel.
    Launches the API server and Dashboard.
    """
    print("🚀 Starting Apex Sentinel Command Center...")
    print("👉 Access the dashboard at: http://127.0.0.1:8000")
    
    # Ensure we are running from the root directory context
    sys.path.append(os.getcwd())
    
    uvicorn.run(
        "apex_sentinel.api.server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

if __name__ == "__main__":
    main()
