"""
Tests for student routes: profile, drives, apply, applications, history.
"""
import pytest
from tests.conftest import login
from models import db, StudentProfile, PlacementDrive, Application
from datetime import date, timedelta


class TestStudentDashboard:
    def test_dashboard_loads(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/student/dashboard')
        assert rv.status_code == 200
        assert b'Dashboard' in rv.data


class TestStudentProfile:
    def test_profile_page_loads(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/student/profile')
        assert rv.status_code == 200

    def test_update_profile(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.post('/student/profile', data={
            'full_name': 'Updated Name', 'department': 'ECE',
            'year_of_study': '4', 'phone': '+91 1111111111',
            'address': 'New Addr', 'skills': 'Python', 'cgpa': '9.0'
        }, follow_redirects=True)
        assert b'Profile updated' in rv.data
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        assert student.full_name == 'Updated Name'
        assert student.cgpa == 9.0

    def test_profile_invalid_phone(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.post('/student/profile', data={
            'full_name': 'Test', 'department': 'CS',
            'year_of_study': '3', 'phone': 'bad!phone',
            'address': '', 'skills': '', 'cgpa': ''
        }, follow_redirects=True)
        assert b'valid phone' in rv.data

    def test_profile_cgpa_out_of_range(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.post('/student/profile', data={
            'full_name': 'Test', 'department': 'CS',
            'year_of_study': '3', 'phone': '',
            'address': '', 'skills': '', 'cgpa': '11'
        }, follow_redirects=True)
        assert b'between 0 and 10' in rv.data


class TestStudentDrives:
    def test_drives_list(self, client, student_user, approved_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/student/drives')
        assert rv.status_code == 200
        assert b'Software Engineer' in rv.data

    def test_view_drive_detail(self, client, student_user, approved_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.get(f'/student/drive/{approved_drive.id}')
        assert rv.status_code == 200
        assert b'Software Engineer' in rv.data


class TestStudentApply:
    def test_apply_success(self, client, student_user, approved_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.post(f'/student/drive/{approved_drive.id}/apply', follow_redirects=True)
        assert b'applied' in rv.data.lower() or b'Application submitted' in rv.data
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        app = Application.query.filter_by(student_id=student.id, drive_id=approved_drive.id).first()
        assert app is not None

    def test_apply_duplicate_blocked(self, client, db, student_user, approved_drive):
        login(client, 'teststudent', 'pass1234')
        # First apply
        client.post(f'/student/drive/{approved_drive.id}/apply', follow_redirects=True)
        # Second apply
        rv = client.post(f'/student/drive/{approved_drive.id}/apply', follow_redirects=True)
        assert b'already applied' in rv.data

    def test_apply_low_cgpa_blocked(self, client, db, student_user, approved_drive):
        # Set student CGPA below drive min_cgpa (7.0)
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        student.cgpa = 5.0
        db.session.commit()
        login(client, 'teststudent', 'pass1234')
        rv = client.post(f'/student/drive/{approved_drive.id}/apply', follow_redirects=True)
        assert b'CGPA' in rv.data or b'cgpa' in rv.data

    def test_apply_wrong_department_blocked(self, client, db, student_user, approved_drive):
        # Set student department to one not in drive's eligible list
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        student.department = 'Mechanical Engineering'
        db.session.commit()
        login(client, 'teststudent', 'pass1234')
        rv = client.post(f'/student/drive/{approved_drive.id}/apply', follow_redirects=True)
        assert b'department' in rv.data.lower() or b'eligible' in rv.data.lower()

    def test_apply_expired_drive_blocked(self, client, db, student_user, approved_drive):
        # Set deadline to past
        approved_drive.application_deadline = date.today() - timedelta(days=1)
        db.session.commit()
        login(client, 'teststudent', 'pass1234')
        rv = client.post(f'/student/drive/{approved_drive.id}/apply', follow_redirects=True)
        assert b'deadline' in rv.data.lower() or b'expired' in rv.data.lower() or b'closed' in rv.data.lower()

    def test_apply_pending_drive_blocked(self, client, student_user, pending_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.post(f'/student/drive/{pending_drive.id}/apply', follow_redirects=True)
        # Should be rejected — drive not approved
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        app = Application.query.filter_by(student_id=student.id, drive_id=pending_drive.id).first()
        assert app is None


class TestStudentApplications:
    def test_applications_page(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/student/applications')
        assert rv.status_code == 200

    def test_history_page(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/student/history')
        assert rv.status_code == 200
