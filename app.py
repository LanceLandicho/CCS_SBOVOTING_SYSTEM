from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
import random, os
from models import db, Student, Admin, Candidate, Vote, VotingStatus
from functools import wraps
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'default-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///voting.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Flask-Mail Config
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('EMAIL_USER')
app.config['MAIL_PASSWORD'] = os.getenv('EMAIL_PASS')

mail = Mail(app)
db.init_app(app)

# Decorator for requiring student login
def student_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'student_id' not in session:
            flash('Please log in first.', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Decorator for requiring admin login
def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_id' not in session:
            flash('Please log in as admin.', 'danger')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)   
    return decorated_function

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
    """Display all candidates organized by position"""
    all_positions = [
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
        "News Code Director"
    ]
    
    candidates = {}
    for position in all_positions:
        candidates[position] = Candidate.query.filter_by(position=position).all()
    
    return render_template('candidatedashboard.html', candidates=candidates)

@app.route('/receipt')
def receipt():
    """Display voting receipt page"""
    return render_template('receipt.html')




@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Debug: Print all form data
        print(f"DEBUG: Form data received: {request.form}")
        
        # Check if this is username/password login from combined form
        login_username = request.form.get('login_username')
        login_password = request.form.get('login_password')
        
        print(f"DEBUG: login_username={login_username}, login_password={'***' if login_password else None}")
        
        if login_username and login_password:
            # First check if it's an admin login
            admin = Admin.query.filter_by(username=login_username).first()
            if admin and check_password_hash(admin.password, login_password):
                session['admin_id'] = admin.id
                # Check if this is superadmin
                if admin.username == 'superadmin':
                    return redirect(url_for('superadmin'))
                return redirect(url_for('admin_dashboard'))
            
            # Then check if it's a student login
            student = Student.query.filter_by(username=login_username).first()
            if student and check_password_hash(student.password, login_password):
                # Check if student is verified
                if not student.is_verified:
                    flash('Please verify your email first.', 'warning')
                    return render_template('login.html', show_login_form=True)
                
                session['student_id'] = student.id
                
                # Check if student needs to change password on first login
                if not student.password_changed:
                    return redirect(url_for('change_password'))
                
                return redirect(url_for('student_dashboard'))
            else:
                flash('Invalid username or password.', 'danger')
                return render_template('login.html', show_login_form=True)
        
        # Otherwise, it's registration/email verification
        full_name = request.form.get('full_name')
        student_id = request.form.get('student_id')
        email = request.form.get('email')
        verification_code = request.form.get('verification_code')
        
        if not full_name or not student_id or not email:
            flash('Please fill in all registration fields.', 'danger')
            return render_template('login.html')
        
        student = Student.query.filter_by(student_id=student_id, email=email).first()
        
        if not student:
            # Create new student if not exists
            student = Student(
                full_name=full_name,
                student_id=student_id,
                email=email
            )
            db.session.add(student)
            try:
                db.session.commit()
            except:
                db.session.rollback()
                flash('Error registering student. Email or Student ID may already be in use.', 'danger')
                return render_template('login.html')
        
        # Update full name if it's different
        if student.full_name != full_name:
            student.full_name = full_name
            db.session.commit()
        
        # Check verification code if provided
        if verification_code:
            if student.otp == verification_code:
                student.is_verified = True
                student.otp = None
                db.session.commit()
                # Switch to login form in frontend
                return render_template('login.html', show_login_form=True, email=email)
            else:
                flash('Invalid verification code', 'danger')
                return render_template('login.html')
        
        # If student is already verified, they can proceed to login
        if student.is_verified:
            # Render form with login section visible
            return render_template('login.html', show_login_form=True, email=email)
            
    return render_template('login.html')

@app.route('/send_otp', methods=['POST'])
def send_otp():
    email = request.form.get('email')
    full_name = request.form.get('full_name')
    student_id = request.form.get('student_id')
    generated_otp = request.form.get('generated_otp')
    username = request.form.get('username')
    password = request.form.get('password')
    
    if not all([email, full_name, student_id, generated_otp, username, password]):
        return jsonify({'success': False, 'message': 'All fields are required.'}), 400
    
    try:
        # Find student or create new one
        student = Student.query.filter_by(email=email, student_id=student_id).first()
        if not student:
            # Create new student if doesn't exist
            student = Student(
                full_name=full_name,
                student_id=student_id,
                email=email
            )
            db.session.add(student)
            db.session.flush()
        
        # Update full name if different
        if student.full_name != full_name:
            student.full_name = full_name
        
        # Save the OTP generated by EmailJS
        student.otp = generated_otp
        
        # Save username and hashed password for login
        student.username = username
        student.password = generate_password_hash(password)
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Credentials saved successfully'})
    except Exception as e:
        db.session.rollback()
        print(f"Error in send_otp: {str(e)}")
        return jsonify({'success': False, 'message': 'Error processing credentials. Please try again.'}), 500

