from app import app, db
from models import Student, Admin, Candidate, Vote
from werkzeug.security import generate_password_hash

# Create the database and tables
with app.app_context():
    # Create all tables
    db.create_all()
    
    # Create default superadmin account if it doesn't exist
    if not Admin.query.filter_by(username='superadmin').first():
        admin = Admin(
            username='superadmin',
            password=generate_password_hash('superadmin123')
        )
        db.session.add(admin)
        db.session.commit()
        print("SuperAdmin account created!")
    
    print("Database initialized successfully!")