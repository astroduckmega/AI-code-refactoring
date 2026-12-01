import httpx
import sys

BASE_URL = "http://localhost:8000/api/v1"

def run_demo():
    print("--- 1. Registering/Logging in User ---")
    client = httpx.Client()
    email = "research_user@example.com"
    password = "securepassword123"
    
    # Try registering
    try:
        register_res = client.post(
            f"{BASE_URL}/auth/register",
            json={"email": email, "password": password, "full_name": "Dr. Researcher"}
        )
        if register_res.status_code == 201:
            print("Successfully registered new user!")
        else:
            print(f"Register status: {register_res.status_code}, response: {register_res.text}")
    except Exception as e:
        print(f"Registration failed (maybe already registered): {e}")

    # Login
    login_res = client.post(
        f"{BASE_URL}/auth/login",
        data={"username": email, "password": password}
    )
    if login_res.status_code != 200:
        print(f"Login failed: {login_res.text}")
        sys.exit(1)
        
    token = login_res.json()["access_token"]
    print("Successfully logged in! Obtained JWT token.")
    
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\n--- 2. Uploading Smelly Code ---")
    smelly_code = """
def foo(a, b, c, d, e, f, g, h):
    # Poor naming & excessive parameters (8 params)
    # Long method (50+ lines)
    print(1)
    print(2)
    print(3)
    print(4)
    print(5)
    print(6)
    print(7)
    print(8)
    print(9)
    print(10)
    print(11)
    print(12)
    print(13)
    print(14)
    print(15)
    print(16)
    print(17)
    print(18)
    print(19)
    print(20)
    print(21)
    print(22)
    print(23)
    print(24)
    print(25)
    print(26)
    print(27)
    print(28)
    print(29)
    print(30)
    print(31)
    print(32)
    print(33)
    print(34)
    print(35)
    print(36)
    print(37)
    print(38)
    print(39)
    print(40)
    print(41)
    print(42)
    print(43)
    print(44)
    print(45)
    print(46)
    print(47)
    print(48)
    print(49)
    print(50)
    return a + b
"""
    
    # Upload file
    files = {"file": ("smelly_calculator.py", smelly_code, "text/plain")}
    upload_res = client.post(f"{BASE_URL}/files/upload", files=files, headers=headers)
    if upload_res.status_code != 201:
        print(f"Upload failed: {upload_res.text}")
        sys.exit(1)
        
    file_id = upload_res.json()["id"]
    filename = upload_res.json()["filename"]
    print(f"Uploaded file '{filename}' with ID: {file_id}")
    
    print("\n--- 3. Running Tree-sitter Parser & Smell Detection ---")
    analyze_res = client.post(f"{BASE_URL}/analysis/{file_id}", headers=headers)
    if analyze_res.status_code != 201:
        print(f"Analysis failed: {analyze_res.text}")
        sys.exit(1)
        
    analysis_data = analyze_res.json()
    print(f"Analysis complete! Detected {analysis_data['smell_count']} code smell(s).")
    
    for smell in analysis_data["smells"]:
        print(f" - [{smell['severity'].upper()}] {smell['smell_type']} at {smell['location']}: {smell['message']}")
        
    print("\n--- 4. Checking API Health Status ---")
    health = client.get("http://localhost:8000/api/v1/health")
    print(f"Health check status: {health.json()}")

if __name__ == "__main__":
    run_demo()
