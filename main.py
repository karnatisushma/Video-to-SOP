import math
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()
import os
import tempfile
import shutil
from services.clips import split_video
from services.full_video_analysis import analyze_video
from services.step_by_step_response import process_all_videos_from_urls
from services.two_api import process_and_save_combined_steps
from services.capture_screenshots import capture_screenshots, capture_screenshots_from_urls
from services.Pdf_maker import create_word_document
from services.gcp_auth import initialize_bucket
from dotenv import load_dotenv
from phi.agent import Agent
from phi.model.google import Gemini
from phi.tools.duckduckgo import DuckDuckGo
from moviepy.editor import VideoFileClip
from time import perf_counter
from flask import Flask, request, jsonify, render_template, send_file, redirect, url_for, session, send_from_directory
# from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import logging
# import google.cloud.logging
import threading
import time
import json
from collections import deque
from google.cloud import storage
from google.oauth2 import service_account
import uuid
from flask_cors import CORS, cross_origin


# Load environment variables
load_dotenv()

CORS_ORIGIN_ENV = os.getenv("CORS_ORIGIN")
python_env = os.getenv("PYTHON_ENV")
if python_env != "production":  
        # Use a relative path for credentials to ensure OS compatibility
    key_path = os.path.join(os.path.dirname(__file__), 'credentials', 'aiapplication-452109-bc041e6933a5.json')
    credentials = service_account.Credentials.from_service_account_file(key_path)
#Set API Key Once
API_KEY = os.getenv("GOOGLE_API_KEY")
if not API_KEY:
    raise ValueError("GOOGLE_API_KEY is not set in the .env file.")



#  Initialize the AI Model Once
gemini_model = Agent(
    name="Video AI Summarizer",
    model=Gemini(id="gemini-2.0-flash"),
    tools=[DuckDuckGo()],
    markdown=True,
)

#  Define Paths
output_document = "final_document.docx"
downloaded_files = {}
download_lock = threading.Lock()

# Add this function
def mark_file_downloaded(file_path):
    with download_lock:
        downloaded_files[file_path] = time.time()

# Modify your cleanup function
def cleanup_uploads(upload_folder, max_age_hours=1):
    """Clean up old uploaded files except those not yet downloaded"""
    current_time = time.time()
    
    with download_lock:
        for filename in os.listdir(upload_folder):
            filepath = os.path.join(upload_folder, filename)
            # Skip files that haven't been downloaded yet
            if filepath in downloaded_files:
                # Remove files that were downloaded and are now old
                if downloaded_files[filepath] < current_time - (max_age_hours * 3600):
                    try:
                        os.remove(filepath)
                        del downloaded_files[filepath]
                    except Exception as e:
                        print(f"Error removing old upload file {filepath}: {e}")

# Set the upload folder path


# ✅ Measure the time taken for the entire process
start_time = perf_counter()

app = Flask(__name__)

CORS(app, origins=["*", "http://127.0.0.1:8000", CORS_ORIGIN_ENV], headers=["*"], supports_credentials=True, methods=["GET", "POST", "PUT", "DELETE"])

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)
# app.secret_key = os.getenv('SECRET_KEY')
# app.config['SQLALCHEMY_DATABASE_URI'] = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
# app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER')
# app.config['DEBUG'] = os.getenv('DEBUG', 'False').lower() in ('true', '1', 't')
# app.config['UPLOAD_FOLDER'] = 'uploads'
# os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

app.config['UPLOAD_FOLDER'] = 'uploads'  # Directly set the upload folder path
app.config['DEBUG'] = False  # Set DEBUG directly to False
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# db = SQLAlchemy(app)

# # Models
# class User(db.Model):
#     __tablename__ = 'users'
#     id = db.Column(db.Integer, primary_key=True)
#     username = db.Column(db.String(50), unique=True, nullable=False)
#     password = db.Column(db.String(50), nullable=False)  # Simple password storage
#     role = db.Column(db.String(20), nullable=False)
#     created_at = db.Column(db.DateTime, default=datetime.utcnow)

