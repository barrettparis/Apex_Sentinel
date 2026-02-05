import logging
import sys
import json
from pathlib import Path
from datetime import datetime
from apex_sentinel.core.config import settings

class SecretRedactionFilter(logging.Filter):
    """Filter to redact secrets from log messages"""
    def __init__(self):
        super().__init__()
        self.secrets = []
        # Collect secrets from settings
        for field_name, field_value in settings:
            # If it's a SecretStr, get value
            if hasattr(field_value, 'get_secret_value'):
                secret = field_value.get_secret_value()
                if secret:
                    self.secrets.append(secret)
            # Heuristic for other fields
            elif isinstance(field_value, str) and "key" in field_name.lower() and field_value:
                 self.secrets.append(field_value)

    def filter(self, record):
        # Redact from msg
        if isinstance(record.msg, str):
            for secret in self.secrets:
                if secret and len(secret) > 5 and secret in record.msg: # Avoid redacting short common strings
                    record.msg = record.msg.replace(secret, "********")
        
        # Redact from args if they exist
        if record.args:
            if isinstance(record.args, (tuple, list)):
                new_args = []
                modified = False
                for arg in record.args:
                    if isinstance(arg, str):
                        new_arg = arg
                        for secret in self.secrets:
                            if secret and len(secret) > 5 and secret in new_arg:
                                new_arg = new_arg.replace(secret, "********")
                                modified = True
                        new_args.append(new_arg)
                    else:
                        new_args.append(arg)
                if modified:
                    record.args = tuple(new_args)
            elif isinstance(record.args, dict):
                new_args = {}
                modified = False
                for k, v in record.args.items():
                    if isinstance(v, str):
                        new_v = v
                        for secret in self.secrets:
                            if secret and len(secret) > 5 and secret in new_v:
                                new_v = new_v.replace(secret, "********")
                                modified = True
                        new_args[k] = new_v
                    else:
                        new_args[k] = v
                if modified:
                    record.args = new_args

        return True

class ColoredFormatter(logging.Formatter):
    """Custom formatter for colored console output"""
    grey = "\x1b[38;20m"
    green = "\x1b[32;20m"
    yellow = "\x1b[33;20m"
    red = "\x1b[31;20m"
    bold_red = "\x1b[31;1m"
    reset = "\x1b[0m"
    format_str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    FORMATS = {
        logging.DEBUG: grey + format_str + reset,
        logging.INFO: green + format_str + reset,
        logging.WARNING: yellow + format_str + reset,
        logging.ERROR: red + format_str + reset,
        logging.CRITICAL: bold_red + format_str + reset
    }

    def format(self, record):
        log_fmt = self.FORMATS.get(record.levelno)
        formatter = logging.Formatter(log_fmt, datefmt="%Y-%m-%d %H:%M:%S")
        return formatter.format(record)

class JSONFormatter(logging.Formatter):
    """JSON formatter for file output"""
    def format(self, record):
        log_record = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno
        }
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_record)

def setup_logging():
    """Initialize logging configuration"""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    # Create logs directory
    log_dir = settings.output_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "apex_sentinel.json"

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Remove existing handlers to avoid duplicates
    root_logger.handlers = []
    
    # Initialize redaction filter
    redaction_filter = SecretRedactionFilter()

    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(ColoredFormatter())
    console_handler.addFilter(redaction_filter)
    root_logger.addHandler(console_handler)

    # File Handler
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(JSONFormatter())
    file_handler.addFilter(redaction_filter)
    root_logger.addHandler(file_handler)
    
    # Suppress noisy libraries
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("docker").setLevel(logging.WARNING)
    
    logging.info(f"Logging initialized. Writing logs to {log_file}")
