import json
import os
from docx import Document
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import PIL.Image
import imagehash
import tempfile
import shutil
import logging
from datetime import datetime
from dotenv import load_dotenv
import win32com.client

load_dotenv()

logger = logging.getLogger(__name__)

def update_toc(doc_path):
    """
    Opens a Word document, updates the Table of Contents, and saves it.
    This requires pywin32 and Microsoft Word to be installed.
    """
    import pythoncom
    word = None
    try:
        # Initialize the COM library for this thread
        pythoncom.CoInitialize()
        
        # Create Word application instance
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        
        # Open the document
        doc = word.Documents.Open(os.path.abspath(doc_path))
        
        # Update all fields in the document (including the TOC)
        doc.Fields.Update()
        
        # Save and close
        doc.Close(SaveChanges=True)
        logger.info(f"Successfully updated TOC for {doc_path}")
        
    except Exception as e:
        logger.error(f"Failed to update TOC: {e}. Please ensure Word is installed and the document is not open in another program.")
        # If Word is not available, the TOC will not have page numbers.
        
    finally:
        if word:
            word.Quit()
        # Uninitialize the COM library
        pythoncom.CoUninitialize()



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

    document = Document()

    # 1. Add title and TOC placeholder
    document.add_heading(sop_title, level=1)
    # Add a bolded paragraph for the TOC title to avoid it appearing in the TOC
    p = document.add_paragraph()
    p.add_run('Table of Contents').bold = True
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # Add the TOC field
    paragraph = document.add_paragraph()
    run = paragraph.add_run()
    fldChar = OxmlElement('w:fldChar')
    fldChar.set(qn('w:fldCharType'), 'begin')
    run._r.append(fldChar)
    run = paragraph.add_run()
    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = r'TOC \o "2-3" \h \z \u' # Use level 2-3 for steps
    run._r.append(instrText)
    run = paragraph.add_run()
    fldChar = OxmlElement('w:fldChar')
    fldChar.set(qn('w:fldCharType'), 'separate')
    run._r.append(fldChar)
    run = paragraph.add_run()
    fldChar = OxmlElement('w:fldChar')
    fldChar.set(qn('w:fldCharType'), 'end')
    run._r.append(fldChar)

    # 2. Add a page break after TOC
    document.add_page_break()

    # 3. Add the main content
    with tempfile.TemporaryDirectory() as temp_screenshots_dir:
        from google.cloud import storage
        client = storage.Client()

        local_screenshot_paths = []
        if screenshot_paths:
            bucket_name = os.getenv('GCS_BUCKET_NAME')
            bucket = client.bucket(bucket_name)

            for gcs_path in screenshot_paths:
                blob = bucket.blob(gcs_path)
                local_path = os.path.join(temp_screenshots_dir, os.path.basename(gcs_path))
                try:
                    blob.download_to_filename(local_path)
                    local_screenshot_paths.append(local_path)
                except Exception as e:
                    logger.error(f"Failed to download {gcs_path}: {e}")

        for i, (clip_id, description) in enumerate(video_summary_data.items()):
            document.add_heading(f'Step {i+1}', level=2)
            document.add_paragraph(description)

            clip_number = clip_id.split('clip')[1]
            screenshot_filenames = find_screenshots_for_clip(clip_number, local_screenshot_paths)

            added_hashes = set()
            threshold = 2

            for path in screenshot_filenames:
                if os.path.exists(path):
                    try:
                        img = PIL.Image.open(path)
                        img_hash = imagehash.average_hash(img)
                        if not any((img_hash - h) < threshold for h in added_hashes):
                            added_hashes.add(img_hash)
                            document.add_picture(path, width=Inches(5.0), height=Inches(3.5))
                    except Exception as e:
                        logger.error(f"Error adding picture {path}: {e}")
                else:
                    logger.warning(f"Screenshot not found for {path}")

    # Save the final document
    try:
        document.save(temp_output_path)
        logger.info("Generated the Word document with TOC")
        
        # Update the TOC using Word
        absolute_path = os.path.abspath(temp_output_path)
        update_toc(absolute_path)
        
        return temp_output_path
    except Exception as e:
        logger.error(f"Error saving document with TOC: {e}")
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



