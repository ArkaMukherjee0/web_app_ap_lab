"""Launch MentorConnect locally (single server on port 5000).

Seeds the database on first run, then starts the unified Flask app.
"""
import subprocess
import sys
import os

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    python = sys.executable

    # Seed the database (idempotent — skips if data already exists)
    print('=== Seeding database ===')
    subprocess.run([python, os.path.join(base_dir, 'seed_db.py')], check=True)
    print()

    print('=== Starting MentorConnect on http://localhost:5000 ===')
    print()
    print('  Landing page:   http://localhost:5000')
    print('  Mentor Portal:  http://localhost:5000/mentor  (EMP001 / mentor123)')
    print('  Mentee Portal:  http://localhost:5000/mentee  (STU001 / student123)')
    print()

    subprocess.run([python, os.path.join(base_dir, 'app.py')], cwd=base_dir)

if __name__ == '__main__':
    main()
