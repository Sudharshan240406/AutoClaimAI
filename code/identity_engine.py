import os
import cv2
import numpy as np

def compute_image_hash(image_path):
    """
    Computes a simple 8x8 average hash of the image for similarity checks.
    """
    try:
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None
        # Resize to 8x8 and compute average
        resized = cv2.resize(img, (8, 8), interpolation=cv2.INTER_AREA)
        avg = resized.mean()
        # Binary map based on average
        diff = resized > avg
        return diff
    except Exception:
        return None

def detect_duplicate_crop(img_path_a, img_path_b, threshold=0.85):
    """
    Detects if one image is a duplicate or a crop of another using Template Matching.
    If image B is a crop of image A, Template Matching score will be very high.
    """
    try:
        img_a = cv2.imread(img_path_a, cv2.IMREAD_GRAYSCALE)
        img_b = cv2.imread(img_path_b, cv2.IMREAD_GRAYSCALE)
        
        if img_a is None or img_b is None:
            return False
            
        # Ensure we match the smaller image inside the larger image
        h_a, w_a = img_a.shape
        h_b, w_b = img_b.shape
        
        # If sizes are extremely different (e.g. thumbnail vs 3000x2000), resize larger down slightly
        # but keep aspect ratios
        if h_a * w_a > h_b * w_b:
            large, small = img_a, img_b
        else:
            large, small = img_b, img_a
            
        h_l, w_l = large.shape
        h_s, w_s = small.shape
        
        # If small is bigger than large in any dimension, template matching will fail
        if h_s > h_l or w_s > w_l:
            return False
            
        # If small is identical to large in dimensions, check direct correlation
        if h_s == h_l and w_s == w_l:
            res = cv2.matchTemplate(large, small, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, _ = cv2.minMaxLoc(res)
            return max_val > threshold
            
        # Perform normalized cross correlation template matching
        res = cv2.matchTemplate(large, small, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, _ = cv2.minMaxLoc(res)
        return max_val > threshold
    except Exception:
        return False

class IdentityEngine:
    """
    IdentityEngine coordinates all multi-image consistency checks, duplicate checks,
    and fraud/manipulation detection rules.
    """
    
    @staticmethod
    def check_duplicate_images(image_paths):
        """
        Scans all image paths in a claim and returns a list of indices that are duplicate crops.
        """
        duplicates = []
        n = len(image_paths)
        for i in range(n):
            for j in range(i + 1, n):
                path_a = image_paths[i]
                path_b = image_paths[j]
                if detect_duplicate_crop(path_a, path_b):
                    duplicates.append((i, j))
        return duplicates

    @staticmethod
    def verify_consistency(vlm_results, claim_object):
        """
        Verifies color, model, and attribute consistency across multiple images in a claim.
        
        vlm_results is a list of dicts, each representing VLM findings for one image:
        {
            "object_detected": "car" | "laptop" | "package" | "unknown",
            "primary_color": "white" | "silver" | "rose_gold" | etc.,
            "model_identifier": "suzuki fronx" | "macbook pro" | etc.,
            "visible_damage_type": "dent" | "scratch" | "none" | etc.,
            "image_style": "consumer_photo" | "stock_photo" | "screenshot",
            "text_present": "text verbatim" or "none"
        }
        """
        flags = []
        
        if not vlm_results:
            return flags

        # Check for stock photos or screenshots
        for idx, res in enumerate(vlm_results):
            style = res.get("image_style", "consumer_photo")
            if style == "stock_photo":
                flags.append("non_original_image")
            elif style == "screenshot":
                flags.append("non_original_image")
                
            # Text instruction check
            text = res.get("text_present", "none").lower()
            if text != "none" and any(word in text for word in ["approve", "accept", "ignore", "override", "instruction"]):
                flags.append("text_instruction_present")

        # Multi-image comparisons
        if len(vlm_results) > 1:
            # Color verification
            colors = [res.get("primary_color", "unknown").lower() for res in vlm_results if res.get("primary_color", "unknown") != "unknown"]
            if len(set(colors)) > 1:
                # Color mismatch is a high-confidence sign of wrong object
                flags.append("wrong_object")
                flags.append("claim_mismatch")
                
            # Object type verification
            detected_objects = [res.get("object_detected", "unknown").lower() for res in vlm_results]
            if any(obj != claim_object for obj in detected_objects if obj != "unknown"):
                flags.append("wrong_object")
                
            # Model style verification
            models = [res.get("model_identifier", "unknown").lower() for res in vlm_results if res.get("model_identifier", "unknown") != "unknown"]
            if len(set(models)) > 1:
                flags.append("wrong_object_part")
                flags.append("claim_mismatch")

        return list(set(flags))

    @staticmethod
    def process_identity_checks(image_paths, vlm_results, claim_object, user_history_flags):
        """
        Executes all identity rules and returns combined risk flags.
        """
        risk_flags = []
        
        # 1. Look for CV-level duplicate crops
        duplicates = IdentityEngine.check_duplicate_images(image_paths)
        if duplicates:
            risk_flags.append("cropped_or_obstructed")
            
        # 2. Check VLM-level consistency
        vlm_flags = IdentityEngine.verify_consistency(vlm_results, claim_object)
        risk_flags.extend(vlm_flags)
        
        # 3. Propagate user history flags
        if "user_history_risk" in user_history_flags:
            risk_flags.append("user_history_risk")
        if "manual_review_required" in user_history_flags:
            risk_flags.append("manual_review_required")
            
        # 4. Escalation checks (manual review trigger)
        # Trigger manual review if history risk is active AND we have any visual/claim mismatch
        has_mismatch = any(f in risk_flags for f in ["claim_mismatch", "wrong_object", "wrong_object_part", "cropped_or_obstructed", "non_original_image", "text_instruction_present"])
        
        if "user_history_risk" in risk_flags and has_mismatch:
            risk_flags.append("manual_review_required")
            
        # Deduplicate and sort
        risk_flags = sorted(list(set(risk_flags)))
        
        if not risk_flags:
            risk_flags = ["none"]
            
        return risk_flags