# class Project(db.Model):
#     __tablename__ = 'projects'
#     id = db.Column(db.Integer, primary_key=True)
#     user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
#     title = db.Column(db.String(255), nullable=False)
#     video_path = db.Column(db.String(255), nullable=False)
#     report_path = db.Column(db.String(255))
#     status = db.Column(db.String(20), default='processing')
#     created_at = db.Column(db.DateTime, default=datetime.utcnow)
#     completed_at = db.Column(db.DateTime)
#     error_message = db.Column(db.Text)
#     user = db.relationship("User", backref="projects")

# # Authentication Middleware
# def check_auth(username, password):
#     user = User.query.filter_by(username=username, password=password).first()
#     if user:
#         return user
#     return None

# @app.route('/login', methods=['POST'])
# def login():
#     try:
#         username = request.form.get('username')
#         password = request.form.get('password')
#         user = check_auth(username, password)
#         if user:
#             session['user_id'] = user.id
#             session['role'] = user.role
#             if user.role == 'admin':
#                 return jsonify({'success': True, 'redirect': '/admin/upload-project'})
#             else:
#                 return jsonify({'success': True, 'redirect': '/public-projects'})
#         return jsonify({'success': False, 'error': 'Invalid credentials'})
#     except Exception as e:
#         print(f"Login error: {e}")  # Log the error
#         return jsonify({'success': False, 'error': str(e)})  # Return the error message

# @app.route('/logout')
# def logout():
#     session.clear()
#     return redirect(url_for('index'))

# @app.route('/admin/users', methods=['POST'])
# def admin_users():
#     data = request.form
#     if not check_auth(data.get('username'), data.get('password')):
#         return jsonify({'error': 'Unauthorized'}), 401
        
#     users = User.query.all()
#     return jsonify([{
#         'id': u.id,
#         'username': u.username,
#         'role': u.role,
#         'created_at': u.created_at
#     } for u in users])

# @app.route('/admin/projects')
# def admin_projects():
#     if 'user_id' not in session or session['role'] != 'admin':
#         return jsonify({'error': 'Unauthorized'}), 401
        
#     projects = Project.query.all()
#     return jsonify([{
#         'id': p.id,
#         'title': p.title,
#         'status': p.status,
#         'user_id': p.user_id,
#         'created_at': p.created_at,
#         'report_path': p.report_path,
#         'video_path': p.video_path,
#         'uploaded_by': p.user.username if p.user else 'Unknown'
#     } for p in projects])

# @app.route('/admin/fetch_projects')
# def admin_fetch_projects():
#     if 'user_id' not in session or session['role'] != 'admin':
#         return jsonify({'error': 'Unauthorized'}), 401
        
#     projects = Project.query.all()
#     return jsonify([{
#         'id': p.id,
#         'title': p.title,
#         'status': p.status,
#         'user_id': p.user_id,
#         'created_at': p.created_at,
#         'report_path': p.report_path,
#         'video_path': p.video_path,
#         'uploaded_by': p.user.username if p.user else 'Unknown'
#     } for p in projects])

# @app.route('/admin/create_user', methods=['POST'])
# def admin_create_user():
#     data = request.form
#     if not check_auth(data.get('username'), data.get('password')):
#         return jsonify({'error': 'Unauthorized'}), 401
        
#     user = User(
#         username=data.get('new_username'),
#         password=data.get('new_password'),
#         role=data.get('role', 'user')
#     )
#     db.session.add(user)
#     db.session.commit()
    
#     return jsonify({'success': True, 'user_id': user.id})

@app.route('/')
def index():
    return redirect(url_for('public_projects'))

@app.route('/public-projects')
def public_projects():
    return render_template('public_projects.html')

# @app.route('/admin/upload-project')
# def admin_upload_project():
#     return render_template('upload_project.html')

def cleanup_static_folders(max_age_hours=1):
    """Clean up old files from static folders (temp_reports, reports, etc.)"""
    import time
    current_time = time.time()
    
    # List of static folders to clean
    static_folders = [
        os.path.join('static', 'temp_reports'),
        os.path.join('static', 'reports'),
        # Add any other static folders that need cleanup
    ]
    
    for folder in static_folders:
        if not os.path.exists(folder):
            continue
            
        for filename in os.listdir(folder):
            filepath = os.path.join(folder, filename)
            # Remove files older than max_age_hours
            if os.path.getmtime(filepath) < current_time - (max_age_hours * 3600):
                try:
                    os.remove(filepath)
                    print(f"Removed old file: {filepath}")
                except Exception as e:
                    print(f"Error removing old file {filepath}: {e}")

