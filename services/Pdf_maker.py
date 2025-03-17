import json
import os
from docx import Document
from docx.shared import Inches
import PIL.Image
import imagehash
import tempfile
import shutil
import logging
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

def load_json_data(filepath):
    """Utility function to load JSON data from a file."""
    with open(filepath, 'r') as file:
        return json.load(file)

def find_screenshots_for_clip(clip_number, screenshot_paths):
    """Find screenshots for a specific clip number from a list of paths"""
    return [path for path in screenshot_paths if f"clip_{clip_number}_" in os.path.basename(path)]

def create_word_document(video_summary_data, screenshot_paths, output_file, sop_title):
    """
    Create a Word document with video summaries and screenshots.
    
    Args:
        video_summary_data (dict): Dictionary containing video clip summaries
        screenshot_paths (list): List of GCS paths to screenshots
        output_file (str): Name of the output Word document
        sop_title (str): Title of the SOP document
    """
    # Create temporary directory for storing the report
    temp_dir = os.path.join('static', 'temp_reports')
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    
    # Create temporary output path
    temp_output_path = os.path.join(temp_dir, output_file)
    
    # Create temporary directory for screenshots
    with tempfile.TemporaryDirectory() as temp_screenshots_dir:
        # Download screenshots from GCS to temporary directory
        from google.cloud import storage
        client = storage.Client()
        
        # Extract bucket name from the first screenshot path
        if screenshot_paths and len(screenshot_paths) > 0:
            # Assuming paths are in format: "job_folder/screenshots/filename.jpg"
            bucket_name = os.getenv('GCS_BUCKET_NAME')  # Replace with your actual bucket name
            bucket = client.bucket(bucket_name)
            
            # Download each screenshot to temp directory
            local_screenshot_paths = []
            for gcs_path in screenshot_paths:
                blob = bucket.blob(gcs_path)
                local_path = os.path.join(temp_screenshots_dir, os.path.basename(gcs_path))
                blob.download_to_filename(local_path)
                local_screenshot_paths.append(local_path)
            
            # Create the document
            doc = Document()
            # Add the SOP title as the main heading
            doc.add_heading(sop_title, level=0)
            
            # Iterate through each video clip description
            for clip_id, description in video_summary_data.items():
                doc.add_heading(f"Step {clip_id.split('clip')[1]}", level=1)
                doc.add_paragraph(description)
                
                clip_number = clip_id.split('clip')[1]
                screenshot_filenames = find_screenshots_for_clip(clip_number, local_screenshot_paths)
                
                added_hashes = []  # List to store hashes of added images
                threshold = 2  # Difference threshold for image similarity
                
                # Add screenshots if available and not similar to already added ones
                for path in screenshot_filenames:
                    if os.path.exists(path):
                        try:
                            img = PIL.Image.open(path)
                            img_hash = imagehash.average_hash(img)
                            
                            if not any((img_hash - h) < threshold for h in added_hashes):
                                added_hashes.append(img_hash)
                                doc.add_picture(path, width=Inches(5.0), height=Inches(3.5))
                        except Exception as e:
                            logger.error(f"Error adding picture {path}: {e}")
                    else:
                        logger.warning(f"Screenshot not found for {path}")
            
            try:
                # Save the document to temporary location
                doc.save(temp_output_path)
                logger.info("Generated the PDF/Word document")
                return temp_output_path
            except Exception as e:
                logger.error(f"Error saving document: {e}")
                return None
        else:
            # No screenshots available, create document with just text
            doc = Document()
            doc.add_heading(sop_title, level=0)
            
            for clip_id, description in video_summary_data.items():
                doc.add_heading(f"Step {clip_id.split('clip')[1]}", level=1)
                doc.add_paragraph(description)
            
            try:
                doc.save(temp_output_path)
                logger.info("Generated the PDF/Word document (no screenshots)")
                return temp_output_path
            except Exception as e:
                logger.error(f"Error saving document: {e}")
                return None

def cleanup_temp_files(temp_dir, max_age_hours=24):
    """Clean up old temporary files"""
    current_time = datetime.now()
    for filename in os.listdir(temp_dir):
        file_path = os.path.join(temp_dir, filename)
        if os.path.isfile(file_path):
            file_age = current_time - datetime.fromtimestamp(os.path.getmtime(file_path))
            if file_age.total_seconds() > max_age_hours * 3600:
                os.remove(file_path)



