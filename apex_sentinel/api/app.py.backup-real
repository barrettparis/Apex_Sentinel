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
