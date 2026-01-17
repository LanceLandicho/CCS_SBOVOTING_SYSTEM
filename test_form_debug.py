from app import app

# Test to see if form is being received correctly
with app.test_client() as client:
    print("Testing form submission with debugging...")
    print("=" * 60)
    
    # Test 1: Check if admin credentials work
    response = client.post('/login', data={
        'login_username': 'admin',
        'login_password': 'admin123'
    }, follow_redirects=False)
    
    print(f"Test 1: Direct POST request")
    print(f"Status: {response.status_code}")
    print(f"Location: {response.headers.get('Location', 'No redirect')}")
    
    # Test 2: Check form data is being sent correctly
    response2 = client.post('/login', data={
        'login_username': 'admin',
        'login_password': 'admin123'
    })
    
    print(f"\nTest 2: Check response content")
    if b'Admin' in response2.data or b'admin' in response2.data.lower():
        print("✅ Admin dashboard content found in response")
    else:
        print("❌ Admin dashboard content NOT found")
    
    # Test 3: Follow redirect
    response3 = client.post('/login', data={
        'login_username': 'admin',
        'login_password': 'admin123'
    }, follow_redirects=True)
    
    print(f"\nTest 3: Follow redirects")
    print(f"Final status: {response3.status_code}")
    print(f"Final URL: {response3.request.path}")
    
    if 'admin' in response3.request.path.lower():
        print("✅ Successfully redirected to admin dashboard!")
    else:
        print(f"❌ Redirected to: {response3.request.path}")

print("=" * 60)
