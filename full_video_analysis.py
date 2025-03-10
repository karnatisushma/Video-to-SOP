import time
from pathlib import Path
from google.generativeai import upload_file, get_file
import logging

logger = logging.getLogger(__name__)


def analyze_video(video_path,gemini_model):
    try:
        # Upload and process video file
        processed_video = upload_file(video_path)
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
        logger.info(f"An error occurred during analysis: {error}")
        return None
    finally:
        # Clean up temporary video file
        Path(video_path).unlink(missing_ok=True)


