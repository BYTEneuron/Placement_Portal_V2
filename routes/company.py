from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from datetime import datetime, date
from models import db, User, CompanyProfile, PlacementDrive, Application, StudentProfile
from routes.auth import is_valid_email, is_valid_phone, is_valid_url

company_bp = Blueprint('company', __name__)


def company_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'company':
            flash('Access denied. Company account required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


@company_bp.route('/dashboard')
@login_required
@company_required
def dashboard():
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    if not company:
        flash('Company profile not found.', 'danger')
        return redirect(url_for('auth.login'))

    drives = PlacementDrive.query.filter_by(company_id=company.id).all()
    total_drives = len(drives)
    active_drives = sum(1 for d in drives if d.status == 'approved')
    pending_drives = sum(1 for d in drives if d.status == 'pending')

    total_applicants = 0
    for drive in drives:
        total_applicants += Application.query.filter_by(drive_id=drive.id).count()

    return render_template('company/dashboard.html',
                           company=company,
                           drives=drives,
                           total_drives=total_drives,
                           active_drives=active_drives,
                           pending_drives=pending_drives,
                           total_applicants=total_applicants)


@company_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@company_required
def profile():
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()

    if request.method == 'POST':
        company_name = request.form.get('company_name', '').strip()
        website = request.form.get('website', '').strip()
        hr_email = request.form.get('hr_email', '').strip()
        hr_phone = request.form.get('hr_phone', '').strip()

        if not company_name:
            flash('Company name is required.', 'danger')
            return redirect(url_for('company.profile'))
        if website and not is_valid_url(website):
            flash('Please enter a valid website URL (must start with http:// or https://).', 'danger')
            return redirect(url_for('company.profile'))
        if hr_email and not is_valid_email(hr_email):
            flash('Please enter a valid HR email address.', 'danger')
            return redirect(url_for('company.profile'))
        if hr_phone and not is_valid_phone(hr_phone):
            flash('Please enter a valid HR phone number.', 'danger')
            return redirect(url_for('company.profile'))

        company.company_name = company_name
        company.industry = request.form.get('industry', '').strip()
        company.description = request.form.get('description', '').strip()
        company.website = website
        company.hr_name = request.form.get('hr_name', '').strip()
        company.hr_email = hr_email
        company.hr_phone = hr_phone
        company.address = request.form.get('address', '').strip()

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('company.profile'))

    return render_template('company/profile.html', company=company)


@company_bp.route('/drives')
@login_required
@company_required
def drives():
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    drives_list = PlacementDrive.query.filter_by(company_id=company.id).order_by(PlacementDrive.created_at.desc()).all()

    # Count applicants per drive
    drive_applicants = {}
    for drive in drives_list:
        drive_applicants[drive.id] = Application.query.filter_by(drive_id=drive.id).count()

    return render_template('company/drives.html', drives=drives_list, drive_applicants=drive_applicants)


