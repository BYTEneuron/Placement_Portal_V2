import os
from flask import Flask
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_mail import Mail
from flask_caching import Cache
from celery import Celery
from config import Config
from models import db, User
from werkzeug.security import generate_password_hash

login_manager = LoginManager()
csrf = CSRFProtect()
mail = Mail()
cache = Cache()
celery = Celery(__name__, broker=Config.CELERY_BROKER_URL, backend=Config.CELERY_RESULT_BACKEND)


def create_app(config_class=None):
    app = Flask(__name__)
    app.config.from_object(config_class or Config)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)

    # Initialize cache (graceful fallback to simple cache if Redis unavailable)
    cache_config = {'CACHE_TYPE': 'SimpleCache', 'CACHE_DEFAULT_TIMEOUT': 300}
    cache_type = app.config.get('CACHE_TYPE', 'redis')
    if cache_type != 'SimpleCache' and not app.config.get('TESTING'):
        try:
            import redis
            redis_url = app.config.get('CACHE_REDIS_URL', '')
            if redis_url:
                r = redis.Redis.from_url(redis_url)
                r.ping()
                cache_config = {
                    'CACHE_TYPE': 'redis',
                    'CACHE_REDIS_URL': redis_url,
                    'CACHE_DEFAULT_TIMEOUT': app.config.get('CACHE_DEFAULT_TIMEOUT', 300)
                }
        except Exception:
            pass
    cache.init_app(app, config=cache_config)

    # Configure Celery
    celery.conf.update(app.config)

    class ContextTask(celery.Task):
        """Ensure Celery tasks run within Flask app context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask

    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'warning'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Register blueprints
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.company import company_bp
    from routes.student import student_bp
    from routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(company_bp, url_prefix='/company')
    app.register_blueprint(student_bp, url_prefix='/student')
    app.register_blueprint(api_bp, url_prefix='/api')

    # Exempt API blueprint from CSRF (read-only GET endpoints)
    csrf.exempt(api_bp)

    # Ensure export directory exists
    os.makedirs(app.config.get('EXPORT_FOLDER', 'static/exports'), exist_ok=True)

    # Create tables and seed admin
    with app.app_context():
        db.create_all()
        seed_admin()

    return app


def seed_admin():
    """Create admin user if not exists."""
    admin = User.query.filter_by(role='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@placement.com',
            password=generate_password_hash('admin123'),
            role='admin',
            is_active_account=True,
            is_blacklisted=False
        )
        db.session.add(admin)
        db.session.commit()


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
