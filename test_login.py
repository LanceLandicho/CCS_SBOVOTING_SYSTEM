from app import app
from flask import session

# Test the login with admin credentials
with app.test_client() as client:
    # Test admin login
    response = client.post('/login', data={
        'login_username': 'admin',
        'login_password': 'admin123'
    }, follow_redirects=False)
    
    print(f"Status code: {response.status_code}")
    print(f"Location header: {response.headers.get('Location', 'No redirect')}")
    print(f"Response data (first 200 chars): {response.data[:200]}")
    
    # Check if redirect is to admin_dashboard
    if response.status_code == 302:
        location = response.headers.get('Location')
        if 'admin/dashboard' in location or 'admin_dashboard' in location:
            print("✅ Correctly redirects to admin dashboard!")
        else:
            print(f"❌ Redirects to: {location}")
    else:
        print(f"❌ Unexpected status code: {response.status_code}")
