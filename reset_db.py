import os
import sys

# Remove any cached imports
for mod in list(sys.modules.keys()):
    if mod in ['app', 'models', 'db']:
        del sys.modules[mod]

# Now import fresh
from app import app, db
from models import Student

# Create app context and database
with app.app_context():
    # Drop all tables first
    db.drop_all()
    print('✓ Old tables dropped')
    
    # Create fresh tables
    db.create_all()
    print('✓ New database created with fresh schema')
    
    # Verify columns
    columns = [c.name for c in Student.__table__.columns]
    print(f'✓ Student table has {len(columns)} columns')
    print(f'✓ Columns: {", ".join(columns)}')
    
    # Verify it works
    count = db.session.query(Student).count()
    print(f'✓ Database connection working. Current students: {count}')
    print('✓ Database is ready for registration!')
