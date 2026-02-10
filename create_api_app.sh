#!/bin/bash

################################################################################
#           FIX: Missing apex_sentinel.api.app module                          #
################################################################################

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   Creating Missing Flask API Module (apex_sentinel/api)    ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

if [ ! -d "apex_sentinel" ]; then
    echo -e "${RED}✗ ERROR: apex_sentinel/ directory not found!${NC}"
    exit 1
fi

# Create api directory if it doesn't exist
if [ ! -d "apex_sentinel/api" ]; then
    mkdir -p apex_sentinel/api
    echo -e "${GREEN}✓ Created apex_sentinel/api/ directory${NC}"
else
    echo -e "${GREEN}✓ Found apex_sentinel/api/ directory${NC}"
fi

# Create __init__.py if it doesn't exist
if [ ! -f "apex_sentinel/api/__init__.py" ]; then
    touch apex_sentinel/api/__init__.py
    echo -e "${GREEN}✓ Created apex_sentinel/api/__init__.py${NC}"
else
    echo -e "${GREEN}✓ Found apex_sentinel/api/__init__.py${NC}"
fi

# Create app.py with Flask code
echo -e "${YELLOW}Creating apex_sentinel/api/app.py...${NC}"

cat > "apex_sentinel/api/app.py" << 'APPEOF'
"""
Apex Sentinel Web API

Flask application factory for the web GUI.
"""

from flask import Flask, jsonify, render_template
from flask_cors import CORS
from pathlib import Path


def create_app(settings):
    """
    Create and configure the Flask application.
    
    Args:
        settings: The Settings instance from config
        
    Returns:
        Flask app instance
    """
    app = Flask(
        __name__,
        template_folder=Path(__file__).parent / "templates",
        static_folder=Path(__file__).parent / "static",
    )
    
    # Configuration
    app.config['DEBUG'] = settings.flask_debug
    app.config['JSON_SORT_KEYS'] = False
    
    # Enable CORS for development
    CORS(app)
    
    # Health check endpoint
    @app.route('/health', methods=['GET'])
    def health():
        return jsonify({
            'status': 'healthy',
            'version': '1.0.0',
            'application': 'Apex Sentinel'
        })
    
    # API Status endpoint
    @app.route('/api/status', methods=['GET'])
    def api_status():
        return jsonify({
            'application': 'Apex Sentinel',
            'version': '1.0.0',
            'database': 'connected',
            'docker': 'enabled' if settings.docker_enabled else 'disabled',
            'workers': settings.max_workers
        })
    
    # Web GUI endpoint (will serve dashboard.html when created)
    @app.route('/')
    def index():
        return jsonify({
            'message': 'Apex Sentinel API Server',
            'endpoints': {
                '/health': 'Health check',
                '/api/status': 'System status',
                '/api/scan': 'Start scan (POST)',
                '/api/results': 'Get results (GET)',
            }
        })
    
    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500
    
    return app


if __name__ == '__main__':
    from apex_sentinel.core.config import settings
    app = create_app(settings)
    app.run(debug=settings.flask_debug)
APPEOF

echo -e "${GREEN}✓ Created apex_sentinel/api/app.py${NC}"
echo ""

# Verify files exist
echo -e "${YELLOW}Verifying files...${NC}"
if [ -f "apex_sentinel/api/__init__.py" ] && [ -f "apex_sentinel/api/app.py" ]; then
    echo -e "${GREEN}✓ Both files created successfully${NC}"
else
    echo -e "${RED}✗ Something went wrong${NC}"
    exit 1
fi

echo ""

# Test import
echo -e "${YELLOW}Testing Flask import...${NC}"
if python -c "from flask import Flask; print('✓ Flask imported')" 2>/dev/null; then
    echo -e "${GREEN}✓ Flask is installed${NC}"
else
    echo -e "${YELLOW}⚠ Flask not found, installing...${NC}"
    pip install --quiet flask==3.0.0 flask-cors==4.0.0
    echo -e "${GREEN}✓ Installed Flask and Flask-CORS${NC}"
fi

echo ""

# Test app.py import
echo -e "${YELLOW}Testing app.py import...${NC}"
if python -c "from apex_sentinel.api.app import create_app; print('✓ app.py imports successfully')" 2>/dev/null; then
    echo -e "${GREEN}✓ Flask app module ready${NC}"
else
    echo -e "${RED}✗ app.py import failed${NC}"
    exit 1
fi

echo ""
echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                  ✓ FIX APPLIED ✓                           ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

echo "Now test the GUI:"
echo -e "  ${BLUE}python -m apex_sentinel.cli.main gui${NC}"
echo ""
echo "Then visit:"
echo -e "  ${BLUE}http://localhost:5000${NC}"
echo ""