@app.route('/register_student', methods=['POST'])
def register_student():
    """Register a new student with complete information"""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['first_name', 'last_name', 'email', 'student_id', 'program', 'year_level', 'section', 'major', 'generated_otp', 'username', 'password']
        if not all(field in data for field in required_fields):
            return jsonify({'success': False, 'message': 'All required fields must be provided.'}), 400
        
        # Check if student already exists
        existing_student = Student.query.filter_by(email=data['email']).first()
        if existing_student:
            return jsonify({'success': False, 'message': 'Email already registered.'}), 400
        
        existing_id = Student.query.filter_by(student_id=data['student_id']).first()
        if existing_id:
            return jsonify({'success': False, 'message': 'Student ID already exists.'}), 400
        
        # Create full name
        middle_name = data.get('middle_name', '')
        full_name = f"{data['first_name']} {middle_name} {data['last_name']}".strip()
        full_name = ' '.join(full_name.split())  # Remove extra spaces
        
        # Store plain password before hashing
        plain_password = data['password']
        
        # Create new student
        student = Student(
            first_name=data['first_name'],
            middle_name=middle_name,
            last_name=data['last_name'],
            full_name=full_name,
            student_id=data['student_id'],
            email=data['email'],
            program=data['program'],
            year_level=data['year_level'],
            section=data['section'],
            major=data['major'],
            username=data['username'],
            password=generate_password_hash(data['password']),
            otp=data['generated_otp'],
            is_verified=False
        )
        
        db.session.add(student)
        db.session.commit()
        
        # Store plain password temporarily for email sending
        if not hasattr(app, 'student_passwords'):
            app.student_passwords = {}
        app.student_passwords[data['email']] = plain_password
        
        return jsonify({'success': True, 'message': 'Student registration initiated successfully.'}), 201
    
    except Exception as e:
        db.session.rollback()
        print(f"Error in register_student: {str(e)}")
        return jsonify({'success': False, 'message': 'Error during registration. Please try again.'}), 500

@app.route('/verify_otp_code', methods=['POST'])
def verify_otp_code():
    """Verify OTP during registration"""
    email = request.form.get('email')
    verification_code = request.form.get('verification_code')
    
    if not email or not verification_code:
        return jsonify({'success': False, 'message': 'Email and verification code required.'}), 400
    
    try:
        student = Student.query.filter_by(email=email).first()
        
        if not student:
            return jsonify({'success': False, 'message': 'Student not found.'}), 404
        
        # Check if OTP matches
        if student.otp != verification_code:
            return jsonify({'success': False, 'message': 'Invalid verification code.'}), 400
        
        # Mark student as verified
        student.is_verified = True
        student.otp = None  # Clear the OTP after verification
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Email verified successfully. You can now login.', 'email': email})
    
    except Exception as e:
        db.session.rollback()
        print(f"Error in verify_otp_code: {str(e)}")
        return jsonify({'success': False, 'message': 'Error verifying code.'}), 500

@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    # Handle GET request - display OTP verification form
    if request.method == 'GET':
        email = request.args.get('email')
        if not email:
            flash('Invalid access.', 'danger')
            return redirect(url_for('login'))
        return render_template('verify_otp.html', email=email)
    
    # Handle POST request - verify OTP code
    try:
        email = request.form.get('email')
        otp = request.form.get('otp')
        
        if not email or not otp:
            return jsonify({'success': False, 'message': 'Email and OTP are required.'}), 400
        
        student = Student.query.filter_by(email=email).first()
        if not student:
            return jsonify({'success': False, 'message': 'Student not found.'}), 404
        
        if student.otp != otp:
            return jsonify({'success': False, 'message': 'Invalid OTP. Please try again.'}), 401
        
        # OTP is valid, mark student as verified
        student.is_verified = True
        student.otp = None  # Clear OTP after verification
        db.session.commit()
        
        # Retrieve plain password from temporary storage
        plain_password = ''
        if hasattr(app, 'student_passwords') and email in app.student_passwords:
            plain_password = app.student_passwords[email]
            # Remove after use
            del app.student_passwords[email]
        
        # Return success with student data for email sending
        return jsonify({
            'success': True,
            'message': 'Email verified successfully! You can now login with your credentials.',
            'student_data': {
                'full_name': student.full_name,
                'first_name': student.first_name,
                'email': student.email,
                'username': student.username,
                'password': plain_password
            }
        }), 200
    
    except Exception as e:
        print(f"Error in verify_otp POST: {str(e)}")
        return jsonify({'success': False, 'message': 'Error verifying OTP. Please try again.'}), 500