# Initialize Google Cloud Storage client
if python_env == "production":
    storage_client = storage.Client()
else:
    storage_client = storage.Client(credentials=credentials, project=credentials.project_id)

BUCKET_NAME = os.getenv('GCS_BUCKET_NAME') # Replace with your GCS bucket name
bucket = initialize_bucket(BUCKET_NAME, cors_origins=["*", "http://127.0.0.1:8000", CORS_ORIGIN_ENV])

print(f"Set CORS policies for bucket {bucket.name} is {bucket.cors}")

# Add this global variable to store logs for each request
processing_logs = {}
log_lock = threading.Lock()

# Add this function to capture logs
def capture_log(request_id, message, level='info'):
    with log_lock:
        if request_id not in processing_logs:
            processing_logs[request_id] = deque(maxlen=100)  # Store up to 100 log entries
        
        timestamp = time.strftime('%H:%M:%S')
        processing_logs[request_id].append({
            'timestamp': timestamp,
            'message': message,
            'level': level,
            'is_first_batch': len(processing_logs[request_id]) == 0
        })

@app.route('/download/<filename>')
def download_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

def cleanup_uploads(upload_folder, max_age_hours=1):
    """Clean up old uploaded files"""
    import time
    current_time = time.time()
    
    for filename in os.listdir(upload_folder):
        filepath = os.path.join(upload_folder, filename)
        # Remove files older than max_age_hours
        if os.path.getmtime(filepath) < current_time - (max_age_hours * 3600):
            try:
                os.remove(filepath)
            except Exception as e:
                print(f"Error removing old upload file {filepath}: {e}")


@app.route("/get_upload_url", methods=["POST"])
def get_upload_url():
    # 1. Extract the file name from the request (or generate your own).
    file_name = request.form.get("filename")
    print(f"File name: {file_name}")
    if not file_name:
        return jsonify({"error": "Missing 'filename' in form data"}), 400

    # 2. Generate a unique blob path in your GCS bucket
    # e.g. "jobs/<uuid4>/input/<filename>"
    unique_id = str(uuid.uuid4())
    job_folder = f"jobs/{unique_id}/input"
    blob_path = f"{job_folder}/{file_name}"

    # 3. Create a blob object
    blob = bucket.blob(blob_path)
    print(f"Blob path: {blob_path}")

    # 4. Create a signed URL for a **resumable** upload session
    #    We add 'x-goog-resumable:start' via query_params so GCS knows it's resumable.
    file_content_type = request.form.get("content_type")  # e.g. 'video/mp4'
    upload_url = blob.generate_signed_url(
        version="v4",
        expiration=timedelta(hours=3),  # Adjust as needed
        method="PUT",
        query_parameters={"x-goog-resumable": "start"},
        content_type=file_content_type # or your expected content type
    )

    return jsonify({
        "upload_url": upload_url,
        "blob_path": blob_path,
        "message": "Resumable upload URL generated successfully"
    })


