import json
import os
import re
import logging

logger = logging.getLogger(__name__)

# Load the existing JSON data
def load_json(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)

# Combine the two JSON files
def combine_json_data(full_video_analysis, step_by_step):
    combined_data = {
        "video_analysis": full_video_analysis.get("response", ""),
        "structured_summary": step_by_step.get("steps", [])
    }
    return combined_data



# Function to get a combined step-by-step summary from Gemini
def get_combined_steps_from_gemini(full_video_analysis,step_by_step,gemini_model):
    combined_data = combine_json_data(full_video_analysis,step_by_step)
    
    # Format the structured summary as a string
    structured_summary = "\n".join([f"- {step}" for step in combined_data["structured_summary"]])
    
    # Get the total number of steps
    total_steps = len(combined_data["structured_summary"])
    
    combined_prompt = f"""
    **Video Analysis Results:**
    {combined_data["video_analysis"]}

    **Structured Video Summary:**
    {structured_summary}

    Please merge these summaries into exactly {total_steps} steps, ensuring that:
    1. All {total_steps} steps are included and numbered correctly
    2. Each step is written in present tense, active voice
    3. Avoid using phrases like "The user locates or the video shows or speaker says" like that instead instruct the user to do something. 
    4. Only direct instructions like click on this, open this, etc.
    5. Remove phrases like "Step X:" from the beginning of descriptions
    6. Keep technical details and specific paths/names when mentioned
    7. Include specific examples when provided
    
    Format the output as a JSON object with exactly {total_steps} steps where:
    - Keys must be "clip1" through "clip{total_steps}"
    - Values are concise, action-focused descriptions
    - Avoid starting with "Step X:" or "The video shows..." or the speaker says...
    - Use present tense, direct instructions like click on this, open this, etc.
    
    You must return exactly {total_steps} steps, no more and no less.
    """

    # Initialize the agent and send the prompt to Gemini
    response = gemini_model.run(combined_prompt)

    return response.content if response else None

# Function to clean and structure the response
def clean_and_structure_response(response):
    structured_response = {}
    
    # Remove unnecessary formatting markers
    response = response.strip().replace("```json", "").replace("```", "").strip()

    # Extract step-based content using regex
    step_pattern = re.compile(r"(clip\d+):\s*(.+?)(?=clip\d+:|$)", re.IGNORECASE | re.DOTALL)
    matches = step_pattern.findall(response)

    # Get the number of clips from step_by_step response
    num_clips = len(response.split('Step ')) - 1  # Subtract 1 for the initial split

    for i in range(1, num_clips + 1):
        clip_key = f"clip{i}"
        # Find matching description or use a default
        description = next(
            (desc.strip() for clip, desc in matches if clip.lower() == clip_key),
            f"Step {i} of the process"  # Default description if none found
        )
        structured_response[clip_key] = description.strip()

    # If regex extraction fails, try JSON parsing
    if not structured_response:
        try:
            structured_response = json.loads(response)
        except json.JSONDecodeError:
            logger.info("⚠️ Failed to parse response as JSON. Storing raw response.")

    return structured_response


# OUTPUT_JSON_FILE = "Final_combined.json"
# Save the structured response to a file
# def save_combined_response(structured_response):
#     with open(OUTPUT_JSON_FILE, "w", encoding="utf-8") as json_file:
#         json.dump(structured_response, json_file, indent=4, ensure_ascii=False)
#     print(f"✅ Combined video summary saved to {OUTPUT_JSON_FILE}")

# Main function to get combined steps and save the output
def process_and_save_combined_steps(full_video_analysis,step_by_step,gemini_model):
    response = get_combined_steps_from_gemini(full_video_analysis,step_by_step,gemini_model)

    if response:
        structured_response = clean_and_structure_response(response)
        # save_combined_response(structured_response)
        return structured_response
    else:
        logger.info("❌ No response received from Gemini.")


