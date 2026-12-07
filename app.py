from datetime import datetime, timedelta
from functools import wraps
import os

from dotenv import load_dotenv
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from flask_mail import Mail
from werkzeug.security import check_password_hash, generate_password_hash

from models import ActivityLog, Admin, Candidate, PasswordReset, Student, Vote, VotingStatus, db
from routes.superadmin_routes import log_activity, superadmin_bp, sync_vote_counts

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'default-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///voting.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Flask-Mail Config
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('EMAIL_USER')
app.config['MAIL_PASSWORD'] = os.getenv('EMAIL_PASS')

mail = Mail(app)
db.init_app(app)
app.register_blueprint(superadmin_bp)

ALL_POSITIONS = [
    "President",
    "Vice President for Budget & Financial Management",
    "Vice President for Internal & External Affairs",
    "Treasurer",
    "Auditor",
    "Public Information Officer",
    "Student Operation Organizer",
    "IT Representative",
    "CS Representative",
    "IS Representative",
    "GAD Representative",
    "Codex Director",
    "Robotix Director",
    "Netac Director",
    "Graphicos Director",
    "News Code Director",
]

MULTI_SELECT_POSITIONS = {
    "Student Operation Organizer",
    "IT Representative",
    "CS Representative",
    "IS Representative",
}


# ==================== HELPERS ====================

def get_candidates_by_position(as_dicts=False):
    """Return candidates grouped by position in canonical order."""
    grouped = {}
    for position in ALL_POSITIONS:
        candidates = Candidate.query.filter_by(position=position).order_by(Candidate.name.asc()).all()
        if as_dicts:
            grouped[position] = [
                {'id': c.id, 'name': c.name, 'position': c.position}
                for c in candidates
            ]
        else:
            grouped[position] = candidates
    return grouped


def split_full_name(full_name):
    """Split a full name string into (first_name, middle_name, last_name)."""
    parts = [p for p in (full_name or '').strip().split() if p]
    if not parts:
        return ('', '', '')
    if len(parts) == 1:
        return (parts[0], '', parts[0])
    if len(parts) == 2:
        return (parts[0], '', parts[1])
    return (parts[0], ' '.join(parts[1:-1]), parts[-1])


def get_current_student():
    student_id = session.get('student_id')
    if not student_id:
        return None
    return Student.query.get(student_id)


def get_current_admin():
    admin_id = session.get('admin_id')
    if not admin_id:
        return None
    return Admin.query.get(admin_id)


# ==================== AUTH DECORATORS ====================

def student_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        student = get_current_student()
        if not student:
            session.pop('student_id', None)
            flash('Please log in first.', 'danger')
            return redirect(url_for('login'))
        if not student.is_verified:
            session.pop('student_id', None)
            flash('Please verify your email first.', 'warning')
            return redirect(url_for('login', show_login_form='true'))
        return f(*args, **kwargs)
    return decorated_function


def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        admin = get_current_admin()
        if not admin:
            session.pop('admin_id', None)
            flash('Please log in as admin.', 'danger')
            return redirect(url_for('login', show_login_form='true'))
        return f(*args, **kwargs)
    return decorated_function


def superadmin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        admin = get_current_admin()
        if not admin or admin.username != 'superadmin':
            flash('Unauthorized access.', 'danger')
            return redirect(url_for('login', show_login_form='true'))
        return f(*args, **kwargs)
    return decorated_function


# ==================== PUBLIC ROUTES ====================

@app.route('/')
def home():
    return render_template('index.html')


@app.route('/index')
def index():
    return render_template('index.html')


@app.route('/history')
def history():
    return render_template('history.html')


@app.route('/candidates')
def candidates():
    """Display all candidates organized by position."""
    return render_template('candidatedashboard.html', candidates=get_candidates_by_position())


