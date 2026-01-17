"""
Script to add password_changed column to Student table
Run this once to update the database schema
"""

from app import app, db
from models import Student
from sqlalchemy import text

with app.app_context():
    try:
        # Add the password_changed column if it doesn't exist
        inspector = db.inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('student')]
        
        if 'password_changed' not in columns:
            # Add the column using text()
            db.session.execute(text('ALTER TABLE student ADD COLUMN password_changed BOOLEAN DEFAULT 0'))
            db.session.commit()
            print("✅ Successfully added 'password_changed' column to student table")
        else:
            print("ℹ️  'password_changed' column already exists in student table")
    
    except Exception as e:
        print(f"❌ Error updating database: {str(e)}")
        print("You may need to manually delete voting.db and restart the app to recreate the schema")
