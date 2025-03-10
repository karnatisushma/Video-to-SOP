import cv2
import os
import tempfile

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