@app.route('/receipt')
@student_login_required
def receipt():
    """Display official server-verified voting receipt for the logged-in student."""
    student = get_current_student()
    votes = Vote.query.filter_by(student_id=student.id).all()
    if not student.has_voted and not votes:
        flash('You have not cast your vote yet.', 'info')
        return redirect(url_for('student_dashboard'))

    grouped_votes = {pos: [] for pos in ALL_POSITIONS}
    for v in votes:
        cand = Candidate.query.get(v.candidate_id)
        if cand and v.position in grouped_votes:
            grouped_votes[v.position].append(cand.name)

    voted_at = votes[0].timestamp if votes else None
    receipt_code = f"CCS-{student.student_id}-{student.id:04d}"
    return render_template(
        'receipt.html',
        student=student,
        recorded_votes=grouped_votes,
        voted_at=voted_at,
        receipt_code=receipt_code,
    )


@app.route('/results')
def public_view_results():
    """Public results page accessible to all users."""
    return render_template(
        'resultdashboard.html',
        results=get_candidates_by_position(),
        total_students=Student.query.count(),
        total_votes=Vote.query.count(),
    )


@app.route('/get_candidates')
def get_candidates():
    all_candidates = Candidate.query.order_by(Candidate.position.asc(), Candidate.name.asc()).all()
    return jsonify([
        {'id': c.id, 'name': c.name, 'position': c.position}
        for c in all_candidates
    ])


@app.route('/voting_status')
def get_voting_status():
    voting_status = VotingStatus.query.first()
    if not voting_status:
        return jsonify({'is_active': False, 'start_time': None, 'end_time': None})
    return jsonify({
        'is_active': voting_status.is_active,
        'start_time': voting_status.start_time.isoformat() if voting_status.start_time else None,
        'end_time': voting_status.end_time.isoformat() if voting_status.end_time else None,
    })


# ==================== AUTHENTICATION & REGISTRATION ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    show_login_form = request.args.get('show_login_form', '').lower() == 'true'

    if request.method == 'POST':
        login_username = (request.form.get('login_username') or '').strip()
        login_password = request.form.get('login_password') or ''

        if login_username and login_password:
            # 1. Check Admin / SuperAdmin login
            admin = Admin.query.filter_by(username=login_username).first()
            if admin and check_password_hash(admin.password, login_password):
                session.clear()
                session['admin_id'] = admin.id
                if admin.username == 'superadmin':
                    return redirect(url_for('superadmin'))
                return redirect(url_for('admin_dashboard'))

            # 2. Check Student login
            student = Student.query.filter_by(username=login_username).first()
            if student and student.password and check_password_hash(student.password, login_password):
                if not student.is_verified:
                    flash('Please verify your email first.', 'warning')
                    return render_template('login.html', show_login_form=True)

                session.clear()
                session['student_id'] = student.id

                if not student.password_changed:
                    return redirect(url_for('change_password'))
                return redirect(url_for('student_dashboard'))

            flash('Invalid username or password.', 'danger')
            return render_template('login.html', show_login_form=True)

        flash('Please enter your username and password.', 'danger')
        return render_template('login.html', show_login_form=True)

    return render_template('login.html', show_login_form=show_login_form)


@app.route('/register_student', methods=['POST'])
def register_student():
    """Register a new student with complete information."""
    try:
        data = request.get_json(silent=True) or {}
        required_fields = [
            'first_name', 'last_name', 'email', 'student_id',
            'program', 'year_level', 'section', 'major',
            'generated_otp', 'username', 'password',
        ]
        if not all((data.get(field) or '').strip() for field in required_fields):
            return jsonify({'success': False, 'message': 'All required fields must be provided.'}), 400

        email = data['email'].strip().lower()
        student_id = data['student_id'].strip()
        username = data['username'].strip()

        if Student.query.filter_by(email=email).first():
            return jsonify({'success': False, 'message': 'Email already registered.'}), 400
        if Student.query.filter_by(student_id=student_id).first():
            return jsonify({'success': False, 'message': 'Student ID already exists.'}), 400
        if Student.query.filter_by(username=username).first() or Admin.query.filter_by(username=username).first():
            return jsonify({'success': False, 'message': 'Username already taken. Please try again.'}), 400

        first_name = data['first_name'].strip()
        middle_name = (data.get('middle_name') or '').strip()
        last_name = data['last_name'].strip()
        full_name = ' '.join(f"{first_name} {middle_name} {last_name}".split())
        plain_password = data['password']

        student = Student(
            first_name=first_name,
            middle_name=middle_name,
            last_name=last_name,
            full_name=full_name,
            student_id=student_id,
            email=email,
            program=data['program'].strip(),
            year_level=data['year_level'].strip(),
            section=data['section'].strip(),
            major=data['major'].strip(),
            username=username,
            password=generate_password_hash(plain_password),
            otp=str(data['generated_otp']).strip(),
            is_verified=False,
            password_changed=False,
        )
        db.session.add(student)
        db.session.commit()

        if not hasattr(app, 'student_passwords'):
            app.student_passwords = {}
        app.student_passwords[email] = plain_password

        return jsonify({'success': True, 'message': 'Student registration initiated successfully.'}), 201
    except Exception as e:
        db.session.rollback()
        print(f"Error in register_student: {e}")
        return jsonify({'success': False, 'message': 'Error during registration. Please try again.'}), 500