@app.route('/verification')
def verification_page():
    email = request.args.get('email')
    if not email:
        flash('Invalid access.', 'danger')
        return redirect(url_for('login'))
    
    # Mark student as verified when they reach this page
    student = Student.query.filter_by(email=email).first()
    if student:
        student.is_verified = True
        student.otp = None  # Clear OTP after verification
        db.session.commit()
    
    return render_template('verification.hmtl', email=email)

@app.route('/verification/login', methods=['POST'])
def verification_login():
    email = request.form.get('email')
    username = request.form.get('username')
    password = request.form.get('password')
    
    # Find student by email
    student = Student.query.filter_by(email=email).first()
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('login'))
    
    # Update student with username and password if provided
    if username and password:
        student.username = username
        student.password = generate_password_hash(password)
        db.session.commit()
    
    # Set session and redirect to dashboard
    session['student_id'] = student.id
    return redirect(url_for('student_dashboard'))

@app.route('/change_password', methods=['GET', 'POST'])
@student_login_required
def change_password():
    """Allow student to change their temporary password on first login"""
    student = Student.query.get(session['student_id'])
    
    if request.method == 'GET':
        # Display change password form
        return render_template('changepassword.html', student=student)
    
    # Handle POST request - update password
    try:
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Validate inputs
        if not new_password or not confirm_password:
            flash('Please enter both password fields.', 'danger')
            return render_template('changepassword.html', student=student)
        
        # Check minimum length
        if len(new_password) < 7:
            flash('Password must be at least 7 characters long.', 'danger')
            return render_template('changepassword.html', student=student)
        
        # Check if passwords match
        if new_password != confirm_password:
            flash('Passwords do not match. Please try again.', 'danger')
            return render_template('changepassword.html', student=student)
        
        # Update student password
        student.password = generate_password_hash(new_password)
        student.password_changed = True
        db.session.commit()
        
        flash('Password updated successfully! You can now access the voting dashboard.', 'success')
        return redirect(url_for('student_dashboard'))
    
    except Exception as e:
        db.session.rollback()
        flash(f'An error occurred: {str(e)}', 'danger')
        return render_template('changepassword.html', student=student)

@app.route('/student_dashboard')
@student_login_required
def student_dashboard():
    student = Student.query.get(session['student_id'])
    
    # Get all possible positions (including those without candidates)
    all_positions = [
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
        "News Code Director"
    ]
    
    # Get candidates grouped by position
    candidates_by_position = {}
    for position in all_positions:
        candidates = Candidate.query.filter_by(position=position).all()
        candidates_by_position[position] = [
            {'id': c.id, 'name': c.name, 'position': c.position} 
            for c in candidates
        ]
    
    # Get voting status
    voting_status = VotingStatus.query.first()
    is_voting_active = voting_status.is_active if voting_status else False
        
    return render_template('student_dashboard.html', 
                         student=student,
                         positions=all_positions,
                         candidates=candidates_by_position,
                         is_voting_active=is_voting_active)

@app.route('/submit_vote', methods=['POST'])
@student_login_required
def submit_vote():
    # Check if voting is active
    voting_status = VotingStatus.query.first()
    if not voting_status or not voting_status.is_active:
        return jsonify({'success': False, 'message': 'Voting is not currently active'})

    student = Student.query.get(session['student_id'])
    if student.has_voted:
        return jsonify({'success': False, 'message': 'You have already voted'})
    
    try:
        for position, candidate_id in request.form.items():
            if position != 'csrf_token':  # Skip CSRF token
                vote = Vote(
                    student_id=student.id,
                    candidate_id=int(candidate_id),
                    position=position
                )
                candidate = Candidate.query.get(int(candidate_id))
                candidate.votes_count += 1
                db.session.add(vote)
        
        student.has_voted = True
        db.session.commit()
        return jsonify({'success': True, 'message': 'Your vote has been recorded successfully!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Error recording your vote'})

