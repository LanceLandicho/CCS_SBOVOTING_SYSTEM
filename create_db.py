import sqlite3
import os

# Create instance directory if it doesn't exist
os.makedirs('instance', exist_ok=True)

# Connect to SQLite database (this will create it if it doesn't exist)
conn = sqlite3.connect('instance/voting.db')
cursor = conn.cursor()

# Drop existing tables if they exist
cursor.execute('DROP TABLE IF EXISTS vote')
cursor.execute('DROP TABLE IF EXISTS candidate')
cursor.execute('DROP TABLE IF EXISTS student')
cursor.execute('DROP TABLE IF EXISTS admin')

# Create Student table
cursor.execute('''
CREATE TABLE student (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    student_id TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    otp TEXT,
    is_verified BOOLEAN DEFAULT FALSE,
    has_voted BOOLEAN DEFAULT FALSE,
    username TEXT,
    password TEXT
)
''')

# Create Admin table
cursor.execute('''
CREATE TABLE admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL
)
''')

# Create Candidate table
cursor.execute('''
CREATE TABLE candidate (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    position TEXT NOT NULL,
    votes_count INTEGER DEFAULT 0
)
''')

# Create Vote table
cursor.execute('''
CREATE TABLE vote (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER,
    candidate_id INTEGER,
    position TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES student(id),
    FOREIGN KEY (candidate_id) REFERENCES candidate(id)
)
''')

# Commit the changes and close the connection
conn.commit()
conn.close()