@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    if request.method == 'GET':
        email = (request.args.get('email') or '').strip().lower()
        if not email:
            flash('Invalid access.', 'danger')
            return redirect(url_for('login'))
        return render_template('verify_otp.html', email=email)

    try:
        email = (request.form.get('email') or '').strip().lower()
        otp = (request.form.get('otp') or '').strip()

        if not email or not otp:
            return jsonify({'success': False, 'message': 'Email and OTP are required.'}), 400

        student = Student.query.filter_by(email=email).first()
        if not student:
            return jsonify({'success': False, 'message': 'Student not found.'}), 404

        if not student.otp or student.otp != otp:
            return jsonify({'success': False, 'message': 'Invalid OTP. Please try again.'}), 401

        student.is_verified = True
        student.otp = None
        db.session.commit()

        plain_password = ''
        if hasattr(app, 'student_passwords') and email in app.student_passwords:
            plain_password = app.student_passwords.pop(email)

        return jsonify({
            'success': True,
            'message': 'Email verified successfully! You can now login with your credentials.',
            'student_data': {
                'full_name': student.full_name,
                'first_name': student.first_name,
                'email': student.email,
                'username': student.username,
                'password': plain_password,
            },
        }), 200
    except Exception as e:
        db.session.rollback()
        print(f"Error in verify_otp POST: {e}")
        return jsonify({'success': False, 'message': 'Error verifying OTP. Please try again.'}), 500


@app.route('/verify_otp_code', methods=['POST'])
def verify_otp_code():
    """Verify OTP during registration."""
    email = (request.form.get('email') or '').strip().lower()
    verification_code = (request.form.get('verification_code') or '').strip()

    if not email or not verification_code:
        return jsonify({'success': False, 'message': 'Email and verification code required.'}), 400

    try:
        student = Student.query.filter_by(email=email).first()
        if not student:
            return jsonify({'success': False, 'message': 'Student not found.'}), 404

        if not student.otp or student.otp != verification_code:
            return jsonify({'success': False, 'message': 'Invalid verification code.'}), 400

        student.is_verified = True
        student.otp = None
        db.session.commit()

        return jsonify({'success': True, 'message': 'Email verified successfully. You can now login.', 'email': email})
    except Exception as e:
        db.session.rollback()
        print(f"Error in verify_otp_code: {e}")
        return jsonify({'success': False, 'message': 'Error verifying code.'}), 500


@app.route('/change_password', methods=['GET', 'POST'])
@student_login_required
def change_password():
    """Allow student to change their temporary password on first login."""
    student = get_current_student()

    if request.method == 'GET':
        return render_template('changepassword.html', student=student)

    try:
        new_password = request.form.get('new_password') or ''
        confirm_password = request.form.get('confirm_password') or ''

        if not new_password or not confirm_password:
            flash('Please enter both password fields.', 'danger')
            return render_template('changepassword.html', student=student)

        if len(new_password) < 7:
            flash('Password must be at least 7 characters long.', 'danger')
            return render_template('changepassword.html', student=student)

        if new_password != confirm_password:
            flash('Passwords do not match. Please try again.', 'danger')
            return render_template('changepassword.html', student=student)

        student.password = generate_password_hash(new_password)
        student.password_changed = True
        db.session.commit()

        flash('Password updated successfully! You can now access the voting dashboard.', 'success')
        return redirect(url_for('student_dashboard'))
    except Exception as e:
        db.session.rollback()
        flash(f'An error occurred: {e}', 'danger')
        return render_template('changepassword.html', student=student)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


