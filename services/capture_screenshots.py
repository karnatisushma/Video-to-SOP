import cv2
import os
import tempfile
import requests
import numpy as np
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

def capture_screenshots(video_folder,clip_length):
    # Create a temporary directory for screenshots
    temp_screenshots_dir = tempfile.mkdtemp()
    
    video_files = [f for f in os.listdir(video_folder) if f.endswith(('.mp4', '.avi'))]
    
    for video_file in video_files:
        path = os.path.join(video_folder, video_file)
        cap = cv2.VideoCapture(path)
        
        if not cap.isOpened():
            print(f"Failed to open video {video_file}")
            continue
        
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if frame_count < 4:  # Check if the video is too short
            print(f"Video {video_file} is too short for meaningful frame capture.")
            continue
        
        if(clip_length == 10):
            frames_to_capture = [int(frame_count * 0.20), int(frame_count * 0.65)]
        elif(clip_length == 15):
            frames_to_capture = [int(frame_count * 0.15), int(frame_count * 0.55),int(frame_count * 0.90)]
        elif(clip_length == 20):
            frames_to_capture = [int(frame_count * 0.15), int(frame_count * 0.45),int(frame_count * 0.70),int(frame_count * 0.90)]

        
        for idx in frames_to_capture:
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            ret, frame = cap.read()
            if ret:
                # Calculate the percentage based on the frame index
                percentage = round((idx / frame_count) * 100)
                output_filename = f"{os.path.splitext(video_file)[0]}_{percentage}%.jpg"
                output_path = os.path.join(temp_screenshots_dir, output_filename)
                cv2.imwrite(output_path, frame)
                print(f"Saved {output_path}")
            else:
                print(f"Failed to capture frame at index {idx} for video {video_file}")
        
        cap.release()
    
    return temp_screenshots_dir

def capture_screenshots_from_urls(clip_urls, clip_length, bucket, screenshots_folder):
    """
    Capture screenshots from video clips directly from their GCS URLs
    
    Args:
        clip_urls: List of signed URLs for the clips in GCS
        clip_length: Length of each clip in seconds
        bucket: GCS bucket object
        screenshots_folder: Folder path in GCS to store screenshots
        
    Returns:
        List of screenshot paths in GCS
    """
    screenshot_paths = []
    
    for i, clip_url in enumerate(clip_urls):
        clip_number = i + 1
        
        # Create a temporary file to download the clip
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp_video:
            # Stream download to minimize memory usage
            with requests.get(clip_url, stream=True) as r:
                r.raise_for_status()
                for chunk in r.iter_content(chunk_size=8192):
                    temp_video.write(chunk)
            temp_video_path = temp_video.name
        
        try:
            cap = cv2.VideoCapture(temp_video_path)
            
            if not cap.isOpened():
                logger.warning(f"Failed to open video clip {clip_number}")
                continue
            
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            if frame_count < 4:  # Check if the video is too short
                logger.warning(f"Video clip {clip_number} is too short for meaningful frame capture.")
                continue
            
            # Determine frames to capture based on clip length
            if clip_length == 10:
                frames_to_capture = [int(frame_count * 0.20), int(frame_count * 0.65)]
            elif clip_length == 15:
                frames_to_capture = [int(frame_count * 0.15), int(frame_count * 0.55), int(frame_count * 0.90)]
            else:  # clip_length == 20
                frames_to_capture = [int(frame_count * 0.15), int(frame_count * 0.45), int(frame_count * 0.70), int(frame_count * 0.90)]
            
            for idx in frames_to_capture:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ret, frame = cap.read()
                if ret:
                    # Calculate the percentage based on the frame index
                    percentage = round((idx / frame_count) * 100)
                    
                    # Create temporary file for the screenshot
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as temp_img:
                        temp_img_path = temp_img.name
                    
                    # Save screenshot to temporary file
                    cv2.imwrite(temp_img_path, frame)
                    
                    # Upload screenshot to GCS
                    screenshot_name = f"clip_{clip_number}_{percentage}%.jpg"
                    screenshot_blob = bucket.blob(f"{screenshots_folder}/{screenshot_name}")
                    screenshot_blob.upload_from_filename(temp_img_path)
                    
                    # Add GCS path to the list
                    screenshot_paths.append(f"{screenshots_folder}/{screenshot_name}")
                    
                    logger.info(f"Captured and uploaded screenshot: {screenshot_name}")
                    
                    # Remove temporary screenshot file
                    os.unlink(temp_img_path)
                else:
                    logger.warning(f"Failed to capture frame at index {idx} for clip {clip_number}")
            
            cap.release()
        
        finally:
            # Clean up temporary video file
            os.unlink(temp_video_path)
    
    return screenshot_paths


