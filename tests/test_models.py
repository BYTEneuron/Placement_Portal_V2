"""
Tests for database models and constraints.
"""
import pytest
from models import db, User, StudentProfile, CompanyProfile, PlacementDrive, Application
from werkzeug.security import generate_password_hash
from datetime import date, timedelta
from sqlalchemy.exc import IntegrityError


class TestUserModel:
    def test_create_user(self, app, db):
        user = User(
            username='newuser', email='new@test.com',
            password=generate_password_hash('pass'),
            role='student'
        )
        db.session.add(user)
        db.session.commit()
        assert user.id is not None
        assert user.role == 'student'
        assert user.is_active_account is True
        assert user.is_blacklisted is False

    def test_username_unique(self, app, db):
        u1 = User(username='dup', email='a@a.com', password='x', role='student')
        db.session.add(u1)
        db.session.commit()
        u2 = User(username='dup', email='b@b.com', password='x', role='student')
        db.session.add(u2)
        with pytest.raises(IntegrityError):
            db.session.commit()

    def test_email_unique(self, app, db):
        u1 = User(username='a', email='same@e.com', password='x', role='student')
        db.session.add(u1)
        db.session.commit()
        u2 = User(username='b', email='same@e.com', password='x', role='student')
        db.session.add(u2)
        with pytest.raises(IntegrityError):
            db.session.commit()


class TestStudentProfile:
    def test_create_student_profile(self, app, student_user):
        profile = StudentProfile.query.filter_by(user_id=student_user.id).first()
        assert profile is not None
        assert profile.full_name == 'Test Student'
        assert profile.roll_number == 'CS001'

    def test_roll_number_unique(self, app, db):
        u1 = User(username='s1', email='s1@t.com', password='x', role='student')
        u2 = User(username='s2', email='s2@t.com', password='x', role='student')
        db.session.add_all([u1, u2])
        db.session.flush()
        p1 = StudentProfile(user_id=u1.id, full_name='A', roll_number='DUP001')
        p2 = StudentProfile(user_id=u2.id, full_name='B', roll_number='DUP001')
        db.session.add_all([p1, p2])
        with pytest.raises(IntegrityError):
            db.session.commit()


class TestApplicationConstraint:
    def test_duplicate_application_blocked(self, app, db, student_user, approved_drive):
        student = StudentProfile.query.filter_by(user_id=student_user.id).first()
        a1 = Application(student_id=student.id, drive_id=approved_drive.id, status='applied')
        db.session.add(a1)
        db.session.commit()

        a2 = Application(student_id=student.id, drive_id=approved_drive.id, status='applied')
        db.session.add(a2)
        with pytest.raises(IntegrityError):
            db.session.commit()

    def test_cascade_delete_user_deletes_profile(self, app, db, student_user):
        uid = student_user.id
        db.session.delete(student_user)
        db.session.commit()
        assert StudentProfile.query.filter_by(user_id=uid).first() is None

    def test_cascade_delete_company_deletes_drives(self, app, db, company_user, approved_drive):
        company = CompanyProfile.query.filter_by(user_id=company_user.id).first()
        drive_id = approved_drive.id
        db.session.delete(company_user)
        db.session.commit()
        assert PlacementDrive.query.get(drive_id) is None
