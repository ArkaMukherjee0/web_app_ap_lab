import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_cors import CORS
from models import db, Mentor, Mentee, AcademicRecord, LeaveRequest, Message

app = Flask(__name__)
app.secret_key = 'mentor-portal-secret-key-change-in-production'
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mentorconnect.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
CORS(app)
db.init_app(app)


def get_mentor():
    """Get the logged-in mentor from session."""
    if 'mentor_id' not in session:
        return None
    return db.session.get(Mentor, session['mentor_id'])


@app.route('/')
def index():
    if 'mentor_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        employee_id = request.form.get('employee_id', '').strip()
        password = request.form.get('password', '')
        mentor = Mentor.query.filter_by(employee_id=employee_id).first()
        if mentor and mentor.check_password(password):
            session['mentor_id'] = mentor.id
            return redirect(url_for('dashboard'))
        return render_template('mentor/login.html', error='Invalid Employee ID or password.')
    return render_template('mentor/login.html')


@app.route('/logout')
def logout():
    session.pop('mentor_id', None)
    return redirect(url_for('login'))


@app.route('/dashboard')
def dashboard():
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('login'))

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


@app.route('/mentee/<int:mentee_id>')
def mentee_detail(mentee_id):
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('login'))

    mentee = db.session.get(Mentee, mentee_id)
    if not mentee or mentee.mentor_id != mentor.id:
        return redirect(url_for('dashboard'))

    records = mentee.academic_records
    leaves = mentee.leave_requests

    messages = Message.query.filter(
        ((Message.sender_type == 'mentee') & (Message.sender_id == mentee.id) &
         (Message.receiver_type == 'mentor') & (Message.receiver_id == mentor.id)) |
        ((Message.sender_type == 'mentor') & (Message.sender_id == mentor.id) &
         (Message.receiver_type == 'mentee') & (Message.receiver_id == mentee.id))
    ).order_by(Message.created_at.desc()).all()

    # Mark mentee messages as read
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


@app.route('/mentee/<int:mentee_id>/message', methods=['POST'])
def send_message(mentee_id):
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('login'))

    mentee = db.session.get(Mentee, mentee_id)
    if not mentee or mentee.mentor_id != mentor.id:
        return redirect(url_for('dashboard'))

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
    return redirect(url_for('mentee_detail', mentee_id=mentee_id, success='Message sent successfully.'))


@app.route('/leave/<int:leave_id>/action', methods=['POST'])
def leave_action(leave_id):
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('login'))

    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return redirect(url_for('dashboard'))

    mentee = db.session.get(Mentee, leave.mentee_id)
    if not mentee or mentee.mentor_id != mentor.id:
        return redirect(url_for('dashboard'))

    action = request.form.get('action')
    if action in ('Approved', 'Rejected'):
        leave.status = action
        leave.mentor_remarks = request.form.get('remarks', '')
        db.session.commit()

    return redirect(url_for('mentee_detail', mentee_id=mentee.id,
                            success=f'Leave request {action.lower()}.'))


@app.route('/messages/read/<int:msg_id>', methods=['POST'])
def mark_read(msg_id):
    mentor = get_mentor()
    if not mentor:
        return '', 401

    msg = db.session.get(Message, msg_id)
    if msg and msg.receiver_type == 'mentor' and msg.receiver_id == mentor.id:
        msg.is_read = True
        db.session.commit()
    return '', 200


@app.route('/broadcast', methods=['POST'])
def broadcast_message():
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('login'))

    subject = request.form.get('subject', '').strip()
    body = request.form.get('body', '').strip()
    if not subject or not body:
        return redirect(url_for('dashboard', success='Subject and body are required.'))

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
    return redirect(url_for('dashboard', success=f'Broadcast sent to {count} mentee(s).'))


@app.route('/group-email', methods=['POST'])
def group_email():
    mentor = get_mentor()
    if not mentor:
        return redirect(url_for('login'))

    subject = request.form.get('subject', '').strip()
    body = request.form.get('body', '').strip()
    smtp_server = request.form.get('smtp_server', '').strip()
    smtp_port = request.form.get('smtp_port', '587').strip()
    sender_email = request.form.get('sender_email', '').strip()
    sender_password = request.form.get('sender_password', '')

    if not subject or not body or not sender_email or not sender_password:
        return redirect(url_for('dashboard', success='All email fields are required.'))

    # Collect mentee emails (use student_id@college.edu as placeholder pattern)
    recipients = []
    for mentee in mentor.mentees:
        email = getattr(mentee, 'email', None)
        if not email:
            email = f'{mentee.student_id.lower()}@college.edu'
        recipients.append((mentee.name, email))

    if not recipients:
        return redirect(url_for('dashboard', success='No mentees to email.'))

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
        return redirect(url_for('dashboard', success=f'SMTP connection failed: {e}'))

    result = f'Email sent to {sent} mentee(s).'
    if errors:
        result += f' {len(errors)} failed.'
    return redirect(url_for('dashboard', success=result))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(port=5001, debug=True)
