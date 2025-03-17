import os
import time
import tempfile
import requests
from pathlib import Path
from google.generativeai import upload_file, get_file
import logging

logger = logging.getLogger(__name__)

def analyze_video_from_url(video_url, step_number, gemini_model):
    """
    Analyze a video clip directly from its GCS URL
    
    Args:
        video_url: Signed URL of the clip in GCS
        step_number: Step number for this clip
        gemini_model: Gemini AI model instance
        
    Returns:
        Analysis content string
    """
    temp_file = None
    try:
        # Unfortunately, Gemini API requires a file path, so we need to download temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp:
            temp_file = temp.name
            
            # Stream download to minimize memory usage
            with requests.get(video_url, stream=True) as r:
                r.raise_for_status()
                for chunk in r.iter_content(chunk_size=8192):
                    temp.write(chunk)
        
        processed_video = upload_file(temp_file)
        while processed_video.state.name == "PROCESSING":
            time.sleep(1)
            processed_video = get_file(processed_video.name)

        analysis_prompt = f"""
        This video is part of a step-by-step process. Ensure that it follows the correct sequence.
        Format the output as:
        
        Step {step_number}: <Summary of this video>

        Make sure to maintain logical continuity from the previous steps.
        """

        response = gemini_model.run(analysis_prompt, videos=[processed_video])
        return response.content

    except Exception as error:
        logger.info(f"❌ Error analyzing clip from URL: {error}")
        return None
    finally:
        # Clean up temporary video file
        if temp_file and os.path.exists(temp_file):
            os.unlink(temp_file)

def process_all_videos_from_urls(clip_urls, gemini_model):
    """
    Process all video clips from their GCS URLs
    
    Args:
        clip_urls: List of signed URLs for the clips in GCS
        gemini_model: Gemini AI model instance
        
    Returns:
        Dictionary with structured summary of all clips
    """
    results = []
    
    if not clip_urls:
        logger.info("❌ No video clip URLs provided.")
        return {"steps": []}

    logger.info(f"📂 Processing {len(clip_urls)} video clips from cloud storage.")

    for i, clip_url in enumerate(clip_urls):
        step_number = i + 1  # Start from step 1
        
        logger.info(f"🎬 Analyzing clip {step_number}")
        
        response = analyze_video_from_url(clip_url, step_number, gemini_model)

        if response:
            results.append(response)
            logger.info(f"✅ Analysis complete for clip {step_number}")
        else:
            logger.info(f"⚠️ No response received for clip {step_number}")

    # Return results in step-by-step format
    return {"steps": results}
