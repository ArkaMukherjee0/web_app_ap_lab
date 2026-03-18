"""MentorConnect — Single unified Flask app for Render deployment.

Serves both portals under /mentor and /mentee URL prefixes.
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import Flask, Blueprint, render_template, request, redirect, url_for, session
from models import db, Mentor, Mentee, AcademicRecord, LeaveRequest, Message

from datetime import datetime, timedelta
import random

# ---------------------------------------------------------------------------
# Auto-seed (runs once when the database is empty)
# ---------------------------------------------------------------------------

def _seed_database():
    random.seed(42)

    m1 = Mentor(employee_id='EMP001', name='Dr. Rajesh Kumar', department='Computer Science')
    m1.set_password('mentor123')
    m2 = Mentor(employee_id='EMP002', name='Dr. Priya Sharma', department='Computer Science')
    m2.set_password('mentor123')
    db.session.add_all([m1, m2])
    db.session.flush()

    students = [
        ('STU001', 'Aarav Patel',  '9876543210', m1.id),
        ('STU002', 'Sneha Reddy',  '9876543211', m1.id),
        ('STU003', 'Rohan Gupta',  '9876543212', m1.id),
        ('STU004', 'Ananya Singh', '9876543213', m1.id),
        ('STU005', 'Vikram Joshi', '9876543214', m2.id),
        ('STU006', 'Meera Nair',   '9876543215', m2.id),
    ]
    mentees = []
    for sid, name, phone, mid in students:
        s = Mentee(student_id=sid, name=name, phone=phone, mentor_id=mid)
        s.set_password('student123')
        mentees.append(s)
    db.session.add_all(mentees)
    db.session.flush()

    for mentee in mentees:
        for sem in [5, 6]:
            db.session.add(AcademicRecord(
                mentee_id=mentee.id, semester=sem,
                gpa=round(random.uniform(7.0, 9.8), 2),
                apl_attendance=round(random.uniform(65, 98), 1),
                cd_attendance=round(random.uniform(60, 95), 1),
                arm_attendance=round(random.uniform(70, 99), 1),
            ))

    now = datetime.utcnow()
    db.session.add_all([
        LeaveRequest(mentee_id=mentees[0].id, date_from='2026-03-15', date_to='2026-03-17',
                     reason='Family function', status='Pending', created_at=now - timedelta(days=1)),
        LeaveRequest(mentee_id=mentees[0].id, date_from='2026-02-10', date_to='2026-02-11',
                     reason='Medical appointment', status='Approved',
                     mentor_remarks='Take care', created_at=now - timedelta(days=30)),
        LeaveRequest(mentee_id=mentees[1].id, date_from='2026-03-20', date_to='2026-03-22',
                     reason='Conference attendance', status='Pending', created_at=now - timedelta(hours=5)),
        LeaveRequest(mentee_id=mentees[2].id, date_from='2026-01-15', date_to='2026-01-16',
                     reason='Personal reasons', status='Rejected',
                     mentor_remarks='Attendance is already low', created_at=now - timedelta(days=60)),
    ])

    db.session.add_all([
        Message(sender_type='mentee', sender_id=mentees[0].id,
                receiver_type='mentor', receiver_id=m1.id,
                subject='Query about project submission',
                body='Dear Sir,\n\nI wanted to know the deadline for the ARM Processors project submission. Could you please confirm if it is March 25th?\n\nThank you,\nAarav',
                created_at=now - timedelta(hours=3), is_read=False),
        Message(sender_type='mentor', sender_id=m1.id,
                receiver_type='mentee', receiver_id=mentees[0].id,
                subject='Re: Query about project submission',
                body='Dear Aarav,\n\nYes, the deadline is March 25th. Please ensure your documentation is complete.\n\nBest regards,\nDr. Kumar',
                created_at=now - timedelta(hours=2), is_read=True),
        Message(sender_type='mentee', sender_id=mentees[1].id,
                receiver_type='mentor', receiver_id=m1.id,
                subject='Request for extra classes',
                body='Dear Sir,\n\nI am finding Compiler Design difficult. Could you recommend any extra resources or arrange extra doubt-clearing sessions?\n\nRegards,\nSneha',
                created_at=now - timedelta(hours=6), is_read=False),
    ])

    db.session.commit()
    print('Database auto-seeded with sample data.')


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-change-in-production')

    # Database — prefer DATABASE_URL env var (Render sets this for Postgres)
    database_url = os.environ.get('DATABASE_URL')
    if database_url:
        # Render gives postgres:// but SQLAlchemy needs postgresql://
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    else:
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mentorconnect.db')
        database_url = f'sqlite:///{db_path}'

    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)

    # Create tables and auto-seed if empty
    with app.app_context():
        db.create_all()
        if not Mentor.query.first():
            _seed_database()

    # Register blueprints
    app.register_blueprint(mentor_bp, url_prefix='/mentor')
    app.register_blueprint(mentee_bp, url_prefix='/mentee')

    # Root landing page
    @app.route('/')
    def index():
        return render_template('landing.html')

    return app


# =========================================================================
# MENTOR BLUEPRINT
# =========================================================================

mentor_bp = Blueprint('mentor', __name__)


def get_mentor():
    if 'mentor_id' not in session:
        return None
    return db.session.get(Mentor, session['mentor_id'])


@mentor_bp.route('/')
def index():
    if 'mentor_id' in session:
        return redirect(url_for('mentor.dashboard'))
    return redirect(url_for('mentor.login'))


@mentor_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        employee_id = request.form.get('employee_id', '').strip()
        password = request.form.get('password', '')
        mentor = Mentor.query.filter_by(employee_id=employee_id).first()
        if mentor and mentor.check_password(password):
            session['mentor_id'] = mentor.id
            return redirect(url_for('mentor.dashboard'))
        return render_template('mentor/login.html', error='Invalid Employee ID or password.')
    return render_template('mentor/login.html')


@mentor_bp.route('/logout')
def logout():
    session.pop('mentor_id', None)
    return redirect(url_for('mentor.login'))


@mentor_bp.route('/dashboard')
def dashboard():
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('mentor.login'))

    mentee_data = []
    total_pending_messages = 0
    total_pending_leaves = 0

    for mentee in mentor.mentees:
        records = mentee.academic_records
        current_record = records[0] if records else None
        gpa = current_record.gpa if current_record else 'N/A'
        avg_attendance = 0
        if current_record:
            avg_attendance = (current_record.apl_attendance + current_record.cd_attendance +
                              current_record.arm_attendance) / 3

        pending_messages = Message.query.filter_by(
            receiver_type='mentor', receiver_id=mentor.id,
            sender_type='mentee', sender_id=mentee.id, is_read=False
        ).count()
        total_pending_messages += pending_messages

        pending_leave_list = LeaveRequest.query.filter_by(
            mentee_id=mentee.id, status='Pending'
        ).all()
        total_pending_leaves += len(pending_leave_list)

        recent_messages = Message.query.filter(
            ((Message.sender_type == 'mentee') & (Message.sender_id == mentee.id) &
             (Message.receiver_type == 'mentor') & (Message.receiver_id == mentor.id)) |
            ((Message.sender_type == 'mentor') & (Message.sender_id == mentor.id) &
             (Message.receiver_type == 'mentee') & (Message.receiver_id == mentee.id))
        ).order_by(Message.created_at.desc()).limit(3).all()

        mentee_data.append({
            'mentee': mentee,
            'gpa': gpa,
            'avg_attendance': avg_attendance,
            'pending_messages': pending_messages,
            'current_record': current_record,
            'pending_leave_list': pending_leave_list,
            'recent_messages': recent_messages,
        })

    success = request.args.get('success')

    return render_template('mentor/dashboard.html',
                           mentor=mentor, mentees=mentee_data,
                           total_pending_messages=total_pending_messages,
                           total_pending_leaves=total_pending_leaves,
                           success=success)


@mentor_bp.route('/mentee/<int:mentee_id>')
def mentee_detail(mentee_id):
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('mentor.login'))

    mentee = db.session.get(Mentee, mentee_id)
    if not mentee or mentee.mentor_id != mentor.id:
        return redirect(url_for('mentor.dashboard'))

    records = mentee.academic_records
    leaves = mentee.leave_requests

    messages = Message.query.filter(
        ((Message.sender_type == 'mentee') & (Message.sender_id == mentee.id) &
         (Message.receiver_type == 'mentor') & (Message.receiver_id == mentor.id)) |
        ((Message.sender_type == 'mentor') & (Message.sender_id == mentor.id) &
         (Message.receiver_type == 'mentee') & (Message.receiver_id == mentee.id))
    ).order_by(Message.created_at.desc()).all()

    unread = Message.query.filter_by(
        sender_type='mentee', sender_id=mentee.id,
        receiver_type='mentor', receiver_id=mentor.id, is_read=False
    ).all()
    for msg in unread:
        msg.is_read = True
    db.session.commit()

    unread_count = Message.query.filter_by(
        sender_type='mentee', sender_id=mentee.id,
        receiver_type='mentor', receiver_id=mentor.id, is_read=False
    ).count()

    success = request.args.get('success')

    return render_template('mentor/mentee_detail.html',
                           mentor=mentor, mentee=mentee,
                           records=records, leaves=leaves,
                           messages=messages, unread_count=unread_count,
                           success=success)


@mentor_bp.route('/mentee/<int:mentee_id>/message', methods=['POST'])
def send_message(mentee_id):
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('mentor.login'))

    mentee = db.session.get(Mentee, mentee_id)
    if not mentee or mentee.mentor_id != mentor.id:
        return redirect(url_for('mentor.dashboard'))

    msg = Message(
        sender_type='mentor',
        sender_id=mentor.id,
        receiver_type='mentee',
        receiver_id=mentee.id,
        subject=request.form['subject'],
        body=request.form['body']
    )
    db.session.add(msg)
    db.session.commit()
    return redirect(url_for('mentor.mentee_detail', mentee_id=mentee_id, success='Message sent successfully.'))


@mentor_bp.route('/leave/<int:leave_id>/action', methods=['POST'])
def leave_action(leave_id):
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('mentor.login'))

    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return redirect(url_for('mentor.dashboard'))

    mentee = db.session.get(Mentee, leave.mentee_id)
    if not mentee or mentee.mentor_id != mentor.id:
        return redirect(url_for('mentor.dashboard'))

    action = request.form.get('action')
    if action in ('Approved', 'Rejected'):
        leave.status = action
        leave.mentor_remarks = request.form.get('remarks', '')
        db.session.commit()

    return redirect(url_for('mentor.mentee_detail', mentee_id=mentee.id,
                            success=f'Leave request {action.lower()}.'))


@mentor_bp.route('/messages/read/<int:msg_id>', methods=['POST'])
def mark_read(msg_id):
    mentor = get_mentor()
    if not mentor:
        return '', 401

    msg = db.session.get(Message, msg_id)
    if msg and msg.receiver_type == 'mentor' and msg.receiver_id == mentor.id:
        msg.is_read = True
        db.session.commit()
    return '', 200


@mentor_bp.route('/broadcast', methods=['POST'])
def broadcast_message():
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('mentor.login'))

    subject = request.form.get('subject', '').strip()
    body = request.form.get('body', '').strip()
    if not subject or not body:
        return redirect(url_for('mentor.dashboard', success='Subject and body are required.'))

    for mentee in mentor.mentees:
        msg = Message(
            sender_type='mentor',
            sender_id=mentor.id,
            receiver_type='mentee',
            receiver_id=mentee.id,
            subject=subject,
            body=body
        )
        db.session.add(msg)
    db.session.commit()

    count = len(mentor.mentees)
    return redirect(url_for('mentor.dashboard', success=f'Broadcast sent to {count} mentee(s).'))


@mentor_bp.route('/group-email', methods=['POST'])
def group_email():
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('mentor.login'))

    subject = request.form.get('subject', '').strip()
    body = request.form.get('body', '').strip()
    smtp_server = request.form.get('smtp_server', '').strip()
    smtp_port = request.form.get('smtp_port', '587').strip()
    sender_email = request.form.get('sender_email', '').strip()
    sender_password = request.form.get('sender_password', '')

    if not subject or not body or not sender_email or not sender_password:
        return redirect(url_for('mentor.dashboard', success='All email fields are required.'))

    recipients = []
    for mentee in mentor.mentees:
        email = getattr(mentee, 'email', None)
        if not email:
            email = f'{mentee.student_id.lower()}@college.edu'
        recipients.append((mentee.name, email))

    if not recipients:
        return redirect(url_for('mentor.dashboard', success='No mentees to email.'))

    errors = []
    sent = 0
    try:
        server = smtplib.SMTP(smtp_server or 'smtp.gmail.com', int(smtp_port))
        server.starttls()
        server.login(sender_email, sender_password)

        for name, addr in recipients:
            try:
                mime = MIMEMultipart()
                mime['From'] = sender_email
                mime['To'] = addr
                mime['Subject'] = subject
                personalized = f'Dear {name},\n\n{body}\n\nBest regards,\n{mentor.name}'
                mime.attach(MIMEText(personalized, 'plain'))
                server.sendmail(sender_email, addr, mime.as_string())
                sent += 1
            except Exception as e:
                errors.append(f'{addr}: {e}')

        server.quit()
    except Exception as e:
        return redirect(url_for('mentor.dashboard', success=f'SMTP connection failed: {e}'))

    result = f'Email sent to {sent} mentee(s).'
    if errors:
        result += f' {len(errors)} failed.'
    return redirect(url_for('mentor.dashboard', success=result))


# =========================================================================
# MENTEE BLUEPRINT
# =========================================================================

mentee_bp = Blueprint('mentee', __name__)


def get_mentee():
    if 'mentee_id' not in session:
        return None
    return db.session.get(Mentee, session['mentee_id'])


def get_unread_count(mentee_id):
    return Message.query.filter_by(
        receiver_type='mentee', receiver_id=mentee_id, is_read=False
    ).count()


@mentee_bp.route('/')
def index():
    if 'mentee_id' in session:
        return redirect(url_for('mentee.dashboard'))
    return redirect(url_for('mentee.login'))


@mentee_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip()
        password = request.form.get('password', '')
        mentee = Mentee.query.filter_by(student_id=student_id).first()
        if mentee and mentee.check_password(password):
            session['mentee_id'] = mentee.id
            return redirect(url_for('mentee.dashboard'))
        return render_template('mentee/login.html', error='Invalid Student ID or password.')
    return render_template('mentee/login.html')


@mentee_bp.route('/logout')
def logout():
    session.pop('mentee_id', None)
    return redirect(url_for('mentee.login'))


@mentee_bp.route('/dashboard')
def dashboard():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('mentee.login'))

    mentor = db.session.get(Mentor, mentee.mentor_id)
    records = mentee.academic_records
    current_record = records[0] if records else None

    avg_attendance = 0
    if current_record:
        avg_attendance = (current_record.apl_attendance + current_record.cd_attendance +
                          current_record.arm_attendance) / 3

    pending_leaves = LeaveRequest.query.filter_by(
        mentee_id=mentee.id, status='Pending'
    ).count()

    unread_count = get_unread_count(mentee.id)

    return render_template('mentee/dashboard.html',
                           mentee=mentee, mentor=mentor, tab='overview',
                           current_record=current_record, avg_attendance=avg_attendance,
                           pending_leaves=pending_leaves, unread_count=unread_count)


@mentee_bp.route('/academics')
def academics():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('mentee.login'))

    records = mentee.academic_records
    unread_count = get_unread_count(mentee.id)

    return render_template('mentee/academics.html',
                           mentee=mentee, records=records, tab='academics',
                           unread_count=unread_count)


@mentee_bp.route('/leave', methods=['GET', 'POST'])
def leave():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('mentee.login'))

    success = None
    if request.method == 'POST':
        leave_req = LeaveRequest(
            mentee_id=mentee.id,
            date_from=request.form['date_from'],
            date_to=request.form['date_to'],
            reason=request.form['reason']
        )
        db.session.add(leave_req)
        db.session.commit()
        success = 'Leave request submitted successfully.'

    leaves = mentee.leave_requests
    unread_count = get_unread_count(mentee.id)

    return render_template('mentee/leave.html',
                           mentee=mentee, leaves=leaves, tab='leave',
                           success=success, unread_count=unread_count)


@mentee_bp.route('/messages')
def messages():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('mentee.login'))

    mentor = db.session.get(Mentor, mentee.mentor_id)
    unread_count = get_unread_count(mentee.id)

    all_messages = Message.query.filter(
        ((Message.sender_type == 'mentee') & (Message.sender_id == mentee.id)) |
        ((Message.receiver_type == 'mentee') & (Message.receiver_id == mentee.id))
    ).order_by(Message.created_at.desc()).all()

    success = request.args.get('success')

    return render_template('mentee/messages.html',
                           mentee=mentee, mentor=mentor, messages=all_messages,
                           tab='messages', unread_count=unread_count, success=success)


@mentee_bp.route('/messages/send', methods=['POST'])
def send_message():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('mentee.login'))

    msg = Message(
        sender_type='mentee',
        sender_id=mentee.id,
        receiver_type='mentor',
        receiver_id=mentee.mentor_id,
        subject=request.form['subject'],
        body=request.form['body']
    )
    db.session.add(msg)
    db.session.commit()
    return redirect(url_for('mentee.messages', success='Message sent successfully.'))


@mentee_bp.route('/messages/read/<int:msg_id>', methods=['POST'])
def mark_read(msg_id):
    mentee = get_mentee()
    if not mentee:
        return '', 401

    msg = db.session.get(Message, msg_id)
    if msg and msg.receiver_type == 'mentee' and msg.receiver_id == mentee.id:
        msg.is_read = True
        db.session.commit()
    return '', 200


# ---------------------------------------------------------------------------
# Entry point (local development)
# ---------------------------------------------------------------------------

app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
