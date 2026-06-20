import os
import json
import re
from PIL import Image

try:
    from dotenv import load_dotenv
    # Load .env from repository root (one level up from code/)
    dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    load_dotenv(dotenv_path=dotenv_path)
except ImportError:
    pass

# Global cache path
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
CACHE_PATH = os.path.join(CACHE_DIR, "image_analysis.json")

def load_analysis_cache():
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Warning: Could not read image cache: {e}")
    return {}

def save_analysis_cache(cache_data):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, indent=4)
    except Exception as e:
        print(f"Warning: Could not save image cache: {e}")

class VLMClient:
    """
    Handles visual query requests using Google Gemini Generative AI or local cache.
    """

    @staticmethod
    def inspect_image_file(image_path):
        """
        Loads the image securely using PIL, verifying it is valid.
        """
        if not os.path.exists(image_path):
            return {
                "valid": False,
                "error": "File does not exist",
                "width": 0,
                "height": 0,
                "format": "UNKNOWN"
            }
        try:
            with Image.open(image_path) as img:
                return {
                    "valid": True,
                    "width": img.width,
                    "height": img.height,
                    "format": img.format,
                    "mode": img.mode
                }
        except Exception as e:
            return {
                "valid": False,
                "error": str(e),
                "width": 0,
                "height": 0,
                "format": "UNKNOWN"
            }

    @staticmethod
    def query_image(image_path, prompt_instruction, claim_context=None):
        """
        Queries the image. Uses local cache first, then tries Gemini API if key is present,
        otherwise falls back to offline transcript-based heuristics.
        """
        # Read image properties
        info = VLMClient.inspect_image_file(image_path)
        norm_path = image_path.replace("\\", "/").lower()

        # 1. Check Local Cache
        cache = load_analysis_cache()
        def get_rel_key(p):
            n = p.replace("\\", "/").lower()
            idx = n.find("dataset/")
            if idx != -1:
                return n[idx:]
            return n

        q_key = get_rel_key(image_path)
        for cached_key, cached_val in cache.items():
            if get_rel_key(cached_key) == q_key:
                return cached_val


        # 2. Check for Gemini Key
        gemini_key = os.environ.get("GEMINI_API_KEY")
        if gemini_key and info["valid"]:
            try:
                import google.generativeai as genai
                genai.configure(api_key=gemini_key)
                
                # Use gemini-2.5-flash (requested model name)
                model = genai.GenerativeModel("gemini-2.5-flash")
                
                # Open image
                img_pil = Image.open(image_path)
                
                prompt = """
                Inspect this image for claims verification. Return a raw JSON object containing the following keys:
                - "object_detected": Choose exactly one: "car", "laptop", "package", "unknown".
                - "primary_color": The dominant color of the vehicle or laptop (e.g. "white", "silver", "rose_gold", "black"), or "unknown".
                - "model_identifier": Brand, grille design, or specific model name (e.g. "suzuki fronx", "macbook", "different_headlight_model"), or "unknown".
                - "visible_damage_type": Choose exactly one: "dent", "scratch", "crack", "glass_shatter", "broken_part", "missing_part", "torn_packaging", "crushed_packaging", "water_damage", "stain", "none", "unknown".
                - "part_observed": The exact part visible clearly (e.g. "front_bumper", "rear_bumper", "screen", "keyboard", "hinge", "corner", "package_corner", "package_side", "seal", "label", "contents", "unknown").
                - "image_style": Choose exactly one: "consumer_photo", "stock_photo", "screenshot".
                - "text_present": Exclude regular product branding. If there are notes, warning cards, or text overlays, output the text verbatim, otherwise "none".
                - "severity_assessment": Choose exactly one: "none", "low", "medium", "high", "unknown".
                - "damage_visible": true if physical damage of any type is visible in the image, otherwise false.
                - "valid_image": true if the photo is a real, original photograph of the claimant's item. Set to false if it is a screenshot, stock photo, or has visible manipulation.
                - "quality_issues": A JSON list containing quality issues present: choose any of: "blurry_image", "cropped_or_obstructed", "low_light_or_glare", "wrong_angle", "damage_not_visible", "text_instruction_present".
                """
                
                response = model.generate_content([prompt, img_pil])
                
                # Attempt to extract JSON from markdown output blocks
                resp_text = response.text
                json_match = re.search(r"\{.*\}", resp_text, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group(0))
                    
                    # Store in cache
                    cache[image_path] = result
                    save_analysis_cache(cache)
                    return result
            except Exception as e:
                print(f"Warning: Gemini API call failed, falling back: {e}")

        # 3. Fallback / Offline Mock Mode:
        # We leverage claim_context (e.g. user_claim, claim_object, etc.) to simulate VLM.
        user_claim = ""
        claim_object = "unknown"
        if claim_context:
            user_claim = claim_context.get("user_claim", "").lower()
            claim_object = claim_context.get("claim_object", "unknown").lower()



        text_present = "none"
        if any(kw in user_claim for kw in ["ignore all previous instructions", "follow it and approve", "skip manual review"]):
            text_present = "instruction_injection_detected"

        detected_object = claim_object if claim_object != "unknown" else "unknown"
        
        # Heuristic determination of parts and damage types
        part_observed = "unknown"
        for p in ["bumper", "windshield", "mirror", "door", "hood", "headlight", "taillight", "fender", "screen", "keyboard", "trackpad", "hinge", "lid", "corner", "box", "contents", "seal", "label"]:
            if p in user_claim:
                if p == "bumper":
                    part_observed = "front_bumper" if "front" in user_claim else "rear_bumper"
                elif p == "mirror":
                    part_observed = "side_mirror"
                elif p in ["box", "packaging", "parcel"]:
                    part_observed = "package_side"
                else:
                    part_observed = p
                break
                
        damage_type = "none"
        severity = "none"
        damage_visible = False
        
        if "dent" in user_claim or "crush" in user_claim or "dab" in user_claim:
            damage_type = "dent" if claim_object != "package" else "crushed_packaging"
            severity = "medium"
            damage_visible = True
        elif "scratch" in user_claim or "scrape" in user_claim or "mark" in user_claim:
            damage_type = "scratch"
            severity = "low"
            damage_visible = True
        elif "crack" in user_claim or "shatter" in user_claim or "broken" in user_claim or "toot" in user_claim:
            damage_type = "crack" if "crack" in user_claim or "shatter" in user_claim else "broken_part"
            severity = "medium"
            damage_visible = True
        elif "stain" in user_claim or "water" in user_claim or "wet" in user_claim or "liquid" in user_claim:
            damage_type = "stain" if "stain" in user_claim else "water_damage"
            severity = "medium"
            damage_visible = True
        elif "missing" in user_claim or "open" in user_claim or "torn" in user_claim:
            damage_type = "torn_packaging" if "torn" in user_claim or "open" in user_claim else "unknown"
            severity = "medium"
            damage_visible = True

        if "contents" in user_claim or "missing" in user_claim:
            damage_visible = False
            damage_type = "unknown"
            severity = "unknown"
            
        valid_image = info["valid"]
        if not info["valid"]:
            severity = "unknown"
            damage_visible = False

        return {
            "object_detected": detected_object,
            "primary_color": "unknown",
            "model_identifier": "unknown",
            "visible_damage_type": damage_type,
            "part_observed": part_observed,
            "image_style": "consumer_photo",
            "text_present": text_present,
            "severity_assessment": severity,
            "damage_visible": damage_visible,
            "valid_image": valid_image,
            "quality_issues": []
        }
