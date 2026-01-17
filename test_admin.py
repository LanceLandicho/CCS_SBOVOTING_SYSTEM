from app import app, db
from models import Admin
from werkzeug.security import check_password_hash

with app.app_context():
    admin = Admin.query.filter_by(username='admin').first()
    if admin:
        print(f"Admin found: {admin.username}")
        password_test = check_password_hash(admin.password, 'admin123')
        print(f"Password 'admin123' matches: {password_test}")
    else:
        print("Admin not found!")