@app.route('/process_video', methods=['POST'])
def process_video():
    import sys
    print(f"[DEBUG] Python executable: {sys.executable}")
    print(f"[DEBUG] System path: {sys.path}")
    start_time = time.time()
    # 1. The front-end will now POST "blob_path" instead of sending a raw file.
    video_blob_path = request.form.get('blob_path')
    sop_title = request.form.get('title', 'Untitled SOP')
    request_id = request.form.get('request_id')

    if not video_blob_path:
        return jsonify({'error': 'Missing blob_path'}), 400

    # 2. Confirm the blob exists
    video_blob = bucket.blob(video_blob_path)
    if not video_blob.exists():
        return jsonify({'error': 'Video blob not found in GCS'}), 404
    

    # sop_title = request.form.get('title', 'Untitled SOP')

    try:
        # Generate unique folder name for this processing job
        job_folder= os.path.dirname(os.path.dirname(video_blob_path))
        
        # Upload video to GCS
        # filename = secure_filename(video_file.filename)
        # video_blob_path = f"{job_folder}/input/{filename}"
        # video_blob = bucket.blob(video_blob_path)
        # video_blob.upload_from_file(video_file)
        
        app.logger.info('Video uploaded to GCS')

        # Get signed URL for video processing
        video_url = video_blob.generate_signed_url(
            version="v4",
            expiration=timedelta(minutes=180),
            method="GET"
        )

        import urllib.request
        import tempfile
        import shutil
        
        # We still need to get the duration, but we'll minimize the download
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
            # Download just enough to get metadata
            with urllib.request.urlopen(video_url) as response:
                # Copy only the first few MB to get metadata
                shutil.copyfileobj(response, temp_video, length=10*1024*1024)  # 10MB should be enough for headers
            temp_video_path = temp_video.name

        # Get video duration
        clip = VideoFileClip(temp_video_path)
        duration = clip.duration
        clip.close()
        os.unlink(temp_video_path)  # Delete after getting duration

        # Calculate clip parameters based on full video duration
        if duration <= 200:
            clip_length = 20
        elif 200 < duration <= 600:
            clip_length = 30
        else:
            clip_length = 60
            
        app.logger.info(f'Processing full video duration: {duration:.2f} seconds')
        num_clips = math.ceil(duration / clip_length)
        app.logger.info(f'Number of clips to be generated: {num_clips}')

        # Split video directly in cloud
        app.logger.info('Splitting video into clips in cloud storage')
        clip_urls, _ = split_video(video_url, num_clips, duration, clip_length, bucket)
        app.logger.info('Split video into clips in cloud storage')

        # Process video analysis directly from cloud URL
        full_video_analysis = analyze_video(video_url, gemini_model)
        app.logger.info('Analyzed the full video')

        # Process clips directly from cloud URLs
        step_by_step = process_all_videos_from_urls(clip_urls, gemini_model)
        app.logger.info('Processed each clip for step-by-step response')

        # Combine analyses
        combined_steps = process_and_save_combined_steps(full_video_analysis, step_by_step, gemini_model)
        app.logger.info('Combined full video and step-by-step summaries')

        # Capture screenshots directly from cloud URLs
        screenshots_folder = f"{job_folder}/screenshots"
        screenshot_paths = capture_screenshots_from_urls(clip_urls, clip_length, bucket, screenshots_folder)
        app.logger.info('Captured screenshots from clips')

        # Sanitize the title for use as filename
        safe_title = secure_filename(sop_title)
        output_document = f"{safe_title}-SOP.docx"  # Use the title for the document name

        # Correct grammar and spelling using LanguageTool API
        import requests
        corrected_steps = {}
        for clip_id, description in combined_steps.items():
            try:
                url = 'https://api.languagetool.org/v2/check'
                data = {
                    'text': description,
                    'language': 'en-US',
                    'enabledRules': 'PUNCTUATION_SPACING,WHITESPACE_RULE'
                }
                response = requests.post(url, data=data)
                response.raise_for_status()  # Raise an exception for bad status codes
                matches = response.json()['matches']

                # Apply corrections from the end to the beginning to not mess up offsets
                corrected_text = description
                for match in sorted(matches, key=lambda x: x['offset'], reverse=True):
                    if match['replacements']:
                        start = match['offset']
                        end = start + match['length']
                        replacement = match['replacements'][0]['value']
                        corrected_text = corrected_text[:start] + replacement + corrected_text[end:]
                
                corrected_steps[clip_id] = corrected_text
            except requests.exceptions.RequestException as e:
                app.logger.error(f"LanguageTool API request failed: {e}")
                # Fallback to the original description if API fails
                corrected_steps[clip_id] = description
        app.logger.info('Corrected grammar and spelling in the generated steps using LanguageTool API')

        # Generate report with cloud paths
        report_path = create_word_document(corrected_steps, screenshot_paths, output_document, sop_title)
        
        # Change this in your process_video function
        report_blob_path = f"{job_folder}/output/{output_document}"
        report_blob = bucket.blob(report_blob_path)
        report_blob.upload_from_filename(report_path)
        os.unlink(report_path)  # Remove local report file

        # Generate signed URL for report download
        report_url = report_blob.generate_signed_url(
            version="v4",
            expiration=timedelta(hours=1),
            method="GET"
        )

        # Return both the signed URL AND the blob path
        return jsonify({
            'success': True,
            'message': 'Video processed successfully',
            'report_url': report_url,
            'report_blob_path': report_blob_path  # Add this
        })

    except Exception as e:
        app.logger.error(f'Error processing video: {str(e)}')
        return jsonify({'error': str(e)}), 500

