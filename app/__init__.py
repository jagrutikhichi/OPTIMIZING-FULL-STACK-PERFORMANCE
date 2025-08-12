import os
from flask import Flask
from flask_mysqldb import MySQL
from flask_caching import Cache
from datetime import datetime
from config import Config
import flask_profiler

mysql = MySQL()
cache = Cache(config={
    'CACHE_TYPE': 'simple',
    'CACHE_DEFAULT_TIMEOUT': 300
})

def todate(value, fmt="%Y-%m-%d"):
    try:
        return datetime.strptime(value, fmt).date()
    except Exception:
        return value

def create_app():
    # Set up proper paths
    template_dir = os.path.abspath('templates')
    static_dir = os.path.abspath('static')
    
    app = Flask(__name__, 
                template_folder=template_dir,
                static_folder=static_dir)
    app.config.from_object(Config)
    
    # Ensure upload folder exists
    upload_folder = os.path.join(app.static_folder, 'uploads')
    os.makedirs(upload_folder, exist_ok=True)
    
    mysql.init_app(app)
    cache.init_app(app)
    app.jinja_env.filters['todate'] = todate

   
    from app.routes.admin_routes import admin_bp
    from app.routes.customer_routes import customer_bp
    from app.routes.main import main_bp 

    app.register_blueprint(admin_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(main_bp) 

 
    @app.errorhandler(404)
    def page_not_found(e):
        return "Page not found. Please check the URL.", 404

    # Flask-Profiler setup
    app.config["flask_profiler"] = {
        "enabled": True,
        "storage": {"engine": "sqlite"},
        "basicAuth": {"enabled": False},
        "ignore": ["^/static/.*", "^/favicon.ico"]
    }
    flask_profiler.init_app(app)

    return app
