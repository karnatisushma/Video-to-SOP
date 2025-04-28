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
    
    if not clip_urls:
        logger.warning("No clip URLs provided for screenshot capture")
        return screenshot_paths
    
    for i, clip_url in enumerate(clip_urls):
        clip_number = i + 1
        temp_video = None
        temp_video_path = None
        
        try:
            # Create a temporary file to download the clip
            temp_video = tempfile.NamedTemporaryFile(delete=False, suffix=".mp4")
            temp_video_path = temp_video.name
            
            # Stream download to minimize memory usage
            try:
                with requests.get(clip_url, stream=True) as r:
                    r.raise_for_status()
                    for chunk in r.iter_content(chunk_size=8192):
                        temp_video.write(chunk)
                temp_video.close()
            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to download clip {clip_number}: {str(e)}")
                continue
            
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
                temp_img = None
                temp_img_path = None
                
                try:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                    ret, frame = cap.read()
                    if ret:
                        # Calculate the percentage based on the frame index
                        percentage = round((idx / frame_count) * 100)
                        
                        # Create temporary file for the screenshot
                        temp_img = tempfile.NamedTemporaryFile(delete=False, suffix=".jpg")
                        temp_img_path = temp_img.name
                        temp_img.close()
                        
                        # Save screenshot to temporary file
                        cv2.imwrite(temp_img_path, frame)
                        
                        try:
                            # Upload screenshot to GCS
                            screenshot_name = f"clip_{clip_number}_{percentage}%.jpg"
                            screenshot_blob = bucket.blob(f"{screenshots_folder}/{screenshot_name}")
                            screenshot_blob.upload_from_filename(temp_img_path)
                            
                            # Add GCS path to the list
                            screenshot_paths.append(f"{screenshots_folder}/{screenshot_name}")
                            
                            logger.info(f"Captured and uploaded screenshot: {screenshot_name}")
                        except Exception as upload_error:
                            logger.error(f"Failed to upload screenshot for clip {clip_number}: {str(upload_error)}")
                    else:
                        logger.warning(f"Failed to capture frame at index {idx} for clip {clip_number}")
                finally:
                    # Clean up temporary screenshot file
                    if temp_img_path and os.path.exists(temp_img_path):
                        try:
                            os.unlink(temp_img_path)
                        except Exception as e:
                            logger.error(f"Error cleaning up screenshot file: {str(e)}")
            
            cap.release()
        
        except Exception as e:
            logger.error(f"Error processing clip {clip_number}: {str(e)}")
        finally:
            # Clean up temporary video file
            if temp_video_path and os.path.exists(temp_video_path):
                try:
                    os.unlink(temp_video_path)
                except Exception as e:
                    logger.error(f"Error cleaning up video file: {str(e)}")
    
    return screenshot_paths


