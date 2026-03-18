import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_cors import CORS
from models import db, Mentor, Mentee, AcademicRecord, LeaveRequest, Message
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'mentee-portal-secret-key-change-in-production'
db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mentorconnect.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
CORS(app)
db.init_app(app)


def get_mentee():
    """Get the logged-in mentee from session."""
    if 'mentee_id' not in session:
        return None
    return db.session.get(Mentee, session['mentee_id'])


def get_unread_count(mentee_id):
    """Count unread messages for a mentee."""
    return Message.query.filter_by(
        receiver_type='mentee', receiver_id=mentee_id, is_read=False
    ).count()


@app.route('/')
def index():
    if 'mentee_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        student_id = request.form.get('student_id', '').strip()
        password = request.form.get('password', '')
        mentee = Mentee.query.filter_by(student_id=student_id).first()
        if mentee and mentee.check_password(password):
            session['mentee_id'] = mentee.id
            return redirect(url_for('dashboard'))
        return render_template('mentee/login.html', error='Invalid Student ID or password.')
    return render_template('mentee/login.html')


@app.route('/logout')
def logout():
    session.pop('mentee_id', None)
    return redirect(url_for('login'))


@app.route('/dashboard')
def dashboard():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('login'))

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


@app.route('/academics')
def academics():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('login'))

    records = mentee.academic_records
    unread_count = get_unread_count(mentee.id)

    return render_template('mentee/academics.html',
                           mentee=mentee, records=records, tab='academics',
                           unread_count=unread_count)


@app.route('/leave', methods=['GET', 'POST'])
def leave():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('login'))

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


@app.route('/messages')
def messages():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('login'))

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


@app.route('/messages/send', methods=['POST'])
def send_message():
    mentee = get_mentee()
    if not mentee:
        return redirect(url_for('login'))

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
    return redirect(url_for('messages', success='Message sent successfully.'))


@app.route('/messages/read/<int:msg_id>', methods=['POST'])
def mark_read(msg_id):
    mentee = get_mentee()
    if not mentee:
        return '', 401

    msg = db.session.get(Message, msg_id)
    if msg and msg.receiver_type == 'mentee' and msg.receiver_id == mentee.id:
        msg.is_read = True
        db.session.commit()
    return '', 200


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(port=5002, debug=True)
