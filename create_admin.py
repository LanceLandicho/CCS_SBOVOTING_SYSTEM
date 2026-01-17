from app import app, db
from models import Admin
from werkzeug.security import generate_password_hash

# Create admin account
with app.app_context():
    # Check if superadmin already exists
    existing_admin = Admin.query.filter_by(username='superadmin').first()
    
    if existing_admin:
        print("SuperAdmin account already exists!")
        print(f"Username: superadmin")
        print(f"Password: superadmin123")
    else:
        # Create new superadmin account
        admin = Admin(
            username='superadmin',
            password=generate_password_hash('superadmin123')
        )
        db.session.add(admin)
        db.session.commit()
        print("✅ SuperAdmin account created successfully!")
        print(f"Username: superadmin")
        print(f"Password: superadmin123")
        print("\nYou can now login to the admin dashboard using these credentials.")