# ==================== FORGOT PASSWORD ====================

@app.route('/send_reset_code', methods=['POST'])
def send_reset_code():
    """Store a time-limited password reset code for a valid student or admin."""
    try:
        email = (request.form.get('email') or '').strip().lower()
        reset_code = (request.form.get('reset_code') or '').strip()

        if not email or not reset_code:
            return jsonify({'success': False, 'message': 'Email and reset code are required'}), 400

        student = Student.query.filter_by(email=email).first()
        admin = Admin.query.filter_by(username=email).first()
        if not student and not admin:
            return jsonify({'success': False, 'message': 'Email not found in our system'}), 404

        PasswordReset.query.filter_by(email=email).delete()
        reset_entry = PasswordReset(
            email=email,
            code=reset_code,
            verified=False,
            expires_at=datetime.utcnow() + timedelta(minutes=10),
        )
        db.session.add(reset_entry)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Reset code sent successfully', 'email': email})
    except Exception as e:
        db.session.rollback()
        print(f"Error sending reset code: {e}")
        return jsonify({'success': False, 'message': 'Error sending reset code'}), 500


@app.route('/verify_reset_code', methods=['POST'])
def verify_reset_code():
    """Verify password reset code before allowing password update."""
    try:
        email = (request.form.get('email') or '').strip().lower()
        reset_code = (request.form.get('reset_code') or '').strip()

        if not email or not reset_code:
            return jsonify({'success': False, 'message': 'Email and reset code are required'}), 400

        reset_entry = (
            PasswordReset.query.filter_by(email=email)
            .order_by(PasswordReset.created_at.desc())
            .first()
        )
        if not reset_entry or reset_entry.expires_at < datetime.utcnow():
            return jsonify({'success': False, 'message': 'Reset code has expired. Please request a new one.'}), 400

        if reset_entry.code != reset_code:
            return jsonify({'success': False, 'message': 'Invalid reset code. Please try again.'}), 400

        reset_entry.verified = True
        db.session.commit()
        return jsonify({'success': True, 'message': 'Reset code verified successfully'})
    except Exception as e:
        db.session.rollback()
        print(f"Error verifying reset code: {e}")
        return jsonify({'success': False, 'message': 'Error verifying reset code'}), 500


@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = (request.form.get('step3_email') or '').strip().lower()
        new_password = request.form.get('new_password') or ''
        confirm_password = request.form.get('confirm_password') or ''

        if not email:
            flash('Email is required.', 'danger')
            return render_template('forgot_password.html')

        reset_entry = (
            PasswordReset.query.filter_by(email=email, verified=True)
            .order_by(PasswordReset.created_at.desc())
            .first()
        )
        if not reset_entry or reset_entry.expires_at < datetime.utcnow():
            flash('Reset session is invalid or expired. Please verify your reset code again.', 'danger')
            return render_template('forgot_password.html')

        if new_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('forgot_password.html')

        if len(new_password) < 8:
            flash('Password must be at least 8 characters long.', 'danger')
            return render_template('forgot_password.html')

        student = Student.query.filter_by(email=email).first()
        admin = Admin.query.filter_by(username=email).first()

        if student:
            student.password = generate_password_hash(new_password)
            student.password_changed = True
            PasswordReset.query.filter_by(email=email).delete()
            db.session.commit()
            flash('Password reset successfully! Please log in with your new password.', 'success')
            return redirect(url_for('login', show_login_form='true'))

        if admin:
            admin.password = generate_password_hash(new_password)
            PasswordReset.query.filter_by(email=email).delete()
            db.session.commit()
            flash('Admin password reset successfully! Please log in with your new password.', 'success')
            return redirect(url_for('login', show_login_form='true'))

        flash('Email not found in our system.', 'danger')
        return render_template('forgot_password.html')

    return render_template('forgot_password.html')


