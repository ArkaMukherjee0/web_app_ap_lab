"""Seed the database with sample mentors, mentees, academic records, and messages."""
import os
import sys
from flask import Flask
from models import db, Mentor, Mentee, AcademicRecord, LeaveRequest, Message
from datetime import datetime, timedelta

def create_app():
    app = Flask(__name__)
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mentorconnect.db')
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    return app

def seed():
    app = create_app()
    with app.app_context():
        db.create_all()

        # Only seed if the database is empty (idempotent)
        if Mentor.query.first() is not None:
            print('Database already has data — skipping seed.')
            return

        # Create mentors
        m1 = Mentor(employee_id='EMP001', name='Dr. Rajesh Kumar', department='Computer Science')
        m1.set_password('mentor123')
        m2 = Mentor(employee_id='EMP002', name='Dr. Priya Sharma', department='Computer Science')
        m2.set_password('mentor123')
        db.session.add_all([m1, m2])
        db.session.flush()

        # Create mentees for mentor 1
        students = [
            ('STU001', 'Aarav Patel',    '9876543210', m1.id),
            ('STU002', 'Sneha Reddy',    '9876543211', m1.id),
            ('STU003', 'Rohan Gupta',    '9876543212', m1.id),
            ('STU004', 'Ananya Singh',   '9876543213', m1.id),
            ('STU005', 'Vikram Joshi',   '9876543214', m2.id),
            ('STU006', 'Meera Nair',     '9876543215', m2.id),
        ]

        mentees = []
        for sid, name, phone, mid in students:
            s = Mentee(student_id=sid, name=name, phone=phone, mentor_id=mid)
            s.set_password('student123')
            mentees.append(s)
        db.session.add_all(mentees)
        db.session.flush()

        # Create academic records (2 semesters for each student)
        import random
        random.seed(42)
        for mentee in mentees:
            for sem in [5, 6]:
                rec = AcademicRecord(
                    mentee_id=mentee.id,
                    semester=sem,
                    gpa=round(random.uniform(7.0, 9.8), 2),
                    apl_attendance=round(random.uniform(65, 98), 1),
                    cd_attendance=round(random.uniform(60, 95), 1),
                    arm_attendance=round(random.uniform(70, 99), 1),
                )
                db.session.add(rec)

        # Create some leave requests
        now = datetime.utcnow()
        leaves = [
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
        ]
        db.session.add_all(leaves)

        # Create some messages
        msgs = [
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
            Message(sender_type='mentee', sender_id=mentees[0].id,
                    receiver_type='mentor', receiver_id=m1.id,
                    subject='Attendance concern',
                    body='Dear Sir,\n\nI noticed my APL attendance is lower than expected. I had medical issues last month. Could you advise on how to improve?\n\nThank you,\nAarav',
                    created_at=now - timedelta(days=5), is_read=True),
            Message(sender_type='mentor', sender_id=m1.id,
                    receiver_type='mentee', receiver_id=mentees[0].id,
                    subject='Re: Attendance concern',
                    body='Dear Aarav,\n\nPlease submit your medical certificates to the admin office. I will speak to the faculty about your situation.\n\nBest,\nDr. Kumar',
                    created_at=now - timedelta(days=4), is_read=True),
        ]
        db.session.add_all(msgs)
        db.session.commit()

        print('Database seeded successfully!')
        print()
        print('Login credentials:')
        print('  Mentor 1:  EMP001 / mentor123')
        print('  Mentor 2:  EMP002 / mentor123')
        print('  Students:  STU001-STU006 / student123')

if __name__ == '__main__':
    seed()
