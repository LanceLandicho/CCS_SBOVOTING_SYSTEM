#!/usr/bin/env python3
from app import app, db, Admin
from werkzeug.security import check_password_hash

with app.app_context():
    # Check if admin exists
    admin = Admin.query.filter_by(username='admin').first()
    print(f"Admin exists: {admin is not None}")
    
    if admin:
        print(f"Admin username: {admin.username}")
        print(f"Admin ID: {admin.id}")
        password_match = check_password_hash(admin.password, "admin123")
        print(f"Password 'admin123' matches: {password_match}")
    else:
        print("Admin account not found!")
