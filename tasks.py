"""
Celery tasks for Placement Portal.
- Daily reminder: notify students about upcoming deadlines
- Monthly report: send placement activity summary to admin
- CSV export: async export of student application history
"""
import os
import csv
import requests
from io import StringIO
from datetime import date, datetime, timedelta
from celery.schedules import crontab


def register_tasks(celery_app):
    """Register all Celery tasks and beat schedule."""

    celery_app.conf.beat_schedule = {
        'daily-deadline-reminder': {
            'task': 'tasks.send_daily_reminders',
            'schedule': crontab(hour=9, minute=0),  # Every day at 9 AM
        },
        'monthly-activity-report': {
            'task': 'tasks.send_monthly_report',
            'schedule': crontab(day_of_month=1, hour=8, minute=0),  # 1st of every month at 8 AM
        },
    }
    celery_app.conf.timezone = 'Asia/Kolkata'

    @celery_app.task(name='tasks.send_daily_reminders')
    def send_daily_reminders():
        """Send reminders to students about upcoming application deadlines (within 3 days)."""
        from models import db, PlacementDrive, StudentProfile, User
        from flask_mail import Message
        from app import mail, create_app

        app = create_app()
        with app.app_context():
            upcoming_deadline = date.today() + timedelta(days=3)
            drives = PlacementDrive.query.filter(
                PlacementDrive.status == 'approved',
                PlacementDrive.application_deadline >= date.today(),
                PlacementDrive.application_deadline <= upcoming_deadline
            ).all()

            if not drives:
                return 'No upcoming deadlines within 3 days.'

            students = StudentProfile.query.join(User).filter(
                User.is_active_account == True,
                User.is_blacklisted == False
            ).all()

            drive_info = []
            for d in drives:
                drive_info.append(f"- {d.job_title} by {d.company.company_name} (Deadline: {d.application_deadline})")
            drive_text = '\n'.join(drive_info)

            # Try Google Chat Webhook
            webhook_url = app.config.get('GOOGLE_CHAT_WEBHOOK_URL', '')
            if webhook_url:
                try:
                    payload = {
                        'text': f"📢 *Placement Portal - Upcoming Deadlines*\n\n"
                                f"The following drives have deadlines within 3 days:\n{drive_text}\n\n"
                                f"Login to apply: http://localhost:5000/student/drives"
                    }
                    requests.post(webhook_url, json=payload, timeout=10)
                except Exception:
                    pass

            # Send email to each student
            sent = 0
            for student in students:
                user = User.query.get(student.user_id)
                if user and user.email:
                    try:
                        msg = Message(
                            subject='Placement Portal - Upcoming Deadlines Reminder',
                            recipients=[user.email],
                            html=f"""
                            <h2>Upcoming Placement Drive Deadlines</h2>
                            <p>Dear {student.full_name},</p>
                            <p>The following placement drives have deadlines approaching within 3 days:</p>
                            <ul>
                            {''.join(f'<li><strong>{d.job_title}</strong> by {d.company.company_name} - Deadline: {d.application_deadline}</li>' for d in drives)}
                            </ul>
                            <p>Don't miss out! <a href="http://localhost:5000/student/drives">View Drives</a></p>
                            <p>Best regards,<br>Placement Cell</p>
                            """
                        )
                        mail.send(msg)
                        sent += 1
                    except Exception:
                        pass

            return f'Reminders sent to {sent} students for {len(drives)} upcoming drives.'

    @celery_app.task(name='tasks.send_monthly_report')
    def send_monthly_report():
        """Generate and send monthly placement activity report to admin."""
        from models import db, User, PlacementDrive, Application, StudentProfile, CompanyProfile
        from flask_mail import Message
        from app import mail, create_app

        app = create_app()
        with app.app_context():
            today = date.today()
            first_of_this_month = today.replace(day=1)
            last_month_end = first_of_this_month - timedelta(days=1)
            last_month_start = last_month_end.replace(day=1)

            # Stats for last month
            drives_conducted = PlacementDrive.query.filter(
                PlacementDrive.created_at >= datetime.combine(last_month_start, datetime.min.time()),
                PlacementDrive.created_at <= datetime.combine(last_month_end, datetime.max.time())
            ).count()

            applications_received = Application.query.filter(
                Application.application_date >= datetime.combine(last_month_start, datetime.min.time()),
                Application.application_date <= datetime.combine(last_month_end, datetime.max.time())
            ).count()

            students_selected = Application.query.filter(
                Application.status == 'selected',
                Application.updated_at >= datetime.combine(last_month_start, datetime.min.time()),
                Application.updated_at <= datetime.combine(last_month_end, datetime.max.time())
            ).count()

            total_students = StudentProfile.query.count()
            total_companies = CompanyProfile.query.count()
            total_drives = PlacementDrive.query.count()
            total_applications = Application.query.count()
            total_selected = Application.query.filter_by(status='selected').count()

            month_name = last_month_start.strftime('%B %Y')

            html_report = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 20px; }}
                    .header {{ background: #1a3c6e; color: white; padding: 20px; text-align: center; border-radius: 8px; }}
                    .stats-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 15px; margin: 20px 0; }}
                    .stat-card {{ background: #f8f9fa; border: 1px solid #dee2e6; border-radius: 8px; padding: 20px; text-align: center; }}
                    .stat-value {{ font-size: 32px; font-weight: bold; color: #1a3c6e; }}
                    .stat-label {{ color: #6c757d; margin-top: 5px; }}
                    .section {{ margin: 20px 0; }}
                    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
                    th {{ background: #1a3c6e; color: white; padding: 10px; text-align: left; }}
                    td {{ padding: 10px; border-bottom: 1px solid #dee2e6; }}
                    .footer {{ text-align: center; color: #6c757d; margin-top: 30px; padding: 15px; border-top: 1px solid #dee2e6; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Monthly Placement Activity Report</h1>
                    <p>{month_name}</p>
                </div>

                <div class="section">
                    <h2>Monthly Summary ({month_name})</h2>
                    <div class="stats-grid">
                        <div class="stat-card">
                            <div class="stat-value">{drives_conducted}</div>
                            <div class="stat-label">Drives Conducted</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">{applications_received}</div>
                            <div class="stat-label">Applications Received</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-value">{students_selected}</div>
                            <div class="stat-label">Students Selected</div>
                        </div>
                    </div>
                </div>

                <div class="section">
                    <h2>Overall Statistics</h2>
                    <table>
                        <tr><th>Metric</th><th>Count</th></tr>
                        <tr><td>Total Registered Students</td><td>{total_students}</td></tr>
                        <tr><td>Total Registered Companies</td><td>{total_companies}</td></tr>
                        <tr><td>Total Placement Drives</td><td>{total_drives}</td></tr>
                        <tr><td>Total Applications</td><td>{total_applications}</td></tr>
                        <tr><td>Total Selections</td><td>{total_selected}</td></tr>
                    </table>
                </div>

                <div class="footer">
                    <p>Generated on {today.strftime('%d %B %Y')} | Placement Portal - Institute Placement Cell</p>
                </div>
            </body>
            </html>
            """

            # Send to admin
            admin = User.query.filter_by(role='admin').first()
            if admin:
                try:
                    msg = Message(
                        subject=f'Monthly Placement Report - {month_name}',
                        recipients=[admin.email],
                        html=html_report
                    )
                    mail.send(msg)
                except Exception:
                    pass

            return f'Monthly report for {month_name} generated and sent.'

    @celery_app.task(name='tasks.export_applications_csv', bind=True)
    def export_applications_csv(self, student_user_id):
        """Export a student's placement application history as CSV."""
        from models import db, StudentProfile, Application, PlacementDrive, CompanyProfile
        from app import create_app

        app = create_app()
        with app.app_context():
            student = StudentProfile.query.filter_by(user_id=student_user_id).first()
            if not student:
                return {'status': 'error', 'message': 'Student not found'}

            applications = Application.query.filter_by(student_id=student.id)\
                .order_by(Application.application_date.desc()).all()

            export_dir = app.config.get('EXPORT_FOLDER', 'static/exports')
            os.makedirs(export_dir, exist_ok=True)

            filename = f"applications_{student.roll_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            filepath = os.path.join(export_dir, filename)

            with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow([
                    'Student ID', 'Student Name', 'Roll Number',
                    'Company Name', 'Drive Title', 'Job Type',
                    'Application Status', 'Application Date', 'Remarks'
                ])
                for app_record in applications:
                    drive = PlacementDrive.query.get(app_record.drive_id)
                    company = CompanyProfile.query.get(drive.company_id) if drive else None
                    writer.writerow([
                        student.id,
                        student.full_name,
                        student.roll_number,
                        company.company_name if company else 'N/A',
                        drive.job_title if drive else 'N/A',
                        drive.job_type if drive else 'N/A',
                        app_record.status,
                        app_record.application_date.strftime('%Y-%m-%d %H:%M') if app_record.application_date else '',
                        app_record.remarks or ''
                    ])

            return {
                'status': 'success',
                'filename': filename,
                'filepath': f'/static/exports/{filename}',
                'count': len(applications)
            }

    return {
        'send_daily_reminders': send_daily_reminders,
        'send_monthly_report': send_monthly_report,
        'export_applications_csv': export_applications_csv,
    }
