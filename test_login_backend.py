#!/usr/bin/env python3
from app import app

# Test login form submission
with app.test_client() as client:
    print('Testing Admin Login via POST Request')
    print('=' * 60)
    
    # Test POST request with admin credentials
    data = {
        'login_username': 'admin',
        'login_password': 'admin123'
    }
    
    response = client.post('/login', data=data, follow_redirects=False)
    
    print(f'Status Code: {response.status_code}')
    location = response.headers.get('Location', 'None')
    print(f'Location: {location}')
    
    if response.status_code == 302:
        if 'admin_dashboard' in location:
            print(' Successfully redirects to admin_dashboard!')
        else:
            print(f'Redirects to: {location}')