@app.route('/download_report/<path:report_path>')
def download_report(report_path):
    try:
        app.logger.info(f"Attempting to download report: {report_path}")
        
        # Verify the blob exists before generating URL
        blob = bucket.blob(report_path)
        if not blob.exists():
            app.logger.error(f"Report blob does not exist: {report_path}")
            return jsonify({'error': 'Report file not found'}), 404
            
        # Generate signed URL with longer expiration
        signed_url = blob.generate_signed_url(
            version="v4",
            expiration=timedelta(hours=4),  # Extend this time
            method="GET"
        )
        
        return redirect(signed_url)

    except Exception as e:
        app.logger.error(f'Error downloading report: {str(e)}')
        return jsonify({'error': str(e)}), 500

# Modify the app.logger to capture logs for the current request
class RequestAwareLogger:
    def __init__(self, app_logger):
        self.app_logger = app_logger
    
    def info(self, msg, *args, **kwargs):
        self.app_logger.info(msg, *args, **kwargs)
        request_id = getattr(request, 'headers', {}).get('X-Request-ID')
        if request_id:
            capture_log(request_id, msg)
    
    def error(self, msg, *args, **kwargs):
        self.app_logger.error(msg, *args, **kwargs)
        request_id = getattr(request, 'headers', {}).get('X-Request-ID')
        if request_id:
            capture_log(request_id, msg, 'error')
    
    def warning(self, msg, *args, **kwargs):
        self.app_logger.warning(msg, *args, **kwargs)
        request_id = getattr(request, 'headers', {}).get('X-Request-ID')
        if request_id:
            capture_log(request_id, msg, 'warning')

# Replace the app.logger with our custom logger
app.logger = RequestAwareLogger(app.logger)

# Add this route to get logs
@app.route('/get_processing_logs', methods=['GET'])
def get_processing_logs():
    request_id = request.args.get('request_id')
    if not request_id or request_id not in processing_logs:
        return jsonify({'logs': [], 'status': 'unknown'})
    
    with log_lock:
        logs = list(processing_logs[request_id])
        # Clear logs that have been sent
        processing_logs[request_id].clear()
    
    # Determine current step based on log messages
    current_step = 'upload'
    for log in logs:
        if 'Starting VideoFileClip initialization' in log['message']:
            current_step = 'initializing'
        elif 'Starting split_video function' in log['message']:
            current_step = 'split'
        elif 'Analyzed the full video' in log['message']:
            current_step = 'analyze'
        elif 'Processed each clip for step-by-step response' in log['message']:
            current_step = 'process'
        elif 'Combined full video and step-by-step summaries' in log['message']:
            current_step = 'combine'
        elif 'Captured screenshots from clips' in log['message']:
            current_step = 'screenshots'
        elif 'Generated the PDF/Word document' in log['message']:
            current_step = 'report'
        elif 'Video processed successfully' in log['message']:
            current_step = 'completed'
    
    return jsonify({
        'logs': logs,
        'current_step': current_step,
        'status': 'completed' if current_step == 'completed' else 'processing'
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))  # Use Cloud Run's PORT env variable
    app.run(host="0.0.0.0", port=port, debug=True)  # Listen on all interfaces

    #with app.app_context():
        # db.create_all()

        # # Create admin user if not exists
        # admin_user = User.query.filter_by(username='admin').first()
        # if not admin_user:
        #     admin_user = User(username='admin', password='admin', role='admin')
        #     db.session.add(admin_user)
        #     db.session.commit()

        
