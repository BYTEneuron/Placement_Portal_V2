"""
Shared fixtures for Placement Portal tests.
Uses an in-memory SQLite DB so tests are fast and isolated.
"""
import os
import pytest
from app import create_app
from models import db as _db, User, StudentProfile, CompanyProfile, PlacementDrive, Application
from werkzeug.security import generate_password_hash
from datetime import date, timedelta


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = False  # disable CSRF in tests for convenience
    UPLOAD_FOLDER = '/tmp/test_uploads'
    EXPORT_FOLDER = '/tmp/test_exports'
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
    LOGIN_DISABLED = False
    CACHE_TYPE = 'SimpleCache'
    CACHE_DEFAULT_TIMEOUT = 300
    CACHE_REDIS_URL = ''
    CELERY_BROKER_URL = 'redis://localhost:6379/1'
    CELERY_RESULT_BACKEND = 'redis://localhost:6379/2'


@pytest.fixture(scope='function')
def app():
    """Create application for testing."""
    application = create_app(TestConfig)

    with application.app_context():
        _db.drop_all()
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def db(app):
    return _db


@pytest.fixture
def client(app):
    return app.test_client()


# ========== Helper factories ==========

@pytest.fixture
def admin_user(db):
    """Return the seeded admin user (created by seed_admin in create_app)."""
    user = User.query.filter_by(role='admin').first()
    if not user:
        user = User(
            username='admin', email='admin@placement.com',
            password=generate_password_hash('admin123'),
            role='admin', is_active_account=True, is_blacklisted=False
        )
        db.session.add(user)
        db.session.commit()
    return user


@pytest.fixture
def student_user(db):
    """Create and return a student user + profile."""
    user = User(
        username='teststudent', email='student@test.com',
        password=generate_password_hash('pass1234'),
        role='student', is_active_account=True, is_blacklisted=False
    )
    db.session.add(user)
    db.session.flush()
    profile = StudentProfile(
        user_id=user.id, full_name='Test Student',
        roll_number='CS001', department='Computer Science',
        year_of_study=3, cgpa=8.5, phone='+91 9876543210'
    )
    db.session.add(profile)
    db.session.commit()
    return user


@pytest.fixture
def company_user(db):
    """Create and return an approved company user + profile."""
    user = User(
        username='testcompany', email='company@test.com',
        password=generate_password_hash('pass1234'),
        role='company', is_active_account=True, is_blacklisted=False
    )
    db.session.add(user)
    db.session.flush()
    profile = CompanyProfile(
        user_id=user.id, company_name='TestCorp',
        industry='Technology', hr_name='HR Person',
        hr_email='hr@testcorp.com', approval_status='approved'
    )
    db.session.add(profile)
    db.session.commit()
    return user


@pytest.fixture
def pending_company_user(db):
    """Create a company user whose approval is still pending."""
    user = User(
        username='pendingco', email='pending@co.com',
        password=generate_password_hash('pass1234'),
        role='company', is_active_account=True, is_blacklisted=False
    )
    db.session.add(user)
    db.session.flush()
    profile = CompanyProfile(
        user_id=user.id, company_name='PendingCorp',
        industry='Finance', approval_status='pending'
    )
    db.session.add(profile)
    db.session.commit()
    return user


@pytest.fixture
def approved_drive(db, company_user):
    """Create an approved placement drive."""
    company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
    drive = PlacementDrive(
        company_id=company.id, job_title='Software Engineer',
        job_description='Build stuff', job_type='Full-time',
        location='Remote', salary_package='10 LPA',
        min_cgpa=7.0, eligible_departments='Computer Science,IT',
        application_deadline=date.today() + timedelta(days=30),
        max_positions=5, status='approved'
    )
    db.session.add(drive)
    db.session.commit()
    return drive


@pytest.fixture
def pending_drive(db, company_user):
    """Create a pending placement drive."""
    company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
    drive = PlacementDrive(
        company_id=company.id, job_title='Intern',
        job_description='Learn stuff', job_type='Internship',
        location='Office', salary_package='3 LPA',
        min_cgpa=6.0,
        application_deadline=date.today() + timedelta(days=15),
        max_positions=2, status='pending'
    )
    db.session.add(drive)
    db.session.commit()
    return drive


# ========== Login helpers ==========

def login(client, username, password):
    return client.post('/login', data={
        'username': username, 'password': password
    }, follow_redirects=True)


def logout(client):
    return client.get('/logout', follow_redirects=True)
