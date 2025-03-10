import json
import os
from docx import Document
from docx.shared import Inches
import PIL.Image
import imagehash

def load_json_data(filepath):
    """Utility function to load JSON data from a file."""
    with open(filepath, 'r') as file:
        return json.load(file)

def find_screenshots_for_clip(clip_number, screenshots_folder):
    """Find all screenshots for a given clip number in the specified folder."""
    prefix = f"clip_{clip_number}_"
    return [f for f in os.listdir(screenshots_folder) if f.startswith(prefix)]

def create_word_document(video_summary_data, screenshots_folder, output_file, sop_title):
    """
    Create a Word document with video summaries and screenshots.
    
    Args:
        video_summary_data (dict): Dictionary containing video clip summaries
        screenshots_folder (str): Path to the folder containing screenshots
        output_file (str): Name of the output Word document
        sop_title (str): Title of the SOP document
    """
    # Create temporary directory for storing the report
    temp_dir = os.path.join('static', 'temp_reports')
    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)
    
    # Create temporary output path
    temp_output_path = os.path.join(temp_dir, output_file)
    
    doc = Document()
    # Add the SOP title as the main heading
    doc.add_heading(sop_title, level=0)
    doc.add_heading('Standard Operating Procedure', level=1)

    # Iterate through each video clip description
    for clip_id, description in video_summary_data.items():
        doc.add_heading(f"Step {clip_id.split('clip')[1]}", level=1)
        doc.add_paragraph(description)

        clip_number = clip_id.split('clip')[1]
        screenshot_filenames = find_screenshots_for_clip(clip_number, screenshots_folder)

        added_hashes = []  # List to store hashes of added images
        threshold = 2  # Difference threshold for image similarity

        # Add screenshots if available and not similar to already added ones
        for filename in screenshot_filenames:
            path = os.path.join(screenshots_folder, filename)
            if os.path.exists(path):
                try:
                    img = PIL.Image.open(path)
                    img_hash = imagehash.average_hash(img)

                    if not any((img_hash - h) < threshold for h in added_hashes):
                        added_hashes.append(img_hash)
                        doc.add_picture(path, width=Inches(5.0), height=Inches(3.5))
                except Exception as e:
                    print(f"Error adding picture {path}: {e}")
            else:
                print(f"Screenshot not found for {path}")

    try:
        # Save the document to temporary location
        doc.save(temp_output_path)
        return temp_output_path
    except Exception as e:
        print(f"Error saving document: {e}")
        return None

    finally:
        # Clean up old temporary files
        cleanup_temp_files(temp_dir)

def cleanup_temp_files(temp_dir, max_age_hours=1):
    """Clean up old temporary files"""
    import time
    current_time = time.time()
    
    for filename in os.listdir(temp_dir):
        filepath = os.path.join(temp_dir, filename)
        # Remove files older than max_age_hours
        if os.path.getmtime(filepath) < current_time - (max_age_hours * 3600):
            try:
                os.remove(filepath)
            except Exception as e:
                print(f"Error removing old temp file {filepath}: {e}")