# ==================== STUDENT VOTING ====================

@app.route('/student_dashboard')
@student_login_required
def student_dashboard():
    student = get_current_student()
    if not student.password_changed:
        return redirect(url_for('change_password'))

    voting_status = VotingStatus.query.first()
    is_voting_active = voting_status.is_active if voting_status else False

    return render_template(
        'student_dashboard.html',
        student=student,
        positions=ALL_POSITIONS,
        candidates=get_candidates_by_position(as_dicts=True),
        is_voting_active=is_voting_active,
    )


@app.route('/submit_vote', methods=['POST'])
@student_login_required
def submit_vote():
    student = get_current_student()
    if not student.password_changed:
        return jsonify({'success': False, 'message': 'Please change your temporary password first.'}), 403

    voting_status = VotingStatus.query.first()
    if not voting_status or not voting_status.is_active:
        return jsonify({'success': False, 'message': 'Voting is not currently active.'}), 400

    if student.has_voted or Vote.query.filter_by(student_id=student.id).first():
        return jsonify({'success': False, 'message': 'You have already voted.'}), 400

    try:
        votes_to_add = []
        for position, candidate_ids in request.form.lists():
            if position == 'csrf_token':
                continue
            if position not in ALL_POSITIONS:
                return jsonify({'success': False, 'message': f'Invalid position: {position}'}), 400

            max_allowed = 2 if position in MULTI_SELECT_POSITIONS else 1
            unique_ids = []
            for raw_id in candidate_ids:
                if not raw_id:
                    continue
                try:
                    cid = int(raw_id)
                except ValueError:
                    return jsonify({'success': False, 'message': 'Invalid candidate selection.'}), 400
                if cid in unique_ids:
                    return jsonify({'success': False, 'message': f'Duplicate candidate selected for {position}.'}), 400
                unique_ids.append(cid)

            if len(unique_ids) > max_allowed:
                return jsonify({
                    'success': False,
                    'message': f'You can select at most {max_allowed} candidate(s) for {position}.',
                }), 400

            for cid in unique_ids:
                candidate = Candidate.query.get(cid)
                if not candidate or candidate.position != position:
                    return jsonify({'success': False, 'message': f'Invalid candidate for {position}.'}), 400
                votes_to_add.append((candidate, position))

        if not votes_to_add:
            return jsonify({'success': False, 'message': 'Please select at least one candidate before submitting.'}), 400

        for candidate, position in votes_to_add:
            db.session.add(Vote(student_id=student.id, candidate_id=candidate.id, position=position))
            candidate.votes_count = (candidate.votes_count or 0) + 1

        student.has_voted = True
        db.session.commit()
        return jsonify({
            'success': True,
            'message': 'Your vote has been recorded successfully!',
            'redirect_url': url_for('receipt'),
        })
    except Exception as e:
        db.session.rollback()
        print(f"Error in submit_vote: {e}")
        return jsonify({'success': False, 'message': 'Error recording your vote.'}), 500


# ==================== ADMIN & SUPERADMIN ROUTES ====================

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        password = request.form.get('password') or ''

        if not username or not password:
            flash('Please enter both username and password', 'danger')
            return redirect(url_for('login', show_login_form='true'))

        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password, password):
            session.clear()
            session['admin_id'] = admin.id
            if admin.username == 'superadmin':
                return redirect(url_for('superadmin'))
            return redirect(url_for('admin_dashboard'))

        flash('Invalid admin credentials', 'danger')
        return redirect(url_for('login', show_login_form='true'))

    return redirect(url_for('login', show_login_form='true'))


@app.route('/superadmin')
@superadmin_login_required
def superadmin():
    return render_template('SUPERADMIN/superadmin.html')


