import os
import subprocess
import logging
import io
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
    logger.info(f'Path parts: {path_parts}')
    
    # Find the 'jobs' part in the path
    job_index = path_parts.index('jobs') if 'jobs' in path_parts else -1
    job_folder = '/'.join(path_parts[job_index:job_index+2]) if job_index >= 0 else f"jobs/{str(uuid.uuid4())}"
    logger.info(f'Job folder: {job_folder}')

    clips_folder = f"{job_folder}/clips"
    clips = []
    
    for i in range(clip_nums):
        start_time = i * clip_length
        end_time = min((i + 1) * clip_length, duration)
        
        # Create blob path for this clip
        clip_blob_path = f"{clips_folder}/clip_{i+1}.mp4"
        clip_blob = bucket.blob(clip_blob_path)
        logger.info(f'Creating clip at {clip_blob_path}')
        
        # FFmpeg command for trimming and streaming output
        ffmpeg_cmd = [
            'ffmpeg', 
            '-i', video_url,  # Input directly from signed URL
            '-ss', str(start_time),
            '-t', str(end_time - start_time),
            '-c', 'copy',  # Use stream copy for faster processing
            '-avoid_negative_ts', '1',
            '-f', 'mp4',  # Force mp4 format
            '-movflags', 'frag_keyframe+empty_moov',  # Optimize for streaming
            'pipe:1'  # Output to stdout
        ]
        
        # Run FFmpeg and capture output
        logger.info(f'Running FFmpeg to create clip {i+1}')
        process = subprocess.Popen(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        stdout, stderr = process.communicate()
        
        if process.returncode != 0:
            logger.error(f'FFmpeg error: {stderr.decode()}')
            raise Exception(f"FFmpeg failed with error: {stderr.decode()}")
        
        # Upload directly from memory to GCS
        logger.info(f'Uploading clip data to {clip_blob_path}')
        clip_blob.upload_from_string(
            stdout,
            content_type='video/mp4'
        )
        
        # Generate signed URL for the clip
        clip_url = clip_blob.generate_signed_url(
            version="v4",
            expiration=timedelta(minutes=180),
            method="GET"
        )
        
        clips.append(clip_url)
        logger.info(f'Created and uploaded clip: {clip_blob_path}')
    
    return clips, None  # Return None for temp_dir as we're not keeping it


