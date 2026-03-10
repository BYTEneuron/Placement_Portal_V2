"""
Tests for admin routes: company/student/drive management, dashboard.
"""
import pytest
from tests.conftest import login
from models import db, CompanyProfile, StudentProfile, PlacementDrive, User


class TestAdminDashboard:
    def test_dashboard_loads(self, client, admin_user):
        login(client, 'admin', 'admin123')
        rv = client.get('/admin/dashboard')
        assert rv.status_code == 200
        assert b'Dashboard' in rv.data


class TestAdminCompanyManagement:
    def test_companies_list(self, client, admin_user, company_user):
        login(client, 'admin', 'admin123')
        rv = client.get('/admin/companies')
        assert rv.status_code == 200
        assert b'TestCorp' in rv.data

    def test_approve_company(self, client, admin_user, pending_company_user):
        login(client, 'admin', 'admin123')
        company = CompanyProfile.query.filter_by(user_id=pending_company_user.id).first()
        rv = client.post(f'/admin/company/{company.id}/approve', follow_redirects=True)
        assert rv.status_code == 200
        company = CompanyProfile.query.get(company.id)
        assert company.approval_status == 'approved'

    def test_reject_company(self, client, admin_user, pending_company_user):
        login(client, 'admin', 'admin123')
        company = CompanyProfile.query.filter_by(user_id=pending_company_user.id).first()
        rv = client.post(f'/admin/company/{company.id}/reject', follow_redirects=True)
        company = CompanyProfile.query.get(company.id)
        assert company.approval_status == 'rejected'

    def test_blacklist_company(self, client, admin_user, company_user):
        login(client, 'admin', 'admin123')
        company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
        rv = client.post(f'/admin/company/{company.id}/blacklist', follow_redirects=True)
        user = User.query.get(company.user_id)
        assert user.is_blacklisted is True
        # Toggle back
        rv = client.post(f'/admin/company/{company.id}/blacklist', follow_redirects=True)
        user = User.query.get(company.user_id)
        assert user.is_blacklisted is False

    def test_deactivate_company(self, client, admin_user, company_user):
        login(client, 'admin', 'admin123')
        company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
        rv = client.post(f'/admin/company/{company.id}/deactivate', follow_redirects=True)
        user = User.query.get(company.user_id)
        assert user.is_active_account is False

    def test_delete_company(self, client, admin_user, company_user):
        login(client, 'admin', 'admin123')
        company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
        cid = company.id
        rv = client.post(f'/admin/company/{cid}/delete', follow_redirects=True)
        assert CompanyProfile.query.get(cid) is None

    def test_edit_company(self, client, admin_user, company_user):
        login(client, 'admin', 'admin123')
        company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
        rv = client.post(f'/admin/company/{company.id}/edit', data={
            'company_name': 'UpdatedCorp', 'industry': 'Finance',
            'description': '', 'website': '', 'hr_name': '',
            'hr_email': '', 'hr_phone': '', 'address': ''
        }, follow_redirects=True)
        company = CompanyProfile.query.get(company.id)
        assert company.company_name == 'UpdatedCorp'


class TestAdminStudentManagement:
    def test_students_list(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        rv = client.get('/admin/students')
        assert rv.status_code == 200
        assert b'Test Student' in rv.data

    def test_search_by_numeric_id(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        rv = client.get(f'/admin/students?search={student.id}')
        assert b'Test Student' in rv.data

    def test_search_by_name(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        rv = client.get('/admin/students?search=Test')
        assert b'Test Student' in rv.data

    def test_blacklist_student(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        client.post(f'/admin/student/{student.id}/blacklist', follow_redirects=True)
        user = User.query.get(student.user_id)
        assert user.is_blacklisted is True

    def test_deactivate_student(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        client.post(f'/admin/student/{student.id}/deactivate', follow_redirects=True)
        user = User.query.get(student.user_id)
        assert user.is_active_account is False

    def test_delete_student(self, client, admin_user, student_user):
        login(client, 'admin', 'admin123')
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        sid = student.id
        client.post(f'/admin/student/{sid}/delete', follow_redirects=True)
        assert StudentProfile.query.get(sid) is None


class TestAdminDriveManagement:
    def test_drives_list(self, client, admin_user, approved_drive):
        login(client, 'admin', 'admin123')
        rv = client.get('/admin/drives')
        assert rv.status_code == 200
        assert b'Software Engineer' in rv.data

    def test_approve_drive(self, client, admin_user, pending_drive):
        login(client, 'admin', 'admin123')
        rv = client.post(f'/admin/drive/{pending_drive.id}/approve', follow_redirects=True)
        drive = PlacementDrive.query.get(pending_drive.id)
        assert drive.status == 'approved'

    def test_reject_drive(self, client, admin_user, pending_drive):
        login(client, 'admin', 'admin123')
        rv = client.post(f'/admin/drive/{pending_drive.id}/reject', follow_redirects=True)
        drive = PlacementDrive.query.get(pending_drive.id)
        assert drive.status == 'rejected'

    def test_filter_drives_by_status(self, client, admin_user, approved_drive, pending_drive):
        login(client, 'admin', 'admin123')
        rv = client.get('/admin/drives?status=pending')
        assert b'Intern' in rv.data
        assert b'Software Engineer' not in rv.data
