# app.py Integration Example

# This is an example of how to integrate the SuperAdmin routes into your main Flask app.py

"""
Example Flask Application with SuperAdmin Dashboard Integration
"""

from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
from datetime import datetime, timedelta
import os

# Import models
from models import db, Student, Admin, Candidate, Vote, VotingStatus, ActivityLog

# Import blueprints
from routes.superadmin_routes import superadmin_bp  # NEW: Import SuperAdmin Blueprint

# Initialize Flask app
app = Flask(__name__)

# Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///voting.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')

# Initialize Database
db.init_app(app)

# Register Blueprints
# =================
app.register_blueprint(superadmin_bp)  # NEW: Register SuperAdmin routes

# Your existing routes...
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/admin')
def admin():
    # Check if user is logged in as admin
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin_dashboard.html')

@app.route('/student_dashboard')
def student_dashboard():
    # Check if user is logged in as student
    if 'student_id' not in session:
        return redirect(url_for('student_login'))
    return render_template('student_dashboard.html')

@app.route('/results')
def results():
    return render_template('results.html')

@app.route('/superadmin')
def superadmin():
    """SuperAdmin Dashboard Route"""
    # IMPORTANT: Add your own authentication check here
    # Example:
    # if 'superadmin_id' not in session:
    #     return redirect(url_for('superadmin_login'))
    
    return render_template('SUPERADMIN/superadmin.html')

# Error Handlers
@app.errorhandler(404)
def page_not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def server_error(error):
    return render_template('500.html'), 500

# Database initialization
@app.before_first_request
def create_tables():
    """Create all database tables"""
    with app.app_context():
        db.create_all()

# Context processor for template globals
@app.context_processor
def inject_user():
    """Make user info available to all templates"""
    user = None
    user_type = None
    
    if 'student_id' in session:
        user = Student.query.get(session['student_id'])
        user_type = 'student'
    elif 'admin_id' in session:
        user = Admin.query.get(session['admin_id'])
        user_type = 'admin'
    
    return {
        'current_user': user,
        'user_type': user_type
    }

# API Routes for SuperAdmin Stats (optional helper)
@app.route('/api/superadmin/dashboard-quick-stats')
def superadmin_quick_stats():
    """Quick stats for SuperAdmin dashboard header"""
    if 'superadmin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        stats = {
            'total_admins': Admin.query.count(),
            'total_students': Student.query.count(),
            'total_candidates': Candidate.query.count(),
            'total_votes': Vote.query.count(),
            'voting_active': True,  # Check your VotingStatus table
            'recent_logs': ActivityLog.query.order_by(
                ActivityLog.timestamp.desc()
            ).limit(5).count()
        }
        return jsonify(stats), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# CLI Commands for management
@app.cli.command()
def init_db():
    """Initialize the database."""
    db.create_all()
    print('Database initialized.')

@app.cli.command()
def create_superadmin():
    """Create a superadmin account."""
    username = input('Enter superadmin username: ')
    password = input('Enter superadmin password: ')
    
    if Admin.query.filter_by(username=username).first():
        print('Admin already exists!')
        return
    
    admin = Admin(
        username=username,
        password=generate_password_hash(password),
        created_at=datetime.utcnow()
    )
    db.session.add(admin)
    db.session.commit()
    print(f'SuperAdmin "{username}" created successfully!')

@app.cli.command()
def reset_database():
    """Reset entire database (WARNING: destructive)."""
    confirm = input('Are you sure? This will delete all data! (yes/no): ')
    if confirm.lower() == 'yes':
        db.drop_all()
        db.create_all()
        print('Database reset successfully!')
    else:
        print('Operation cancelled.')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    # Development
    app.run(debug=True, host='0.0.0.0', port=5000)
    
    # Production: Use Gunicorn instead
    # gunicorn --workers 4 app:app
