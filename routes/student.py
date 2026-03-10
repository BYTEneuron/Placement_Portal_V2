import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, jsonify
from flask_login import login_required, current_user
from functools import wraps
from datetime import date
from werkzeug.utils import secure_filename
from models import db, StudentProfile, PlacementDrive, Application
from routes.auth import is_valid_phone

student_bp = Blueprint('student', __name__)


def student_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'student':
            flash('Access denied. Student account required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in current_app.config.get('ALLOWED_EXTENSIONS', {'pdf', 'doc', 'docx'})


@student_bp.route('/dashboard')
@login_required
@student_required
def dashboard():
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash('Student profile not found.', 'danger')
        return redirect(url_for('auth.login'))

    # Approved drives (only future/current deadlines)
    approved_drives = PlacementDrive.query.filter(
        PlacementDrive.status == 'approved',
        PlacementDrive.application_deadline >= date.today()
    ).order_by(PlacementDrive.application_deadline.asc()).all()

    # My applications
    my_applications = Application.query.filter_by(student_id=student.id).order_by(Application.application_date.desc()).all()

    # IDs of drives already applied to
    applied_drive_ids = [app.drive_id for app in my_applications]

    return render_template('student/dashboard.html',
                           student=student,
                           approved_drives=approved_drives,
                           my_applications=my_applications,
                           applied_drive_ids=applied_drive_ids)


@student_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@student_required
def profile():
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        cgpa_str = request.form.get('cgpa', '')

        if not full_name:
            flash('Full name is required.', 'danger')
            return redirect(url_for('student.profile'))
        if phone and not is_valid_phone(phone):
            flash('Please enter a valid phone number.', 'danger')
            return redirect(url_for('student.profile'))

        try:
            cgpa = float(cgpa_str) if cgpa_str else None
        except ValueError:
            cgpa = None
        if cgpa is not None and (cgpa < 0 or cgpa > 10):
            flash('CGPA must be between 0 and 10.', 'danger')
            return redirect(url_for('student.profile'))

        student.full_name = full_name
        student.department = request.form.get('department', '').strip()
        student.year_of_study = request.form.get('year_of_study', type=int)
        student.phone = phone
        student.address = request.form.get('address', '').strip()
        student.skills = request.form.get('skills', '').strip()
        student.cgpa = cgpa

        # Handle resume upload
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(f"{student.roll_number}_{file.filename}")
                upload_path = current_app.config['UPLOAD_FOLDER']
                os.makedirs(upload_path, exist_ok=True)
                file.save(os.path.join(upload_path, filename))
                student.resume_filename = filename

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('student.profile'))

    return render_template('student/profile.html', student=student)


@student_bp.route('/drives')
@login_required
@student_required
def drives():
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()

    approved_drives = PlacementDrive.query.filter(
        PlacementDrive.status == 'approved',
        PlacementDrive.application_deadline >= date.today()
    ).order_by(PlacementDrive.application_deadline.asc()).all()

    applied_drive_ids = [app.drive_id for app in Application.query.filter_by(student_id=student.id).all()]

    return render_template('student/drives.html',
                           drives=approved_drives,
                           applied_drive_ids=applied_drive_ids,
                           student=student)


@student_bp.route('/drive/<int:drive_id>')
@login_required
@student_required
def view_drive(drive_id):
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive.query.get_or_404(drive_id)
    already_applied = Application.query.filter_by(student_id=student.id, drive_id=drive.id).first()
    return render_template('student/view_drive.html', drive=drive, already_applied=already_applied, student=student)


@student_bp.route('/drive/<int:drive_id>/apply', methods=['POST'])
@login_required
@student_required
def apply_drive(drive_id):
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive.query.get_or_404(drive_id)

    # Validations
    if drive.status != 'approved':
        flash('This drive is not currently accepting applications.', 'warning')
        return redirect(url_for('student.drives'))

    if drive.application_deadline < date.today():
        flash('The application deadline has passed.', 'warning')
        return redirect(url_for('student.drives'))

    # Check duplicate
    existing = Application.query.filter_by(student_id=student.id, drive_id=drive.id).first()
    if existing:
        flash('You have already applied to this drive.', 'warning')
        return redirect(url_for('student.drives'))

    # Check CGPA eligibility
    if drive.min_cgpa and student.cgpa and student.cgpa < drive.min_cgpa:
        flash(f'You do not meet the minimum CGPA requirement ({drive.min_cgpa}).', 'warning')
        return redirect(url_for('student.view_drive', drive_id=drive.id))

    # Check department eligibility
    if drive.eligible_departments and drive.eligible_departments.strip():
        eligible = [d.strip().lower() for d in drive.eligible_departments.split(',') if d.strip()]
        student_dept = (student.department or '').strip().lower()
        if eligible and student_dept and student_dept not in eligible:
            flash(f'Your department ({student.department}) is not eligible for this drive.', 'warning')
            return redirect(url_for('student.view_drive', drive_id=drive.id))

    application = Application(
        student_id=student.id,
        drive_id=drive.id,
        status='applied'
    )
    db.session.add(application)
    db.session.commit()
    flash(f'Successfully applied to "{drive.job_title}"!', 'success')
    return redirect(url_for('student.my_applications'))


@student_bp.route('/applications')
@login_required
@student_required
def my_applications():
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()
    applications = Application.query.filter_by(student_id=student.id).order_by(Application.application_date.desc()).all()
    return render_template('student/applications.html', applications=applications, student=student)


@student_bp.route('/history')
@login_required
@student_required
def placement_history():
    student = StudentProfile.query.filter_by(user_id=current_user.id).first()
    # Show all applications including past ones
    applications = Application.query.filter_by(student_id=student.id).order_by(Application.application_date.desc()).all()
    return render_template('student/history.html', applications=applications, student=student)


@student_bp.route('/export-csv', methods=['POST'])
@login_required
@student_required
def export_csv():
    """Trigger async CSV export of student's application history."""
    from app import celery

    task = celery.send_task('tasks.export_applications_csv', args=[current_user.id])
    flash('CSV export started! You will be notified when ready.', 'info')
    return redirect(url_for('student.my_applications'))


@student_bp.route('/export-csv-status/<task_id>')
@login_required
@student_required
def export_csv_status(task_id):
    """Check status of CSV export task."""
    from app import celery
    task = celery.AsyncResult(task_id)
    if task.state == 'SUCCESS':
        result = task.result
        return jsonify({'status': 'completed', 'download_url': result.get('filepath', ''), 'count': result.get('count', 0)})
    elif task.state == 'FAILURE':
        return jsonify({'status': 'failed', 'message': str(task.info)})
    return jsonify({'status': 'pending'})
