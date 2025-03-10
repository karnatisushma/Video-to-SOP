import os
import tempfile
import shutil
from clips import split_video
from Full_video_analysis import analyze_video
from Step_by_step_response import process_all_videos
from two_api import process_and_save_combined_steps
from Capture_screenshots import capture_screenshots
from Pdf_maker import create_word_document
from dotenv import load_dotenv
from phi.agent import Agent
from phi.model.google import Gemini
from phi.tools.duckduckgo import DuckDuckGo
from time import perf_counter
from flask import Flask, request, jsonify, render_template, send_file, redirect, url_for, session, send_from_directory
# from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from datetime import datetime
import logging
# import google.cloud.logging
import threading
import time
import json
from collections import deque


# Load environment variables
load_dotenv()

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

# Set the upload folder path


# ✅ Measure the time taken for the entire process
start_time = perf_counter()

app = Flask(__name__)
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

# Initialize GCP logging
# client = google.cloud.logging.Client()
# client.setup_logging()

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

@app.route('/process_video', methods=['POST'])
def process_video():
    start_time = time.time()
    app.logger.info(f'Request received at: {time.strftime("%H:%M:%S")}')
    
    # Get the request ID from headers
    request_id = request.headers.get('X-Request-ID')
    if request_id:
        with log_lock:
            processing_logs[request_id] = deque(maxlen=100)
        app.logger.info(f'Starting video processing with request ID: {request_id}')
    
    app.logger.info(f'Checking for video file: {time.time() - start_time:.2f}s')
    if 'video' not in request.files:
        return jsonify({'error': 'No video file'}), 400

    video_file = request.files['video']
    sop_title = request.form.get('title', 'Untitled SOP')

    if video_file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    filename = secure_filename(video_file.filename)
    video_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    app.logger.info(f'About to save file: {time.time() - start_time:.2f}s')
    video_file.save(video_path)
    app.logger.info(f'File saved: {time.time() - start_time:.2f}s')
    
    try:
        from moviepy.editor import VideoFileClip

        app.logger.info('Starting VideoFileClip initialization...')
        clip = VideoFileClip(video_path)
        app.logger.info('VideoFileClip initialized.')

        duration = clip.duration
        file_size = os.path.getsize(video_path)
        app.logger.info(f'Uploaded video file: {filename}, Size: {file_size / (1024 * 1024):.2f} MB, Duration: {duration:.2f} seconds')

        if duration <= 200:
            clip_length = 10
        elif 200 < duration <= 600:
            clip_length = 15
        else:
            clip_length = 20

        import math
        num_clips = math.ceil(duration / clip_length)
        app.logger.info(f'Number of clips to be generated: {num_clips}')

        # Step 1: Split the Video into Clips
        if not os.path.exists(video_path):
            raise FileNotFoundError("Video file not found")

        app.logger.info('Starting split_video function...')
        _, temp_clips_dir = split_video(video_path, num_clips, duration, clip_length)
        app.logger.info('split_video function completed.')
        app.logger.info('Split the video into clips')

        # Step 2: Analyze the Full Video
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
            with open(video_path, "rb") as f:
                temp_video.write(f.read())
            video_path_temp = temp_video.name

        full_video_analysis = analyze_video(video_path_temp, gemini_model)
        app.logger.info('Analyzed the full video')
        # Step 3: Process Each Clip for Step-by-Step Response
        step_by_step = process_all_videos(temp_clips_dir, gemini_model)
        app.logger.info('Processed each clip for step-by-step response')

        # Step 4: Combine Full Video and Step-by-Step Summaries
        combined_steps = process_and_save_combined_steps(full_video_analysis, step_by_step, gemini_model)
        app.logger.info('Combined full video and step-by-step summaries')

        # Step 5: Capture Screenshots from Clips
        path_for_screenshots = capture_screenshots(temp_clips_dir, clip_length)
        app.logger.info('Captured screenshots from clips')

        # Step 6: Generate the PDF/Word Document
        create_word_document(combined_steps, path_for_screenshots, output_document, sop_title)
        app.logger.info('Generated the PDF/Word document')

        # Save project details to the database
        # project = Project(
        #     user_id=user_id,
        #     title=sop_title,
        #     video_path=filename,
        #     report_path=output_document,
        #     status='completed'
        # )
        # db.session.add(project)
        # db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Video processed successfully',
            'output_file': output_document
        })

    except Exception as e:
        app.logger.error('Error processing video: %s', str(e))  # Log error
        # db.session.rollback()
        return jsonify({'error': str(e)}), 500

    finally:
        # Clean up temporary files
        if 'temp_clips_dir' in locals() and os.path.exists(temp_clips_dir):
            shutil.rmtree(temp_clips_dir)
        if 'video_path_temp' in locals() and os.path.exists(video_path_temp):
            os.unlink(video_path_temp)
        cleanup_uploads(app.config['UPLOAD_FOLDER'])
        cleanup_static_folders()
        print(f"Time taken to complete the process: {perf_counter() - start_time:.2f} seconds")

@app.route('/download_report/<filename>')
def download_report(filename):
    try:
        file_path = os.path.join('static', 'temp_reports', filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'Report file not found'}), 404

        response = send_file(
            file_path,
            as_attachment=True,
            download_name='SOP_Analysis_Report.docx',
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
        )

        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

        return response

    except Exception as e:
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
    app.run(host="0.0.0.0", port=port)  # Listen on all interfaces

    #with app.app_context():
        # db.create_all()

        # # Create admin user if not exists
        # admin_user = User.query.filter_by(username='admin').first()
        # if not admin_user:
        #     admin_user = User(username='admin', password='admin', role='admin')
        #     db.session.add(admin_user)
        #     db.session.commit()

        
