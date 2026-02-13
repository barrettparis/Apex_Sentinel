import uvicorn
import os
import sys
import logging

# Ensure the current directory is in the python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%H:%M:%S"
    )
    logger = logging.getLogger("main")

    print("\n" + "="*60)
    print("   🚀 APEX SENTINEL - AUTONOMOUS SECURITY SYSTEM")
    print("   📂 Dashboard: http://127.0.0.1:8000")
    print("   📄 Docs:      http://127.0.0.1:8000/docs")
    print("="*60 + "\n")
    
    try:
        # Run the FastAPI server
        uvicorn.run(
            "apex_sentinel.api.server:app",
            host="127.0.0.1",
            port=8000,
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
