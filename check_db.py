import os
from app import app, db
from models import Student, Admin, Candidate, Vote, VotingStatus
from werkzeug.security import generate_password_hash

# Remove old database
if os.path.exists('voting.db'):
    os.remove('voting.db')
    print('✓ Old database deleted')

# Create new database
with app.app_context():
    db.create_all()
    print('✓ Database created with all tables')
    
    # Verify Student table columns
    inspector = db.inspect(Student)
    print('\n--- STUDENT TABLE COLUMNS ---')
    for column in inspector.columns:
        print(f'  ✓ {column.name} ({column.type})')
    
    # Create default admin
    try:
        admin = Admin(
            username='admin',
            password=generate_password_hash('admin123')
        )
        db.session.add(admin)
        db.session.commit()
        print('\n✓ Default admin created')
    except Exception as e:
        db.session.rollback()
        print(f'\nAdmin already exists')
    
    print('\n✓ Database is ready!')
