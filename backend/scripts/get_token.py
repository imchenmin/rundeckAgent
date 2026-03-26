import httpx
import sys

def get_token():
    with httpx.Client(base_url="http://127.0.0.1:4440", proxy=None) as client:
        # Get session
        client.get("/user/login")
        
        # Login
        r2 = client.post("/j_security_check", data={"j_username": "admin", "j_password": "admin"})
        
        # Create token
        r3 = client.post(
            "/api/44/tokens/admin",
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            json={"roles": ["admin"]}
        )
        if r3.status_code in (200, 201):
            data = r3.json()
            print(f"TOKEN={data.get('token')}")
        else:
            print(f"Failed to create token: {r3.status_code} {r3.text}")

if __name__ == "__main__":
    get_token()