@app.route('/admin/dashboard')
@admin_login_required
def admin_dashboard():
    total_students = Student.query.count()
    verified_students = Student.query.filter_by(is_verified=True).count()
    total_votes = Vote.query.count()

    year_levels = ['1st Year', '2nd Year', '3rd Year', '4th Year']
    year_distribution = {
        year: Student.query.filter_by(year_level=year).count()
        for year in year_levels
    }

    voting_status = VotingStatus.query.first()
    return render_template(
        'admin_dashboard.html',
        total_students=total_students,
        verified_students=verified_students,
        total_votes=total_votes,
        year_distribution=year_distribution,
        is_voting_active=bool(voting_status and voting_status.is_active),
    )


@app.route('/admin/manage_students')
@admin_login_required
def manage_students():
    students = Student.query.order_by(Student.id.desc()).all()
    return render_template('manage_students.html', students=students)


@app.route('/admin/students/add', methods=['POST'])
@admin_login_required
def add_student():
    """Add a student from the admin Manage Students modal."""
    student_id = (request.form.get('student_id') or '').strip()
    full_name = (request.form.get('full_name') or '').strip()
    email = (request.form.get('email') or '').strip().lower()

    if not student_id or not full_name or not email:
        flash('Student ID, Full Name, and Email are required.', 'danger')
        return redirect(url_for('manage_students'))

    if Student.query.filter_by(student_id=student_id).first():
        flash('A student with that Student ID already exists.', 'danger')
        return redirect(url_for('manage_students'))

    if Student.query.filter_by(email=email).first():
        flash('A student with that Email already exists.', 'danger')
        return redirect(url_for('manage_students'))

    first_name, middle_name, last_name = split_full_name(full_name)
    program = (request.form.get('program') or 'BSIT').strip()
    year_level = (request.form.get('year_level') or '1st Year').strip()
    section = (request.form.get('section') or 'A').strip()
    major = (request.form.get('major') or 'None').strip()
    username = (request.form.get('username') or student_id).strip()
    temp_password = request.form.get('password') or student_id

    try:
        student = Student(
            student_id=student_id,
            first_name=first_name,
            middle_name=middle_name,
            last_name=last_name,
            full_name=' '.join(full_name.split()),
            email=email,
            program=program,
            year_level=year_level,
            section=section,
            major=major,
            username=username,
            password=generate_password_hash(temp_password),
            is_verified=True,
            password_changed=False,
        )
        db.session.add(student)
        db.session.commit()
        log_activity('ADD_STUDENT', f"Added student: {student.full_name} ({student.student_id})")
        flash(f'Student added successfully! Default username/password: {username}', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"Error adding student: {e}")
        flash('Error adding student.', 'danger')

    return redirect(url_for('manage_students'))


@app.route('/admin/delete_student/<int:student_id>', methods=['POST'])
@admin_login_required
def delete_student(student_id):
    """Delete a student and resync candidate vote counts."""
    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404

        student_name = student.full_name
        db.session.delete(student)
        db.session.flush()
        sync_vote_counts()
        db.session.commit()

        log_activity('DELETE_STUDENT', f"Deleted student: {student_name}")
        return jsonify({'success': True, 'message': 'Student deleted successfully'})
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting student: {e}")
        return jsonify({'success': False, 'message': f'Error deleting student: {e}'}), 500


@app.route('/admin/manage_candidates', methods=['GET', 'POST'])
@admin_login_required
def manage_candidates():
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        position = (request.form.get('position') or '').strip()

        if not name or not position:
            flash('Name and position are required', 'danger')
        elif position not in ALL_POSITIONS:
            flash('Invalid position selected', 'danger')
        else:
            try:
                candidate = Candidate(name=name, position=position, votes_count=0)
                db.session.add(candidate)
                db.session.commit()
                log_activity('CREATE_CANDIDATE', f"Added candidate: {name} ({position})")
                flash('Candidate added successfully!', 'success')
            except Exception as e:
                db.session.rollback()
                print(f"Error adding candidate: {e}")
                flash('Error adding candidate', 'danger')

        return redirect(url_for('manage_candidates'))

    all_candidates = Candidate.query.order_by(Candidate.position.asc(), Candidate.name.asc()).all()
    return render_template('manage_candidates.html', candidates=all_candidates, positions=ALL_POSITIONS)


