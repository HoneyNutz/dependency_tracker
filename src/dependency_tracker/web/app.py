import os
from flask import Flask

from dependency_tracker.db.database import Database
from dependency_tracker.core.pypi_resolver import PyPIResolver
from dependency_tracker.core.graph_builder import DependencyGraphBuilder
from dependency_tracker.web.routes import web_bp


def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.secret_key = os.environ.get('SECRET_KEY', 'dev_secret_key')
    
    # Configure upload folder and max content length
    app.config['UPLOAD_FOLDER'] = os.path.join(app.instance_path, 'uploads')
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB
    
    # Ensure instance folder exists
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Initialize application state
    app.db = Database()
    app.resolver = PyPIResolver(app.db)
    app.graph_builder = None
    app.packages = []
    app.all_dependencies = []
    
    # Register blueprints
    app.register_blueprint(web_bp)
    
    @app.teardown_appcontext
    def teardown_db(exception):
        # Database connection closed handled internally or explicitly if db implements close
        pass
        
    return app
