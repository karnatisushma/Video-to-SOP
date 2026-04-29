import os
import argparse
from datetime import datetime, timezone
from google.cloud import storage
from google.oauth2 import service_account

def is_file_modified(blob, local_path):
    """Check if local file is newer than the blob in GCS."""
    if not blob.exists():
        return True  # File doesn't exist in GCS, needs upload
    
    # Get local file's last modified time
    local_modified = os.path.getmtime(local_path)
    local_modified_dt = datetime.fromtimestamp(local_modified, tz=timezone.utc)
    
    # Get GCS blob's last modified time
    blob_modified = blob.updated.replace(tzinfo=timezone.utc)
    
    # Return True if local file is newer
    return local_modified_dt > blob_modified

def upload_folder_to_gcs(bucket_name, source_folder_path, destination_blob_prefix, credentials_path):
    """Uploads all files in a folder to the specified GCS bucket.

    Args:
        bucket_name (str): The name of the GCS bucket.
        source_folder_path (str): The local path of the folder to upload.
        destination_blob_prefix (str): The prefix for the destination path in GCS.
        credentials_path (str): The path to the service account credentials JSON file.
    """
    # Authenticate with the service account
    try:
        credentials = service_account.Credentials.from_service_account_file(credentials_path)
        storage_client = storage.Client(credentials=credentials)
        bucket = storage_client.bucket(bucket_name)
    except Exception as e:
        print(f"Error authenticating or connecting to GCS: {e}")
        return

    print(f'Uploading folder "{source_folder_path}" to bucket "{bucket_name}" at "{destination_blob_prefix}"...')

    # Walk through the local folder
    for local_path, _, filenames in os.walk(source_folder_path):
        for filename in filenames:
            # Construct the full local file path
            local_file_path = os.path.join(local_path, filename)

            # Construct the destination blob path
            relative_path = os.path.relpath(local_file_path, source_folder_path)
            destination_blob_name = os.path.join(destination_blob_prefix, relative_path).replace("\\", "/")

            # Upload the file if it's new or modified
            try:
                blob = bucket.blob(destination_blob_name)
                
                if is_file_modified(blob, local_file_path):
                    blob.upload_from_filename(local_file_path)
                    print(f'  ✓ Uploaded/Updated "{os.path.basename(local_file_path)}" to "{bucket_name}/{destination_blob_name}"')
                else:
                    print(f'  ✓ Skipped (already up-to-date): "{os.path.basename(local_file_path)}"')
                    
            except Exception as e:
                print(f'  ✗ Failed to upload "{local_file_path}". Error: {e}')

    print("\nUpload complete.")

if __name__ == "__main__":
    # --- Configuration ---
    # Update these values as needed
    BUCKET_NAME = "automation-work"
    CREDENTIALS_PATH = "d:\\Sushma\\Telic Info Services\\Projects\\VideotoSOP\\credentials\\aiapplication-452109-327b555c5289.json"
    
    # Set your source folder and destination prefix here
    SOURCE_FOLDER = r"D:\\Sushma\\Telic Info Services\\Projects\\Tmobile-automation\\Output\\Madison-Urls"  # Update this path
    DESTINATION_PREFIX = "Madison\\T-Mobile\\Madison-Urls"  # Destination folder in GCS

    if not os.path.exists(CREDENTIALS_PATH):
        print(f"Error: Credentials file not found at '{CREDENTIALS_PATH}'")
    elif not os.path.isdir(SOURCE_FOLDER):
        print(f"Error: Source folder not found at '{SOURCE_FOLDER}'")
    else:
        print(f"Starting upload from: {SOURCE_FOLDER}")
        print(f"Destination: {BUCKET_NAME}/{DESTINATION_PREFIX}")
        upload_folder_to_gcs(BUCKET_NAME, SOURCE_FOLDER, DESTINATION_PREFIX, CREDENTIALS_PATH)
