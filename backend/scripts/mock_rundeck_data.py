import os
import httpx
import time

RUNDECK_URL = "http://180.184.214.77:4440"
TOKEN = "ZvDa9AhGitMRk6iDXBQT4dXDrrzllYth"
API_VER = 44

headers = {
    "X-Rundeck-Auth-Token": TOKEN,
    "Accept": "application/json"
}

def create_project(name="DevOps-Mocks"):
    url = f"{RUNDECK_URL}/api/{API_VER}/projects"
    resp = httpx.post(url, headers=headers, json={"name": name, "config": {}})
    if resp.status_code in (200, 201):
        print(f"Project '{name}' created.")
    elif resp.status_code == 409:
        print(f"Project '{name}' already exists.")
    else:
        print(f"Failed to create project: {resp.status_code} {resp.text}")

def create_jobs(project="DevOps-Mocks"):
    jobs_yaml = """
- name: "Health Check: API Service"
  project: "DevOps-Mocks"
  description: "Check if the main API service is responding."
  loglevel: INFO
  sequence:
    keepgoing: false
    strategy: node-first
    commands:
      - exec: "echo '[INFO] Sending ping to API...'; sleep 1; echo '[OK] API is healthy and returning 200'"
- name: "Health Check: Database Connectivity"
  project: "DevOps-Mocks"
  description: "Test connection to the main PostgreSQL database."
  loglevel: INFO
  sequence:
    keepgoing: false
    strategy: node-first
    commands:
      - exec: "echo '[INFO] Attempting to connect to proxy.db.internal...'; sleep 1; if [ $((RANDOM % 3)) -eq 0 ]; then echo '[ERROR] Timeout waiting for DB connection'; exit 1; else echo '[OK] Connection verified'; exit 0; fi"
- name: "System: Disk Space Monitor"
  project: "DevOps-Mocks"
  description: "Check if disk space is above 90% threshold."
  loglevel: INFO
  sequence:
    keepgoing: false
    strategy: node-first
    commands:
      - exec: "echo '[INFO] Running df -h...'; sleep 1; if [ $((RANDOM % 4)) -eq 0 ]; then echo '[ERROR] /dev/sda1 is at 95% capacity!'; exit 1; else echo '[OK] Disk space is at 45%'; exit 0; fi"
- name: "Nightly Data Backup"
  project: "DevOps-Mocks"
  description: "Simulates a nightly backup job."
  loglevel: INFO
  sequence:
    keepgoing: false
    strategy: node-first
    commands:
      - exec: "echo '[INFO] Starting dump...'; sleep 2; echo '[INFO] Uploading to S3...'; sleep 1; echo '[OK] Backup complete'"
"""
    url = f"{RUNDECK_URL}/api/{API_VER}/project/{project}/jobs/import"
    
    import_headers = headers.copy()
    import_headers["Content-Type"] = "application/yaml"
    
    resp = httpx.post(url, headers=import_headers, content=jobs_yaml, params={"format": "yaml", "dupeOption": "update"})
    
    if resp.status_code in (200, 201):
        print(f"Jobs imported successfully.")
        return resp.json()
    else:
        print(f"Failed to import jobs: {resp.status_code} {resp.text}")
        return None

def trigger_job(job_id):
    url = f"{RUNDECK_URL}/api/{API_VER}/job/{job_id}/run"
    resp = httpx.post(url, headers=headers)
    if resp.status_code in (200, 201):
        exec_id = resp.json().get('id')
        print(f"Triggered job {job_id}: Exec ID {exec_id}")
    else:
        print(f"Failed to trigger {job_id}: {resp.status_code} {resp.text}")

def main():
    create_project()
    jobs = create_jobs()
    if jobs and "succeeded" in jobs:
        # Trigger each job a few times
        for job in jobs["succeeded"]:
            print(f"Triggering {job['name']}...")
            for _ in range(3):
                trigger_job(job["id"])
                time.sleep(1)
            
if __name__ == "__main__":
    main()
