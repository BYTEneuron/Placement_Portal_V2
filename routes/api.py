from flask import Blueprint, jsonify
from flask_login import login_required, current_user
from models import db, User, StudentProfile, CompanyProfile, PlacementDrive, Application

api_bp = Blueprint('api', __name__)


@api_bp.route('/students', methods=['GET'])
@login_required
def get_students():
    if current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    students = StudentProfile.query.all()
    result = []
    for s in students:
        result.append({
            'id': s.id,
            'full_name': s.full_name,
            'roll_number': s.roll_number,
            'department': s.department,
            'year_of_study': s.year_of_study,
            'cgpa': s.cgpa,
            'phone': s.phone
        })
    return jsonify(result)


@api_bp.route('/students/<int:student_id>', methods=['GET'])
@login_required
def get_student(student_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    s = StudentProfile.query.get_or_404(student_id)
    return jsonify({
        'id': s.id,
        'full_name': s.full_name,
        'roll_number': s.roll_number,
        'department': s.department,
        'year_of_study': s.year_of_study,
        'cgpa': s.cgpa,
        'phone': s.phone,
        'skills': s.skills,
        'address': s.address
    })


@api_bp.route('/companies', methods=['GET'])
@login_required
def get_companies():
    if current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    companies = CompanyProfile.query.all()
    result = []
    for c in companies:
        result.append({
            'id': c.id,
            'company_name': c.company_name,
            'industry': c.industry,
            'website': c.website,
            'hr_name': c.hr_name,
            'hr_email': c.hr_email,
            'approval_status': c.approval_status
        })
    return jsonify(result)


@api_bp.route('/companies/<int:company_id>', methods=['GET'])
@login_required
def get_company(company_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    c = CompanyProfile.query.get_or_404(company_id)
    return jsonify({
        'id': c.id,
        'company_name': c.company_name,
        'industry': c.industry,
        'description': c.description,
        'website': c.website,
        'hr_name': c.hr_name,
        'hr_email': c.hr_email,
        'hr_phone': c.hr_phone,
        'address': c.address,
        'approval_status': c.approval_status
    })


@api_bp.route('/drives', methods=['GET'])
@login_required
def get_drives():
    # Role-based drive visibility
    if current_user.role == 'admin':
        drives = PlacementDrive.query.all()
    elif current_user.role == 'student':
        # Students only see approved drives
        drives = PlacementDrive.query.filter_by(status='approved').all()
    elif current_user.role == 'company':
        # Companies see their own drives (any status)
        company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
        if company:
            drives = PlacementDrive.query.filter_by(company_id=company.id).all()
        else:
            drives = []
    else:
        return jsonify({'error': 'Access denied'}), 403

    result = []
    for d in drives:
        result.append({
            'id': d.id,
            'company_id': d.company_id,
            'company_name': d.company.company_name if d.company else None,
            'job_title': d.job_title,
            'job_type': d.job_type,
            'location': d.location,
            'salary_package': d.salary_package,
            'min_cgpa': d.min_cgpa,
            'application_deadline': str(d.application_deadline),
            'status': d.status,
            'max_positions': d.max_positions
        })
    return jsonify(result)


@api_bp.route('/drives/<int:drive_id>', methods=['GET'])
@login_required
def get_drive(drive_id):
    d = PlacementDrive.query.get_or_404(drive_id)

    # Role-based access for single drive
    if current_user.role == 'student' and d.status != 'approved':
        return jsonify({'error': 'Access denied'}), 403
    elif current_user.role == 'company':
        company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
        if not company or d.company_id != company.id:
            return jsonify({'error': 'Access denied'}), 403

    return jsonify({
        'id': d.id,
        'company_id': d.company_id,
        'company_name': d.company.company_name if d.company else None,
        'job_title': d.job_title,
        'job_description': d.job_description,
        'job_type': d.job_type,
        'location': d.location,
        'salary_package': d.salary_package,
        'eligibility_criteria': d.eligibility_criteria,
        'min_cgpa': d.min_cgpa,
        'eligible_departments': d.eligible_departments,
        'application_deadline': str(d.application_deadline),
        'max_positions': d.max_positions,
        'status': d.status
    })


@api_bp.route('/applications', methods=['GET'])
@login_required
def get_applications():
    if current_user.role == 'admin':
        apps = Application.query.all()
    elif current_user.role == 'student':
        student = StudentProfile.query.filter_by(user_id=current_user.id).first()
        apps = Application.query.filter_by(student_id=student.id).all() if student else []
    elif current_user.role == 'company':
        company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
        if company:
            drive_ids = [d.id for d in PlacementDrive.query.filter_by(company_id=company.id).all()]
            apps = Application.query.filter(Application.drive_id.in_(drive_ids)).all()
        else:
            apps = []
    else:
        return jsonify({'error': 'Access denied'}), 403

    result = []
    for a in apps:
        result.append({
            'id': a.id,
            'student_id': a.student_id,
            'student_name': a.student.full_name if a.student else None,
            'drive_id': a.drive_id,
            'drive_title': a.drive.job_title if a.drive else None,
            'application_date': str(a.application_date),
            'status': a.status,
            'remarks': a.remarks
        })
    return jsonify(result)


@api_bp.route('/applications/<int:app_id>', methods=['GET'])
@login_required
def get_application(app_id):
    a = Application.query.get_or_404(app_id)
    return jsonify({
        'id': a.id,
        'student_id': a.student_id,
        'student_name': a.student.full_name if a.student else None,
        'drive_id': a.drive_id,
        'drive_title': a.drive.job_title if a.drive else None,
        'application_date': str(a.application_date),
        'status': a.status,
        'remarks': a.remarks
    })


@api_bp.route('/stats', methods=['GET'])
@login_required
def get_stats():
    if current_user.role != 'admin':
        return jsonify({'error': 'Access denied'}), 403
    return jsonify({
        'total_students': StudentProfile.query.count(),
        'total_companies': CompanyProfile.query.count(),
        'total_drives': PlacementDrive.query.count(),
        'total_applications': Application.query.count(),
        'pending_companies': CompanyProfile.query.filter_by(approval_status='pending').count(),
        'pending_drives': PlacementDrive.query.filter_by(status='pending').count(),
        'selected_students': Application.query.filter_by(status='selected').count()
    })
