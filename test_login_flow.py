from app import app

# Test complete login flow including dashboard access
with app.test_client() as client:
    # Step 1: Login with admin credentials
    login_response = client.post('/login', data={
        'login_username': 'admin',
        'login_password': 'admin123'
    }, follow_redirects=True)
    
    print("=== LOGIN RESPONSE ===")
    print(f"Final status code: {login_response.status_code}")
    print(f"Final URL: {login_response.request.path}")
    
    # Check if we can access admin dashboard
    if login_response.status_code == 200:
        print("✅ Successfully accessed admin dashboard after login!")
        # Check for dashboard content
        if b'Admin Dashboard' in login_response.data:
            print("✅ Admin dashboard content is present!")
        else:
            print("❌ Admin dashboard content not found")
            print(f"Response data (first 500 chars): {login_response.data[:500]}")
    else:
        print(f"❌ Failed to access dashboard. Status: {login_response.status_code}")
