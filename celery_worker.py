"""
Celery worker entry point.
Run: celery -A celery_worker.celery worker --loglevel=info
Beat: celery -A celery_worker.celery beat --loglevel=info
"""
from app import create_app, celery
from tasks import register_tasks

app = create_app()
app.app_context().push()
register_tasks(celery)