# Admin routes
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('Please enter both username and password', 'danger')
            return redirect(url_for('login'))
        
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password, password):
            session['admin_id'] = admin.id
            # Check if this is superadmin
            if admin.username == 'superadmin':
                return redirect(url_for('superadmin'))
            return redirect(url_for('admin_dashboard'))
        
        flash('Invalid admin credentials', 'danger')
        return redirect(url_for('login', show_login_form=True))
    
    return redirect(url_for('login'))

@app.route('/superadmin')
@admin_login_required
def superadmin():
    # Verify this is the superadmin user
    admin = Admin.query.get(session.get('admin_id'))
    if not admin or admin.username != 'superadmin':
        flash('Unauthorized access', 'danger')
        return redirect(url_for('admin_login'))
    return render_template('SUPERADMIN/superadmin.html')

@app.route('/admin/dashboard')
@admin_login_required
def admin_dashboard():
    total_students = Student.query.count()
    verified_students = Student.query.filter_by(is_verified=True).count()
    total_votes = Vote.query.count()
    
    # Get student distribution by year level
    year_levels = ['1st Year', '2nd Year', '3rd Year', '4th Year']
    year_distribution = {}
    for year in year_levels:
        count = Student.query.filter_by(year_level=year).count()
        year_distribution[year] = count
    
    return render_template('admin_dashboard.html',
                         total_students=total_students,
                         verified_students=verified_students,
                         total_votes=total_votes,
                         year_distribution=year_distribution)

@app.route('/admin/manage_students')
@admin_login_required
def manage_students():
    students = Student.query.all()
    return render_template('manage_students.html', students=students)

@app.route('/admin/delete_student/<int:student_id>', methods=['POST'])
@admin_login_required
def delete_student(student_id):
    """Delete a student from the database"""
    try:
        student = Student.query.get(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404
        
        # Delete any votes associated with this student
        Vote.query.filter_by(student_id=student_id).delete()
        
        # Delete the student
        db.session.delete(student)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Student deleted successfully'})
    except Exception as e:
        db.session.rollback()
        print(f"Error deleting student: {str(e)}")
        return jsonify({'success': False, 'message': f'Error deleting student: {str(e)}'}), 500

@app.route('/admin/manage_candidates', methods=['GET', 'POST'])
@admin_login_required
def manage_candidates():
    if request.method == 'POST':
        name = request.form.get('name')
        position = request.form.get('position')
        
        if name and position:
            try:
                candidate = Candidate(name=name, position=position)
                db.session.add(candidate)
                db.session.commit()
                flash('Candidate added successfully!', 'success')
            except Exception as e:
                db.session.rollback()
                flash('Error adding candidate', 'danger')
        else:
            flash('Name and position are required', 'danger')
        
        return redirect(url_for('manage_candidates'))
    
    candidates = Candidate.query.order_by(Candidate.position).all()
    positions = [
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
        "News Code Director"
    ]
    return render_template('manage_candidates.html', candidates=candidates, positions=positions)

@app.route('/admin/edit_candidate', methods=['POST'])
@admin_login_required
def edit_candidate():
    """Edit candidate name and position"""
    try:
        data = request.get_json()
        candidate_id = data.get('candidate_id')
        name = data.get('name')
        position = data.get('position')
        
        if not candidate_id or not name or not position:
            return jsonify({'success': False, 'message': 'All fields are required'}), 400
        
        candidate = Candidate.query.get(int(candidate_id))
        if not candidate:
            return jsonify({'success': False, 'message': 'Candidate not found'}), 404
        
        candidate.name = name
        candidate.position = position
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Candidate updated successfully'})
    
    except Exception as e:
        db.session.rollback()
        print(f"Error in edit_candidate: {str(e)}")
        return jsonify({'success': False, 'message': 'Error updating candidate'}), 500

@app.route('/admin/results')
@admin_login_required
def view_results():
    all_positions = [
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
        "News Code Director"
    ]
    
    results = {}
    for position in all_positions:
        candidates = Candidate.query.filter_by(position=position).all()
        results[position] = candidates
    
    total_students = Student.query.count()
    total_votes = Vote.query.count()
        
    return render_template('resultdashboard.html', 
                         results=results,
                         total_students=total_students,
                         total_votes=total_votes)

@app.route('/results')
def public_view_results():
    """Public results page accessible to all users (students can view without login)"""
    all_positions = [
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
        "News Code Director"
    ]
    
    results = {}
    for position in all_positions:
        candidates = Candidate.query.filter_by(position=position).all()
        results[position] = candidates
    
    total_students = Student.query.count()
    total_votes = Vote.query.count()
        
    return render_template('resultdashboard.html', 
                         results=results,
                         total_students=total_students,
                         total_votes=total_votes)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/start_voting', methods=['POST'])
@admin_login_required
def start_voting():
    try:
        # Get or create voting status
        voting_status = VotingStatus.query.first()
        if not voting_status:
            voting_status = VotingStatus()
            db.session.add(voting_status)
        
        # Only start if not already started
        if voting_status.is_active:
            return jsonify({'success': False, 'message': 'Voting is already in progress'})
        
        voting_status.is_active = True
        voting_status.start_time = datetime.now()
        voting_status.end_time = None
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Voting has started'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/stop_voting', methods=['POST'])
@admin_login_required
def stop_voting():
    try:
        # Get voting status
        voting_status = VotingStatus.query.first()
        if not voting_status or not voting_status.is_active:
            return jsonify({'success': False, 'message': 'No active voting session found'})
        
        voting_status.is_active = False
        voting_status.end_time = datetime.now()
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Voting has been stopped'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)})

