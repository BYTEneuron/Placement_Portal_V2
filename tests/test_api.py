"""
Tests for API endpoints: role-based drive visibility, access control.
"""
import json
import pytest
from tests.conftest import login
from models import db, CompanyProfile, StudentProfile, PlacementDrive, Application


class TestAPIDrives:
    def test_admin_sees_all_drives(self, client, admin_user, approved_drive, pending_drive):
        login(client, 'admin', 'admin123')
        rv = client.get('/api/drives')
        data = json.loads(rv.data)
        titles = [d['job_title'] for d in data]
        assert 'Software Engineer' in titles
        assert 'Intern' in titles

    def test_student_sees_only_approved(self, client, student_user, approved_drive, pending_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/api/drives')
        data = json.loads(rv.data)
        titles = [d['job_title'] for d in data]
        assert 'Software Engineer' in titles
        assert 'Intern' not in titles

    def test_company_sees_only_own(self, client, db, company_user, approved_drive, pending_drive):
        # Create another company with a drive
        from models import User
        from werkzeug.security import generate_password_hash
        from datetime import date, timedelta
        u2 = User(username='otherco', email='other@co.com',
                   password=generate_password_hash('pass1234'),
                   role='company', is_active_account=True, is_blacklisted=False)
        db.session.add(u2)
        db.session.flush()
        cp2 = CompanyProfile(user_id=u2.id, company_name='OtherCorp',
                             approval_status='approved')
        db.session.add(cp2)
        db.session.flush()
        d2 = PlacementDrive(company_id=cp2.id, job_title='Other Role',
                            job_description='X', application_deadline=date.today() + timedelta(days=10),
                            status='approved')
        db.session.add(d2)
        db.session.commit()

        # Login as original company
        login(client, 'testcompany', 'pass1234')
        rv = client.get('/api/drives')
        data = json.loads(rv.data)
        titles = [d['job_title'] for d in data]
        assert 'Software Engineer' in titles
        assert 'Other Role' not in titles

    def test_student_single_drive_approved(self, client, student_user, approved_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.get(f'/api/drives/{approved_drive.id}')
        assert rv.status_code == 200
        data = json.loads(rv.data)
        assert data['job_title'] == 'Software Engineer'

    def test_student_single_drive_pending_denied(self, client, student_user, pending_drive):
        login(client, 'teststudent', 'pass1234')
        rv = client.get(f'/api/drives/{pending_drive.id}')
        assert rv.status_code == 403

    def test_company_single_drive_own(self, client, company_user, approved_drive):
        login(client, 'testcompany', 'pass1234')
        rv = client.get(f'/api/drives/{approved_drive.id}')
        assert rv.status_code == 200

    def test_company_single_drive_other_denied(self, client, db, company_user):
        from models import User
        from werkzeug.security import generate_password_hash
        from datetime import date, timedelta
        u2 = User(username='co2', email='co2@co.com',
                   password=generate_password_hash('pass1234'),
                   role='company', is_active_account=True)
        db.session.add(u2)
        db.session.flush()
        cp2 = CompanyProfile(user_id=u2.id, company_name='Corp2', approval_status='approved')
        db.session.add(cp2)
        db.session.flush()
        d2 = PlacementDrive(company_id=cp2.id, job_title='Foreign',
                            job_description='X', application_deadline=date.today() + timedelta(days=5),
                            status='approved')
        db.session.add(d2)
        db.session.commit()

        login(client, 'testcompany', 'pass1234')
        rv = client.get(f'/api/drives/{d2.id}')
        assert rv.status_code == 403


class TestAPIStudents:
    def test_admin_can_list_students(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        rv = client.get('/api/students')
        assert rv.status_code == 200
        data = json.loads(rv.data)
        assert len(data) >= 1

    def test_student_cannot_list_students(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/api/students')
        assert rv.status_code == 403


class TestAPIStats:
    def test_admin_stats(self, client, admin_user):
        login(client, 'admin', 'admin123')
        rv = client.get('/api/stats')
        assert rv.status_code == 200
        data = json.loads(rv.data)
        assert 'total_students' in data

    def test_student_stats_denied(self, client, student_user):
        login(client, 'teststudent', 'pass1234')
        rv = client.get('/api/stats')
        assert rv.status_code == 403


class TestAPIApplications:
    def test_student_sees_own_applications(self, client, db, student_user, approved_drive):
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        app_obj = Application(student_id=student.id, drive_id=approved_drive.id, status='applied')
        db.session.add(app_obj)
        db.session.commit()

        login(client, 'teststudent', 'pass1234')
        rv = client.get('/api/applications')
        data = json.loads(rv.data)
        assert len(data) == 1
        assert data[0]['drive_title'] == 'Software Engineer'
