import os
from google.oauth2 import service_account
from google.cloud import storage
from pathlib import Path

def get_credentials():
    """
    Get Google Cloud credentials using either service account JSON or environment variables.
    Priority:
    1. Service account JSON file path from environment variable
    2. Service account JSON file in default locations
    3. Application default credentials
    """
    # Check for service account file path in environment variable
    service_account_path = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
    
    if service_account_path and os.path.exists(service_account_path):
        return service_account.Credentials.from_service_account_file(service_account_path)
    
    # Check common locations for service account file
    common_locations = [
        './service-account.json',
        './credentials.json',
        './aiapplication-452109-c5706a3e5394.json'  # Your current credentials file
    ]
    
    for location in common_locations:
        if os.path.exists(location):
            return service_account.Credentials.from_service_account_file(location)
    
    # If no service account file found, return None to use application default credentials
    return None

def initialize_storage_client():
    """Initialize and return a Google Cloud Storage client with proper credentials."""
    credentials = get_credentials()
    
    if credentials:
        return storage.Client(credentials=credentials, project=credentials.project_id)
    else:
        # Use application default credentials
        return storage.Client()

def initialize_bucket(bucket_name, cors_origins=None):
    """Initialize a GCS bucket with proper CORS configuration."""
    client = initialize_storage_client()
    bucket = client.bucket(bucket_name)
    
    if cors_origins is None:
        cors_origins = ["*"]
    
    bucket.cors = [{
        "origin": cors_origins,
        "responseHeader": [
            "Content-Type",
            "Access-Control-Allow-Origin",
            "x-goog-*"
        ],
        "method": ["GET", "POST", "PUT", "DELETE"],
        "maxAgeSeconds": 7200
    }]
    
    try:
        bucket.patch()
    except Exception as e:
        print(f"Warning: Could not update CORS settings: {e}")
    
    return bucket 