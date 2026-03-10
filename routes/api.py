from flask import Blueprint, jsonify
from flask_login import login_required, current_user
from functools import wraps
from models import db, User, StudentProfile, CompanyProfile, PlacementDrive, Application

api_bp = Blueprint('api', __name__)


def cached_response(timeout=120, key_prefix=None):
    """Decorator for caching API responses using the app's cache instance.
    Cache keys include the current user's ID to prevent cross-user data leaks."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            try:
                from app import cache
                uid = current_user.id if current_user.is_authenticated else 'anon'
                base = key_prefix or f'api_{f.__name__}_{str(args)}_{str(kwargs)}'
                cache_key = f'{base}_u{uid}'
                cached = cache.get(cache_key)
                if cached is not None:
                    return cached
            except Exception:
                cache_key = None

            result = f(*args, **kwargs)

            if cache_key is not None:
                try:
                    cache.set(cache_key, result, timeout=timeout)
                except Exception:
                    pass
            return result
        return decorated_function
    return decorator


@api_bp.route('/students', methods=['GET'])
@login_required
@cached_response(timeout=120, key_prefix='api_students')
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
@cached_response(timeout=120)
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
@cached_response(timeout=120, key_prefix='api_companies')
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
@cached_response(timeout=120)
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
@cached_response(timeout=60, key_prefix='api_drives')
def get_drives():
    if current_user.role == 'admin':
        drives = PlacementDrive.query.all()
    elif current_user.role == 'student':
        drives = PlacementDrive.query.filter_by(status='approved').all()
    elif current_user.role == 'company':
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
@cached_response(timeout=60)
def get_drive(drive_id):
    d = PlacementDrive.query.get_or_404(drive_id)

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
@cached_response(timeout=60, key_prefix='api_applications')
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
@cached_response(timeout=60)
def get_application(app_id):
    a = Application.query.get_or_404(app_id)

    # Access control: admin can see all; student only own; company only for own drives
    if current_user.role == 'student':
        student = StudentProfile.query.filter_by(user_id=current_user.id).first()
        if not student or a.student_id != student.id:
            return jsonify({'error': 'Access denied'}), 403
    elif current_user.role == 'company':
        company = CompanyProfile.query.filter_by(user_id=current_user.id).first()
        drive = PlacementDrive.query.get(a.drive_id)
        if not company or not drive or drive.company_id != company.id:
            return jsonify({'error': 'Access denied'}), 403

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
@cached_response(timeout=180, key_prefix='api_stats')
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
