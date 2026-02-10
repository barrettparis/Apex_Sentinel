import asyncio
import argparse
import logging
import sys
from apex_sentinel.core.config import settings
from apex_sentinel.core.dream_engine import AdversarialDreamEngine
from apex_sentinel.sandbox.mirage_generator import MirageGenerator
from apex_sentinel.utils.telemetry import setup_telemetry

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

async def interactive_menu():
    print("\n=== Apex Sentinel CLI ===")
    print(f"Mode: {settings.sandbox_mode}")
    print("1. Start Adversarial Dream Engine")
    print("2. Generate Mirage Topology")
    print("3. Deploy Honeypot")
    print("4. Exit")
    
    loop = asyncio.get_running_loop()
    choice = await loop.run_in_executor(None, input, "\nSelect an option: ")
    return choice.strip()

async def main():
    parser = argparse.ArgumentParser(description="Apex Sentinel - Autonomous Security System")
    parser.add_argument("--mode", choices=["interactive", "daemon"], default="interactive", help="Run mode")
    args = parser.parse_args()

    setup_telemetry()
    logger.info(f"Starting Apex Sentinel in {settings.sandbox_mode} mode")

    if args.mode == "daemon":
        # Start background services
        dream_engine = AdversarialDreamEngine()
        await dream_engine.start_dreaming()
        try:
            # Keep running until interrupted
            while True:
                await asyncio.sleep(3600)
        except asyncio.CancelledError:
            await dream_engine.stop_dreaming()
    else:
        # Interactive mode
        mirage = MirageGenerator()
        dream_engine = AdversarialDreamEngine()
        
        while True:
            try:
                choice = await interactive_menu()
                
                if choice == "1":
                    print("Starting Dream Engine (Ctrl+C to stop)...")
                    await dream_engine.start_dreaming()
                    try:
                        while True:
                            await asyncio.sleep(1)
                    except KeyboardInterrupt:
                        await dream_engine.stop_dreaming()
                        print("\nDream Engine stopped.")
                
                elif choice == "2":
                    loop = asyncio.get_running_loop()
                    complexity = await loop.run_in_executor(None, input, "Enter complexity (medium/high): ")
                    complexity = complexity.strip() or "medium"
                    topo = await mirage.generate_topology(complexity)
                    print(f"Generated topology with {len(topo['nodes'])} nodes")
                
                elif choice == "3":
                    loop = asyncio.get_running_loop()
                    service = await loop.run_in_executor(None, input, "Enter service type (web/db/ssh): ")
                    service = service.strip()
                    try:
                        result = await mirage.deploy_honeypot(service)
                        print(f"Deployed: {result}")
                    except Exception as e:
                        print(f"Error: {e}")
                
                elif choice == "4":
                    print("Exiting...")
                    break
                
                else:
                    print("Invalid option")
            except KeyboardInterrupt:
                print("\nExiting...")
                break

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
