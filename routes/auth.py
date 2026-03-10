import re
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, StudentProfile, CompanyProfile

auth_bp = Blueprint('auth', __name__)

# ===== Validation helpers =====

_email_re = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
_phone_re = re.compile(r'^\+?[0-9\s\-]{7,20}$')
_url_re   = re.compile(r'^https?://[^\s/$.?#].[^\s]*$', re.IGNORECASE)


def is_valid_email(v):
    return bool(v and _email_re.match(v))


def is_valid_phone(v):
    return bool(v and _phone_re.match(v))


def is_valid_url(v):
    return bool(v and _url_re.match(v))


@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif current_user.role == 'company':
            return redirect(url_for('company.dashboard'))
        elif current_user.role == 'student':
            return redirect(url_for('student.dashboard'))
    return render_template('index.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(username=username).first()

        if not user or not check_password_hash(user.password, password):
            flash('Invalid username or password.', 'danger')
            return redirect(url_for('auth.login'))

        if user.is_blacklisted:
            flash('Your account has been blacklisted. Contact the admin.', 'danger')
            return redirect(url_for('auth.login'))

        if not user.is_active_account:
            flash('Your account has been deactivated. Contact the admin.', 'danger')
            return redirect(url_for('auth.login'))

        # Company must be approved
        if user.role == 'company':
            company = CompanyProfile.query.filter_by(user_id=user.id).first()
            if company and company.approval_status != 'approved':
                flash('Your company registration is pending admin approval.', 'warning')
                return redirect(url_for('auth.login'))

        login_user(user)
        flash(f'Welcome back, {user.username}!', 'success')

        next_page = request.args.get('next')
        if next_page and next_page.startswith('/'):
            return redirect(next_page)

        if user.role == 'admin':
            return redirect(url_for('admin.dashboard'))
        elif user.role == 'company':
            return redirect(url_for('company.dashboard'))
        elif user.role == 'student':
            return redirect(url_for('student.dashboard'))

    return render_template('login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('auth.index'))

    if request.method == 'POST':
        role = request.form.get('role')
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # Validation
        errors = []
        if not username or not email or not password:
            errors.append('All fields are required.')
        if email and not is_valid_email(email):
            errors.append('Please enter a valid email address.')
        if password != confirm_password:
            errors.append('Passwords do not match.')
        if len(password) < 4:
            errors.append('Password must be at least 4 characters.')
        if role not in ['student', 'company']:
            errors.append('Invalid role selected.')
        if User.query.filter_by(username=username).first():
            errors.append('Username already exists.')
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return redirect(url_for('auth.register'))

        user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
            role=role
        )
        db.session.add(user)
        db.session.flush()

        if role == 'student':
            full_name = request.form.get('full_name', '').strip()
            roll_number = request.form.get('roll_number', '').strip()
            department = request.form.get('department', '').strip()
            phone = request.form.get('phone', '').strip()

            if not full_name or not roll_number:
                flash('Full name and roll number are required for students.', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            if phone and not is_valid_phone(phone):
                flash('Please enter a valid phone number.', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            if StudentProfile.query.filter_by(roll_number=roll_number).first():
                flash('Roll number already registered.', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            profile = StudentProfile(
                user_id=user.id,
                full_name=full_name,
                roll_number=roll_number,
                department=department,
                phone=phone
            )
            db.session.add(profile)

        elif role == 'company':
            company_name = request.form.get('company_name', '').strip()
            industry = request.form.get('industry', '').strip()
            website = request.form.get('website', '').strip()
            hr_name = request.form.get('hr_name', '').strip()
            hr_email = request.form.get('hr_email', '').strip()
            hr_phone = request.form.get('hr_phone', '').strip()

            if not company_name:
                flash('Company name is required.', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            if website and not is_valid_url(website):
                flash('Please enter a valid website URL (must start with http:// or https://).', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            if hr_email and not is_valid_email(hr_email):
                flash('Please enter a valid HR email address.', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            if hr_phone and not is_valid_phone(hr_phone):
                flash('Please enter a valid HR phone number.', 'danger')
                db.session.rollback()
                return redirect(url_for('auth.register'))

            profile = CompanyProfile(
                user_id=user.id,
                company_name=company_name,
                industry=industry,
                website=website,
                hr_name=hr_name,
                hr_email=hr_email,
                hr_phone=hr_phone,
                approval_status='pending'
            )
            db.session.add(profile)

        db.session.commit()

        if role == 'company':
            flash('Registration successful! Please wait for admin approval before logging in.', 'info')
        else:
            flash('Registration successful! You can now log in.', 'success')

        return redirect(url_for('auth.login'))

    return render_template('register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))
