import sqlite3

# Connect to the database
conn = sqlite3.connect('instance/voting.db')
cursor = conn.cursor()

# Test student data
test_students = [
    ('John Doe', '2023001', 'john.doe@school.edu', None, False, False),
    ('Jane Smith', '2023002', 'jane.smith@school.edu', None, False, False),
    ('Mike Johnson', '2023003', 'mike.johnson@school.edu', None, False, False),
    ('Sarah Williams', '2023004', 'sarah.williams@school.edu', None, False, False),
    ('David Brown', '2023005', 'david.brown@school.edu', None, False, False)
]

# Insert test students
try:
    cursor.executemany('''
        INSERT INTO student (full_name, student_id, email, otp, is_verified, has_voted)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', test_students)
    
    conn.commit()
    print("Test students added successfully!")
    
    # Display the added students
    cursor.execute('SELECT * FROM student')
    students = cursor.fetchall()
    
    print("\nCurrent students in database:")
    print("ID | Full Name | Student ID | Email | OTP | Verified | Voted")
    print("-" * 70)
    for student in students:
        print(f"{student[0]} | {student[1]} | {student[2]} | {student[3]} | {student[4]} | {student[5]} | {student[6]}")

except sqlite3.IntegrityError as e:
    print("Error: Some students may already exist in the database")
    print(e)

finally:
    conn.close()