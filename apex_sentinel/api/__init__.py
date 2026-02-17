from flask import Flask
from apex_sentinel.api.app import create_app

def create_flask_app():
    """Create Flask app"""
    from apex_sentinel.core.config import settings
    return create_app(settings)
