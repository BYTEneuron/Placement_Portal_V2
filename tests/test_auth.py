"""
Tests for authentication routes: login, register, logout, guards.
"""
import pytest
from tests.conftest import login, logout
from models import User, StudentProfile, CompanyProfile


class TestLogin:
    def test_login_page_loads(self, client):
        rv = client.get('/login')
        assert rv.status_code == 200
        assert b'Login' in rv.data

    def test_admin_login_success(self, client, admin_user):
        rv = login(client, 'admin', 'admin123')
        assert rv.status_code == 200
        assert b'Dashboard' in rv.data

    def test_login_wrong_password(self, client, admin_user):
        rv = login(client, 'admin', 'wrong')
        assert b'Invalid username or password' in rv.data

    def test_login_blacklisted(self, client, db, student_user):
        student_user.is_blacklisted = True
        db.session.commit()
        rv = login(client, 'teststudent', 'pass1234')
        assert b'blacklisted' in rv.data

    def test_login_deactivated(self, client, db, student_user):
        student_user.is_active_account = False
        db.session.commit()
        rv = login(client, 'teststudent', 'pass1234')
        assert b'deactivated' in rv.data

    def test_login_pending_company(self, client, pending_company_user):
        rv = login(client, 'pendingco', 'pass1234')
        assert b'pending admin approval' in rv.data

    def test_logout(self, client, admin_user):
        login(client, 'admin', 'admin123')
        rv = logout(client)
        assert b'logged out' in rv.data


class TestRegister:
    def test_register_page_loads(self, client):
        rv = client.get('/register')
        assert rv.status_code == 200
        assert b'Register' in rv.data

    def test_register_student_success(self, client, app):
        rv = client.post('/register', data={
            'role': 'student', 'username': 'newstud',
            'email': 'newstud@test.com', 'password': 'pass1234',
            'confirm_password': 'pass1234', 'full_name': 'New Student',
            'roll_number': 'NS001', 'department': 'ECE', 'phone': '+91 1234567890'
        }, follow_redirects=True)
        assert b'Registration successful' in rv.data
        assert User.query.filter_by(username='newstud').first() is not None

    def test_register_company_success(self, client, app):
        rv = client.post('/register', data={
            'role': 'company', 'username': 'newco',
            'email': 'newco@test.com', 'password': 'pass1234',
            'confirm_password': 'pass1234', 'company_name': 'NewCo',
            'industry': 'Tech', 'website': 'https://newco.com',
            'hr_name': 'HR', 'hr_email': 'hr@newco.com', 'hr_phone': '+1 555-1234'
        }, follow_redirects=True)
        assert b'Registration successful' in rv.data

    def test_register_password_mismatch(self, client, app):
        rv = client.post('/register', data={
            'role': 'student', 'username': 'x', 'email': 'x@x.com',
            'password': 'aaaa', 'confirm_password': 'bbbb',
            'full_name': 'X', 'roll_number': 'X001'
        }, follow_redirects=True)
        assert b'Passwords do not match' in rv.data

    def test_register_invalid_email(self, client, app):
        rv = client.post('/register', data={
            'role': 'student', 'username': 'x2', 'email': 'bademail',
            'password': 'aaaa', 'confirm_password': 'aaaa',
            'full_name': 'X', 'roll_number': 'X002'
        }, follow_redirects=True)
        assert b'valid email' in rv.data

    def test_register_invalid_phone(self, client, app):
        rv = client.post('/register', data={
            'role': 'student', 'username': 'x3', 'email': 'x3@test.com',
            'password': 'aaaa', 'confirm_password': 'aaaa',
            'full_name': 'X', 'roll_number': 'X003',
            'phone': 'not-a-phone!'
        }, follow_redirects=True)
        assert b'valid phone' in rv.data

    def test_register_invalid_company_url(self, client, app):
        rv = client.post('/register', data={
            'role': 'company', 'username': 'badurl',
            'email': 'badurl@test.com', 'password': 'aaaa',
            'confirm_password': 'aaaa', 'company_name': 'Bad',
            'website': 'not-a-url'
        }, follow_redirects=True)
        assert b'valid website URL' in rv.data

    def test_register_duplicate_username(self, client, student_user):
        rv = client.post('/register', data={
            'role': 'student', 'username': 'teststudent',
            'email': 'new@new.com', 'password': 'aaaa',
            'confirm_password': 'aaaa', 'full_name': 'X',
            'roll_number': 'X999'
        }, follow_redirects=True)
        assert b'Username already exists' in rv.data


class TestAccessGuards:
    def test_admin_page_requires_login(self, client):
        rv = client.get('/admin/dashboard', follow_redirects=True)
        assert b'Login' in rv.data

    def test_student_cannot_access_admin(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/admin/dashboard', follow_redirects=True)
        assert b'Access denied' in rv.data

    def test_company_cannot_access_student(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        rv = client.get('/student/dashboard', follow_redirects=True)
        assert b'Access denied' in rv.data
