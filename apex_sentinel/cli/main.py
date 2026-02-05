import argparse
import sys
import logging
import json
from apex_sentinel.utils.logging import setup_logging
from apex_sentinel.core.config import settings
from apex_sentinel.models.core import Target

def handle_scan(args):
    logging.info(f"Initializing scan command")
    logging.info(f"Raw target: {args.target}")
    logging.info(f"Port range: {args.ports}")
    
    try:
        # Attempt to validate target
        # Try as IP first, then domain
        try:
            target = Target(ip=args.target, port_range=args.ports)
        except ValueError:
            target = Target(domain=args.target, port_range=args.ports)
            
        logging.info(f"Target model created successfully: {target}")
        
        if args.output:
            logging.info(f"Output file specified: {args.output}")
            
    except Exception as e:
        logging.error(f"Target validation failed: {str(e)}")
        sys.exit(1)

def handle_config(args):
    if args.show:
        logging.info("Current Configuration:")
        # Dump settings and mask secrets
        config_dict = settings.model_dump()
        for key in config_dict:
            if any(secret in key.lower() for secret in ['key', 'password', 'token', 'secret']):
                config_dict[key] = "********"
        
        print(json.dumps(config_dict, indent=2, default=str))
    else:
        logging.info("Use --show to display configuration")

def handle_version(args):
    print("Apex Sentinel v0.1.0")

def main():
    setup_logging()
    
    parser = argparse.ArgumentParser(description="Apex Sentinel - Autonomous Penetration Testing Platform")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan a target")
    scan_parser.add_argument("target", help="Target IP or domain")
    scan_parser.add_argument("--ports", default="1-1000", help="Port range (default: 1-1000)")
    scan_parser.add_argument("--output", help="Output file path")
    
    # Config command
    config_parser = subparsers.add_parser("config", help="Configuration management")
    config_parser.add_argument("--show", action="store_true", help="Show current configuration")
    
    # Version command
    subparsers.add_parser("version", help="Show version information")
    
    args = parser.parse_args()
    
    if args.command == "scan":
        handle_scan(args)
    elif args.command == "config":
        handle_config(args)
    elif args.command == "version":
        handle_version(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