@app.route('/admin/edit_candidate', methods=['POST'])
@admin_login_required
def edit_candidate():
    """Edit candidate name and position."""
    try:
        data = request.get_json(silent=True) or {}
        candidate_id = data.get('candidate_id')
        name = (data.get('name') or '').strip()
        position = (data.get('position') or '').strip()

        if not candidate_id or not name or not position:
            return jsonify({'success': False, 'message': 'All fields are required'}), 400
        if position not in ALL_POSITIONS:
            return jsonify({'success': False, 'message': 'Invalid position selected'}), 400

        candidate = Candidate.query.get(int(candidate_id))
        if not candidate:
            return jsonify({'success': False, 'message': 'Candidate not found'}), 404

        candidate.name = name
        candidate.position = position
        db.session.commit()

        log_activity('EDIT_CANDIDATE', f"Updated candidate #{candidate.id}: {name} ({position})")
        return jsonify({'success': True, 'message': 'Candidate updated successfully'})
    except Exception as e:
        db.session.rollback()
        print(f"Error in edit_candidate: {e}")
        return jsonify({'success': False, 'message': 'Error updating candidate'}), 500


@app.route('/admin/delete_candidate/<int:candidate_id>', methods=['POST', 'DELETE'])
@admin_login_required
def delete_candidate(candidate_id):
    """Delete a candidate and their votes."""
    try:
        candidate = Candidate.query.get(candidate_id)
        if not candidate:
            return jsonify({'success': False, 'message': 'Candidate not found'}), 404

        name = candidate.name
        db.session.delete(candidate)
        db.session.commit()

        log_activity('DELETE_CANDIDATE', f"Deleted candidate: {name}")
        return jsonify({'success': True, 'message': 'Candidate deleted successfully'})
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting candidate: {e}")
        return jsonify({'success': False, 'message': 'Error deleting candidate'}), 500


@app.route('/admin/results')
@admin_login_required
def view_results():
    return render_template(
        'resultdashboard.html',
        results=get_candidates_by_position(),
        total_students=Student.query.count(),
        total_votes=Vote.query.count(),
    )


@app.route('/start_voting', methods=['POST'])
@admin_login_required
def start_voting():
    try:
        voting_status = VotingStatus.query.first()
        if not voting_status:
            voting_status = VotingStatus()
            db.session.add(voting_status)

        if voting_status.is_active:
            return jsonify({'success': False, 'message': 'Voting is already in progress'})

        voting_status.is_active = True
        voting_status.start_time = datetime.now()
        voting_status.end_time = None
        db.session.commit()

        log_activity('START_VOTING', 'Election voting started')
        return jsonify({'success': True, 'message': 'Voting has started'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@app.route('/stop_voting', methods=['POST'])
@admin_login_required
def stop_voting():
    try:
        voting_status = VotingStatus.query.first()
        if not voting_status or not voting_status.is_active:
            return jsonify({'success': False, 'message': 'No active voting session found'})

        voting_status.is_active = False
        voting_status.end_time = datetime.now()
        db.session.commit()

        log_activity('STOP_VOTING', 'Election voting stopped')
        return jsonify({'success': True, 'message': 'Voting has been stopped'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# ==================== INITIALIZATION ====================

def initialize_database():
    """Create tables and ensure default admin/superadmin accounts exist."""
    db.create_all()
    if not Admin.query.filter_by(username='admin').first():
        db.session.add(Admin(
            username='admin',
            password=generate_password_hash('admin123'),
        ))
    if not Admin.query.filter_by(username='superadmin').first():
        db.session.add(Admin(
            username='superadmin',
            password=generate_password_hash('superadmin123'),
        ))
    if not VotingStatus.query.first():
        db.session.add(VotingStatus(is_active=False))
    sync_vote_counts()
    db.session.commit()


if __name__ == '__main__':
    with app.app_context():
        initialize_database()
    app.run(debug=True)
