from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from functools import wraps
from models import db, User, StudentProfile, CompanyProfile, PlacementDrive, Application

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admin privileges required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    total_students = StudentProfile.query.count()
    total_companies = CompanyProfile.query.count()
    total_drives = PlacementDrive.query.count()
    total_applications = Application.query.count()
    pending_companies = CompanyProfile.query.filter_by(approval_status='pending').count()
    pending_drives = PlacementDrive.query.filter_by(status='pending').count()
    selected_count = Application.query.filter_by(status='selected').count()

    recent_applications = Application.query.order_by(Application.application_date.desc()).limit(10).all()

    return render_template('admin/dashboard.html',
                           total_students=total_students,
                           total_companies=total_companies,
                           total_drives=total_drives,
                           total_applications=total_applications,
                           pending_companies=pending_companies,
                           pending_drives=pending_drives,
                           selected_count=selected_count,
                           recent_applications=recent_applications)


# ===== Company Management =====

@admin_bp.route('/companies')
@login_required
@admin_required
def companies():
    search = request.args.get('search', '').strip()
    status_filter = request.args.get('status', '')

    query = CompanyProfile.query
    if search:
        query = query.filter(CompanyProfile.company_name.ilike(f'%{search}%'))
    if status_filter:
        query = query.filter_by(approval_status=status_filter)

    companies_list = query.order_by(CompanyProfile.id.desc()).all()
    return render_template('admin/companies.html', companies=companies_list, search=search, status_filter=status_filter)


@admin_bp.route('/company/<int:company_id>')
@login_required
@admin_required
def view_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    drives = PlacementDrive.query.filter_by(company_id=company.id).all()
    return render_template('admin/view_company.html', company=company, drives=drives)