@app.route('/voting_status')
def get_voting_status():
    voting_status = VotingStatus.query.first()
    if not voting_status:
        return jsonify({
            'is_active': False,
            'start_time': None,
            'end_time': None
        })
    
    return jsonify({
        'is_active': voting_status.is_active,
        'start_time': voting_status.start_time.isoformat() if voting_status.start_time else None,
        'end_time': voting_status.end_time.isoformat() if voting_status.end_time else None
    })

@app.route('/get_candidates')
def get_candidates():
    candidates = Candidate.query.all()
    return jsonify([{
        'id': c.id,
        'name': c.name,
        'position': c.position
    } for c in candidates])

# Forgot Password Routes
# Store reset codes temporarily (in production, use a database or cache)
reset_codes = {}

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('step3_email')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        if new_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('forgot_password.html')
        
        if len(new_password) < 8:
            flash('Password must be at least 8 characters long.', 'danger')
            return render_template('forgot_password.html')
        
        # Find student or admin by email
        student = Student.query.filter_by(email=email).first()
        admin = Admin.query.filter_by(username=email).first()
        
        if student:
            student.password = generate_password_hash(new_password)
            db.session.commit()
            flash('Password reset successfully! Please log in with your new password.', 'success')
            return redirect(url_for('login', show_login_form=True))
        elif admin:
            admin.password = generate_password_hash(new_password)
            db.session.commit()
            flash('Admin password reset successfully! Please log in with your new password.', 'success')
            return redirect(url_for('login', show_login_form=True))
        else:
            flash('Email not found in our system.', 'danger')
            return render_template('forgot_password.html')
    
    return render_template('forgot_password.html')

@app.route('/send_reset_code', methods=['POST'])
def send_reset_code():
    """Send password reset code to user email"""
    try:
        email = request.form.get('email')
        reset_code = request.form.get('reset_code')
        
        if not email:
            return jsonify({'success': False, 'message': 'Email is required'}), 400
        
        # Check if email exists in Student or Admin table
        student = Student.query.filter_by(email=email).first()
        admin = Admin.query.filter_by(username=email).first()
        
        if not student and not admin:
            return jsonify({'success': False, 'message': 'Email not found in our system'}), 404
        
        # Store reset code temporarily (expires after 10 minutes in production)
        reset_codes[email] = reset_code
        
        # In a real application, you would send this via email
        # For now, we're storing it server-side and EmailJS will handle the email sending
        print(f"Reset code for {email}: {reset_code}")
        
        return jsonify({
            'success': True, 
            'message': 'Reset code sent successfully',
            'email': email
        })
    
    except Exception as e:
        print(f"Error sending reset code: {str(e)}")
        return jsonify({'success': False, 'message': 'Error sending reset code'}), 500

@app.route('/verify_reset_code', methods=['POST'])
def verify_reset_code():
    """Verify password reset code"""
    try:
        email = request.form.get('email')
        reset_code = request.form.get('reset_code')
        
        if not email or not reset_code:
            return jsonify({'success': False, 'message': 'Email and reset code are required'}), 400
        
        # Check if reset code matches
        stored_code = reset_codes.get(email)
        
        if stored_code and stored_code == reset_code:
            return jsonify({
                'success': True,
                'message': 'Reset code verified successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Invalid reset code. Please try again.'
            }), 400
    
    except Exception as e:
        print(f"Error verifying reset code: {str(e)}")
        return jsonify({'success': False, 'message': 'Error verifying reset code'}), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create default admin if none exists
        if not Admin.query.first():
            admin = Admin(
                username='admin',
                password=generate_password_hash('admin123')
            )
            db.session.add(admin)
            db.session.commit()
    app.run(debug=True)