import os
import tempfile
import subprocess
import logging
from google.cloud import storage
from urllib.parse import urlparse
import uuid
from datetime import timedelta

logger = logging.getLogger(__name__)

def split_video(video_url, clip_nums, duration, clip_length, bucket):
    """
    Split video into clips directly in Google Cloud Storage
    
    Args:
        video_url: Signed URL of the video in GCS
        clip_nums: Number of clips to create
        duration: Duration of the video in seconds
        clip_length: Length of each clip in seconds
        bucket: GCS bucket object
        
    Returns:
        List of clip URLs and None (no local directory)
    """
    # Extract job folder from video URL
    parsed_url = urlparse(video_url)
    path_parts = parsed_url.path.split('/')
    
    # Find the 'jobs' part in the path
    job_index = path_parts.index('jobs') if 'jobs' in path_parts else -1
    job_folder = '/'.join(path_parts[job_index:job_index+2]) if job_index >= 0 else f"jobs/{str(uuid.uuid4())}"
    
    clips_folder = f"{job_folder}/clips"
    clips = []
    
    # Create a temporary directory just for FFmpeg processing
    with tempfile.TemporaryDirectory() as temp_dir:
        # Download video temporarily for FFmpeg processing
        temp_video_path = os.path.join(temp_dir, "temp_input.mp4")
        
        # Download using wget or curl (more efficient for streaming)
        download_cmd = ['curl', '-s', '-o', temp_video_path, video_url]
        subprocess.run(download_cmd, check=True)
        
        for i in range(clip_nums):
            start_time = i * clip_length
            end_time = min((i + 1) * clip_length, duration)
            
            # Local temporary clip path
            temp_clip_path = os.path.join(temp_dir, f'clip_{i+1}.mp4')
            
            # FFmpeg command for trimming
            ffmpeg_cmd = [
                'ffmpeg', '-i', temp_video_path,
                '-ss', str(start_time),
                '-t', str(end_time - start_time),
                '-c', 'copy',  # Use stream copy for faster processing
                '-avoid_negative_ts', '1',
                temp_clip_path
            ]
            
            subprocess.run(ffmpeg_cmd, capture_output=True)
            
            # Upload clip to GCS
            clip_blob_path = f"{clips_folder}/clip_{i+1}.mp4"
            clip_blob = bucket.blob(clip_blob_path)
            clip_blob.upload_from_filename(temp_clip_path)
            
            # Generate signed URL for the clip
            clip_url = clip_blob.generate_signed_url(
                version="v4",
                expiration=timedelta(minutes=30),
                method="GET"
            )
            
            clips.append(clip_url)
            logger.info(f'Created and uploaded clip: {clip_blob_path}')
            
            # Remove temporary clip file
            os.remove(temp_clip_path)
    
    return clips, None  # Return None for temp_dir as we're not keeping it