@admin_bp.route('/company/<int:company_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    company.approval_status = 'approved'
    db.session.commit()
    flash(f'{company.company_name} has been approved.', 'success')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    company.approval_status = 'rejected'
    db.session.commit()
    flash(f'{company.company_name} has been rejected.', 'warning')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/blacklist', methods=['POST'])
@login_required
@admin_required
def blacklist_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    user = User.query.get(company.user_id)
    user.is_blacklisted = not user.is_blacklisted
    db.session.commit()
    status = 'blacklisted' if user.is_blacklisted else 'unblacklisted'
    flash(f'{company.company_name} has been {status}.', 'info')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    if request.method == 'POST':
        company.company_name = request.form.get('company_name', '').strip()
        company.industry = request.form.get('industry', '').strip()
        company.description = request.form.get('description', '').strip()
        company.website = request.form.get('website', '').strip()
        company.hr_name = request.form.get('hr_name', '').strip()
        company.hr_email = request.form.get('hr_email', '').strip()
        company.hr_phone = request.form.get('hr_phone', '').strip()
        company.address = request.form.get('address', '').strip()
        db.session.commit()
        flash(f'Company {company.company_name} updated successfully.', 'success')
        return redirect(url_for('admin.view_company', company_id=company.id))
    return render_template('admin/edit_company.html', company=company)


@admin_bp.route('/company/<int:company_id>/deactivate', methods=['POST'])
@login_required
@admin_required
def deactivate_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    user = User.query.get(company.user_id)
    user.is_active_account = not user.is_active_account
    db.session.commit()
    status = 'deactivated' if not user.is_active_account else 'activated'
    flash(f'{company.company_name} has been {status}.', 'info')
    return redirect(url_for('admin.companies'))


@admin_bp.route('/company/<int:company_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_company(company_id):
    company = CompanyProfile.query.get_or_404(company_id)
    user = User.query.get(company.user_id)
    db.session.delete(user)
    db.session.commit()
    flash(f'Company {company.company_name} has been deleted.', 'success')
    return redirect(url_for('admin.companies'))


# ===== Student Management =====

@admin_bp.route('/students')
@login_required
@admin_required
def students():
    search = request.args.get('search', '').strip()

    query = StudentProfile.query
    if search:
        filters = [
            StudentProfile.full_name.ilike(f'%{search}%'),
            StudentProfile.roll_number.ilike(f'%{search}%'),
            StudentProfile.phone.ilike(f'%{search}%')
        ]
        # Also match numeric student ID if search is a number
        if search.isdigit():
            filters.append(StudentProfile.id == int(search))
        query = query.filter(db.or_(*filters))

    students_list = query.order_by(StudentProfile.id.desc()).all()
    return render_template('admin/students.html', students=students_list, search=search)


@admin_bp.route('/student/<int:student_id>')
@login_required
@admin_required
def view_student(student_id):
    student = StudentProfile.query.get_or_404(student_id)
    applications = Application.query.filter_by(student_id=student.id).all()
    return render_template('admin/view_student.html', student=student, applications=applications)


@admin_bp.route('/student/<int:student_id>/blacklist', methods=['POST'])
@login_required
@admin_required
def blacklist_student(student_id):
    student = StudentProfile.query.get_or_404(student_id)
    user = User.query.get(student.user_id)
    user.is_blacklisted = not user.is_blacklisted
    db.session.commit()
    status = 'blacklisted' if user.is_blacklisted else 'unblacklisted'
    flash(f'{student.full_name} has been {status}.', 'info')
    return redirect(url_for('admin.students'))


@admin_bp.route('/student/<int:student_id>/deactivate', methods=['POST'])
@login_required
@admin_required
def deactivate_student(student_id):
    student = StudentProfile.query.get_or_404(student_id)
    user = User.query.get(student.user_id)
    user.is_active_account = not user.is_active_account
    db.session.commit()
    status = 'deactivated' if not user.is_active_account else 'activated'
    flash(f'{student.full_name} has been {status}.', 'info')
    return redirect(url_for('admin.students'))


@admin_bp.route('/student/<int:student_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_student(student_id):
    student = StudentProfile.query.get_or_404(student_id)
    if request.method == 'POST':
        student.full_name = request.form.get('full_name', '').strip()
        student.department = request.form.get('department', '').strip()
        year = request.form.get('year_of_study', '')
        student.year_of_study = int(year) if year else None
        cgpa = request.form.get('cgpa', '')
        try:
            student.cgpa = float(cgpa) if cgpa else None
        except ValueError:
            student.cgpa = None
        student.phone = request.form.get('phone', '').strip()
        student.address = request.form.get('address', '').strip()
        student.skills = request.form.get('skills', '').strip()
        db.session.commit()
        flash(f'Student {student.full_name} updated successfully.', 'success')
        return redirect(url_for('admin.view_student', student_id=student.id))
    return render_template('admin/edit_student.html', student=student)


@admin_bp.route('/student/<int:student_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_student(student_id):
    student = StudentProfile.query.get_or_404(student_id)
    user = User.query.get(student.user_id)
    db.session.delete(user)
    db.session.commit()
    flash(f'Student {student.full_name} has been deleted.', 'success')
    return redirect(url_for('admin.students'))


# ===== Placement Drive Management =====

@admin_bp.route('/drives')
@login_required
@admin_required
def drives():
    status_filter = request.args.get('status', '')
    query = PlacementDrive.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    drives_list = query.order_by(PlacementDrive.created_at.desc()).all()
    return render_template('admin/drives.html', drives=drives_list, status_filter=status_filter)


@admin_bp.route('/drive/<int:drive_id>')
@login_required
@admin_required
def view_drive(drive_id):
    drive = PlacementDrive.query.get_or_404(drive_id)
    applications = Application.query.filter_by(drive_id=drive.id).all()
    return render_template('admin/view_drive.html', drive=drive, applications=applications)


@admin_bp.route('/drive/<int:drive_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_drive(drive_id):
    drive = PlacementDrive.query.get_or_404(drive_id)
    drive.status = 'approved'
    db.session.commit()
    flash(f'Drive "{drive.job_title}" has been approved.', 'success')
    return redirect(url_for('admin.drives'))


@admin_bp.route('/drive/<int:drive_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_drive(drive_id):
    drive = PlacementDrive.query.get_or_404(drive_id)
    drive.status = 'rejected'
    db.session.commit()
    flash(f'Drive "{drive.job_title}" has been rejected.', 'warning')
    return redirect(url_for('admin.drives'))


# ===== Applications =====

@admin_bp.route('/applications')
@login_required
@admin_required
def applications():
    status_filter = request.args.get('status', '')
    query = Application.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    apps = query.order_by(Application.application_date.desc()).all()
    return render_template('admin/applications.html', applications=apps, status_filter=status_filter)
