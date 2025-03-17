import time
import requests
import tempfile
import os
from google.generativeai import upload_file, get_file
import logging

logger = logging.getLogger(__name__)

def analyze_video(video_url, gemini_model):
    """
    Analyze video directly from GCS URL
    
    Args:
        video_url: Signed URL of the video in GCS
        gemini_model: Gemini AI model instance
        
    Returns:
        Analysis results dictionary
    """
    temp_file = None
    try:
        # Unfortunately, Gemini API requires a file path, so we need to download temporarily
        # But we'll use a streaming approach to minimize memory usage
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as temp:
            temp_file = temp.name
            
            # Stream download to minimize memory usage
            with requests.get(video_url, stream=True) as r:
                r.raise_for_status()
                for chunk in r.iter_content(chunk_size=8192):
                    temp.write(chunk)
        
        # Upload and process video file with Gemini
        processed_video = upload_file(temp_file)
        while processed_video.state.name == "PROCESSING":
            time.sleep(1)
            processed_video = get_file(processed_video.name)

        # Prompt generation for analysis
        analysis_prompt = (
            f"""
            Analyze the uploaded video for content and context in detail.
            Respond to the following query using video insights and supplementary web research:
            Need summary of the video in detail.

            Provide a detailed, user-friendly, and actionable response.
            """
        )

        # AI agent processing
        response = gemini_model.run(analysis_prompt, videos=[processed_video])

        # Store results in JSON format
        results = {
            "response": response.content     
        }   

        # with open("full_video.json", "w", encoding="utf-8") as f:
        #     json.dump(results, f, indent=4)

        logger.info("Analysis complete")
        return results

    except Exception as error:
        logger.error(f"An error occurred during analysis: {error}")
        return None
    finally:
        # Clean up temporary video file
        if temp_file and os.path.exists(temp_file):
            os.unlink(temp_file)


