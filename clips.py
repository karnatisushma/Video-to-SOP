import os
import math
import whisper
import tempfile
import subprocess
import logging

logger = logging.getLogger(__name__)

def split_video(video_path, clip_nums,duration,clip_length):
    # Get video duration using FFmpeg
    # duration_cmd = ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', 
    #                '-of', 'default=noprint_wrappers=1:nokey=1', video_path]
    # duration = float(subprocess.check_output(duration_cmd).decode('utf-8').strip())
    
    # # Create a temporary directory
    temp_dir = tempfile.mkdtemp()
    # print(f'Created temporary directory: {temp_dir}')
    # print(f'Video duration: {duration} seconds')
    # Calculate the number of clips to create
    # num_clips = math.ceil(duration / clip_nums)
    #print(f'Number of clips:(clips.py) {num_clips}')
    # Split the video into clips using FFmpeg
    clips = []
    for i in range(clip_nums):
        start_time = i * clip_length
        end_time = min((i + 1) * clip_length, duration)
        clip_name = os.path.join(temp_dir, f'clip_{i+1}.mp4')
        
        # FFmpeg command for trimming
        ffmpeg_cmd = [
            'ffmpeg', '-i', video_path,
            '-ss', str(start_time),
            '-t', str(end_time - start_time),
            '-c', 'copy',  # Use stream copy for faster processing
            '-avoid_negative_ts', '1',
            clip_name
        ]
        
        subprocess.run(ffmpeg_cmd, capture_output=True)
        clips.append(clip_name)
        logger.info(f'Created clip: {clip_name}')
    
    return clips, temp_dir