@company_bp.route('/drive/create', methods=['GET', 'POST'])
@login_required
@company_required
def create_drive():
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()

    if company.approval_status != 'approved':
        flash('Your company must be approved before creating drives.', 'warning')
        return redirect(url_for('company.dashboard'))

    if request.method == 'POST':
        job_title = request.form.get('job_title', '').strip()
        job_description = request.form.get('job_description', '').strip()
        job_type = request.form.get('job_type', '').strip()
        location = request.form.get('location', '').strip()
        salary_package = request.form.get('salary_package', '').strip()
        eligibility_criteria = request.form.get('eligibility_criteria', '').strip()
        min_cgpa = request.form.get('min_cgpa', 0)
        eligible_departments = request.form.get('eligible_departments', '').strip()
        deadline_str = request.form.get('application_deadline', '')
        max_positions = request.form.get('max_positions', 1)

        if not job_title or not job_description or not deadline_str:
            flash('Job title, description, and deadline are required.', 'danger')
            return redirect(url_for('company.create_drive'))

        try:
            deadline = datetime.strptime(deadline_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format.', 'danger')
            return redirect(url_for('company.create_drive'))

        if deadline < date.today():
            flash('Application deadline cannot be in the past.', 'danger')
            return redirect(url_for('company.create_drive'))

        try:
            min_cgpa = float(min_cgpa) if min_cgpa else 0.0
        except ValueError:
            min_cgpa = 0.0

        try:
            max_positions = int(max_positions) if max_positions else 1
        except ValueError:
            max_positions = 1

        drive = PlacementDrive(
            company_id=company.id,
            job_title=job_title,
            job_description=job_description,
            job_type=job_type,
            location=location,
            salary_package=salary_package,
            eligibility_criteria=eligibility_criteria,
            min_cgpa=min_cgpa,
            eligible_departments=eligible_departments,
            application_deadline=deadline,
            max_positions=max_positions,
            status='pending'
        )
        db.session.add(drive)
        db.session.commit()
        flash('Placement drive created! Waiting for admin approval.', 'success')
        return redirect(url_for('company.drives'))

    return render_template('company/create_drive.html')


@company_bp.route('/drive/<int:drive_id>/edit', methods=['GET', 'POST'])
@login_required
@company_required
def edit_drive(drive_id):
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive.query.get_or_404(drive_id)

    if drive.company_id != company.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company.drives'))

    # Only allow editing drives that are pending or rejected
    if drive.status not in ('pending', 'rejected'):
        flash('Only pending or rejected drives can be edited.', 'warning')
        return redirect(url_for('company.drives'))

    if request.method == 'POST':
        drive.job_title = request.form.get('job_title', '').strip()
        drive.job_description = request.form.get('job_description', '').strip()
        drive.job_type = request.form.get('job_type', '').strip()
        drive.location = request.form.get('location', '').strip()
        drive.salary_package = request.form.get('salary_package', '').strip()
        drive.eligibility_criteria = request.form.get('eligibility_criteria', '').strip()
        drive.eligible_departments = request.form.get('eligible_departments', '').strip()

        min_cgpa = request.form.get('min_cgpa', 0)
        try:
            drive.min_cgpa = float(min_cgpa) if min_cgpa else 0.0
        except ValueError:
            drive.min_cgpa = 0.0

        max_positions = request.form.get('max_positions', 1)
        try:
            drive.max_positions = int(max_positions) if max_positions else 1
        except ValueError:
            drive.max_positions = 1

        deadline_str = request.form.get('application_deadline', '')
        if deadline_str:
            try:
                new_deadline = datetime.strptime(deadline_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Invalid date format.', 'danger')
                return redirect(url_for('company.edit_drive', drive_id=drive.id))
            if new_deadline < date.today():
                flash('Application deadline cannot be in the past.', 'danger')
                return redirect(url_for('company.edit_drive', drive_id=drive.id))
            drive.application_deadline = new_deadline

        db.session.commit()
        flash('Drive updated successfully.', 'success')
        return redirect(url_for('company.drives'))

    return render_template('company/edit_drive.html', drive=drive)


@company_bp.route('/drive/<int:drive_id>/close', methods=['POST'])
@login_required
@company_required
def close_drive(drive_id):
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive.query.get_or_404(drive_id)

    if drive.company_id != company.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company.drives'))

    drive.status = 'closed'
    db.session.commit()
    flash('Drive has been closed.', 'info')
    return redirect(url_for('company.drives'))


@company_bp.route('/drive/<int:drive_id>/delete', methods=['POST'])
@login_required
@company_required
def delete_drive(drive_id):
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive.query.get_or_404(drive_id)

    if drive.company_id != company.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company.drives'))

    db.session.delete(drive)
    db.session.commit()
    flash('Drive has been deleted.', 'success')
    return redirect(url_for('company.drives'))


@company_bp.route('/drive/<int:drive_id>/applications')
@login_required
@company_required
def drive_applications(drive_id):
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive.query.get_or_404(drive_id)

    if drive.company_id != company.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company.drives'))

    applications = Application.query.filter_by(drive_id=drive.id).all()
    return render_template('company/applications.html', drive=drive, applications=applications)


@company_bp.route('/application/<int:app_id>/update', methods=['POST'])
@login_required
@company_required
def update_application(app_id):
    company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
    application = Application.query.get_or_404(app_id)
    drive = PlacementDrive.query.get(application.drive_id)

    if drive.company_id != company.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('company.drives'))

    new_status = request.form.get('status')
    remarks = request.form.get('remarks', '').strip()

    if new_status in ['applied', 'shortlisted', 'selected', 'rejected']:
        application.status = new_status
        application.remarks = remarks
        db.session.commit()
        flash(f'Application status updated to {new_status}.', 'success')

    return redirect(url_for('company.drive_applications', drive_id=drive.id))
