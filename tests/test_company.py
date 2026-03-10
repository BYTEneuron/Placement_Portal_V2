"""
Tests for company routes: profile, drive CRUD, application management.
"""
import pytest
from tests.conftest import login
from models import db, CompanyProfile, PlacementDrive, Application, StudentProfile
from datetime import date, timedelta


class TestCompanyDashboard:
    def test_dashboard_loads(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        rv = client.get('/company/dashboard')
        assert rv.status_code == 200
        assert b'TestCorp' in rv.data


class TestCompanyProfile:
    def test_profile_page_loads(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        rv = client.get('/company/profile')
        assert rv.status_code == 200

    def test_update_profile(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        rv = client.post('/company/profile', data={
            'company_name': 'UpdatedCorp', 'industry': 'Finance',
            'description': 'Updated desc', 'website': 'https://updated.com',
            'hr_name': 'New HR', 'hr_email': 'new@hr.com',
            'hr_phone': '+1 555-9999', 'address': 'New Address'
        }, follow_redirects=True)
        assert b'Profile updated' in rv.data
        company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
        assert company.company_name == 'UpdatedCorp'

    def test_profile_invalid_url(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        rv = client.post('/company/profile', data={
            'company_name': 'TestCorp', 'industry': 'Tech',
            'description': '', 'website': 'bad-url',
            'hr_name': '', 'hr_email': '', 'hr_phone': '', 'address': ''
        }, follow_redirects=True)
        assert b'valid website URL' in rv.data

    def test_profile_invalid_hr_email(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        rv = client.post('/company/profile', data={
            'company_name': 'TestCorp', 'industry': 'Tech',
            'description': '', 'website': '',
            'hr_name': '', 'hr_email': 'bad-email', 'hr_phone': '', 'address': ''
        }, follow_redirects=True)
        assert b'valid HR email' in rv.data


class TestDriveCRUD:
    def test_create_drive(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        deadline = (date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
        rv = client.post('/company/drive/create', data={
            'job_title': 'New Role', 'job_description': 'Desc here',
            'job_type': 'Full-time', 'location': 'Remote',
            'salary_package': '12 LPA', 'eligibility_criteria': 'None',
            'min_cgpa': '6.0', 'eligible_departments': 'CS,IT',
            'application_deadline': deadline, 'max_positions': '3'
        }, follow_redirects=True)
        assert b'drive created' in rv.data.lower() or b'Placement drive created' in rv.data
        assert PlacementDrive.query.filter_by(job_title='New Role').first() is not None

    def test_create_drive_past_deadline(self, client, company_user):
        login(client, 'testcompany', 'pass1234')
        past = (date.today() - timedelta(days=1)).strftime('%Y-%m-%d')
        rv = client.post('/company/drive/create', data={
            'job_title': 'Old Role', 'job_description': 'Desc',
            'job_type': 'Full-time', 'location': 'X',
            'salary_package': '', 'eligibility_criteria': '',
            'min_cgpa': '', 'eligible_departments': '',
            'application_deadline': past, 'max_positions': '1'
        }, follow_redirects=True)
        assert b'cannot be in the past' in rv.data

    def test_edit_drive_pending(self, client, company_user, pending_drive):
        login(client, 'testcompany', 'pass1234')
        deadline = (date.today() + timedelta(days=20)).strftime('%Y-%m-%d')
        rv = client.post(f'/company/drive/{pending_drive.id}/edit', data={
            'job_title': 'Updated Intern', 'job_description': 'Updated desc',
            'job_type': 'Internship', 'location': 'Remote',
            'salary_package': '4 LPA', 'eligibility_criteria': '',
            'min_cgpa': '', 'eligible_departments': '',
            'application_deadline': deadline, 'max_positions': '5'
        }, follow_redirects=True)
        drive = PlacementDrive.query.get(pending_drive.id)
        assert drive.job_title == 'Updated Intern'

    def test_edit_drive_approved_blocked(self, client, company_user, approved_drive):
        login(client, 'testcompany', 'pass1234')
        rv = client.post(f'/company/drive/{approved_drive.id}/edit', data={
            'job_title': 'Hacked Title', 'job_description': 'X',
        }, follow_redirects=True)
        assert b'pending or rejected' in rv.data
        drive = PlacementDrive.query.get(approved_drive.id)
        assert drive.job_title == 'Software Engineer'  # unchanged

    def test_close_drive(self, client, company_user, approved_drive):
        login(client, 'testcompany', 'pass1234')
        rv = client.post(f'/company/drive/{approved_drive.id}/close', follow_redirects=True)
        drive = PlacementDrive.query.get(approved_drive.id)
        assert drive.status == 'closed'

    def test_delete_drive(self, client, company_user, pending_drive):
        login(client, 'testcompany', 'pass1234')
        did = pending_drive.id
        rv = client.post(f'/company/drive/{did}/delete', follow_redirects=True)
        assert PlacementDrive.query.get(did) is None


class TestApplicationManagement:
    def test_update_application_status(self, client, db, company_user, student_user, approved_drive):
        # Create an application first
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        app_obj = Application(student_id=student.id, drive_id=approved_drive.id, status='applied')
        db.session.add(app_obj)
        db.session.commit()

        login(client, 'testcompany', 'pass1234')
        rv = client.post(f'/company/application/{app_obj.id}/update', data={
            'status': 'shortlisted', 'remarks': 'Good candidate'
        }, follow_redirects=True)
        app_obj = Application.query.get(app_obj.id)
        assert app_obj.status == 'shortlisted'
        assert app_obj.remarks == 'Good candidate'
