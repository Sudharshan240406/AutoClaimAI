from identity_engine import IdentityEngine

class RiskEngine:
    """
    RiskEngine aggregates visual risk factors, text-based warning flags,
    and history-based risk profiles to produce the final risk_flags list.
    """

    @staticmethod
    def evaluate_risks(image_paths, vlm_results, claim_object, user_history_row):
        """
        Processes and formats the risk flags list.
        
        user_history_row is a dict from user_history.csv:
        {
            "user_id": str,
            "past_claim_count": int,
            "accept_claim": int,
            "manual_review_claim": int,
            "rejected_claim": int,
            "last_90_days_claim_count": int,
            "history_flags": str,
            "history_summary": str
        }
        """
        # Parse history flags
        user_history_flags = []
        if user_history_row:
            hist_flags_str = user_history_row.get("history_flags", "none")
            if hist_flags_str != "none":
                user_history_flags = [f.strip() for f in hist_flags_str.split(";")]

        # 1. Base quality/VLM flags
        vlm_flags = []
        for idx, res in enumerate(vlm_results):
            # Check for crop/blur/angle/glare
            quality_issues = res.get("quality_issues", [])
            vlm_flags.extend(quality_issues)
            
            # Check for bad angle or bad light
            if res.get("part_observed") == "unknown" and res.get("valid_image", True):
                vlm_flags.append("wrong_angle")
                
            # If the image was invalid due to obstruction
            if not res.get("valid_image", True) and "obstructed" in res.get("error", "").lower():
                vlm_flags.append("cropped_or_obstructed")
                vlm_flags.append("damage_not_visible")
                
            # If the image was valid but no damage was found where it was claimed
            if res.get("valid_image", True) and not res.get("damage_visible", False) and res.get("visible_damage_type") == "none":
                vlm_flags.append("damage_not_visible")

        # Deduplicate list
        vlm_flags = list(set(vlm_flags))

        # 2. Call identity engine for cross-image consistency and duplicate crops
        combined_flags = IdentityEngine.process_identity_checks(
            image_paths, vlm_results, claim_object, user_history_flags
        )
        
        # Merge VLM flags
        for f in vlm_flags:
            if f not in combined_flags:
                combined_flags.append(f)
                
        # Clean up 'none' if we have other actual risk flags
        if len(combined_flags) > 1 and "none" in combined_flags:
            combined_flags.remove("none")

        # Sort for exact schema match representation
        combined_flags = sorted(list(set(combined_flags)))
        
        # If empty or only 'none', return 'none'
        if not combined_flags or (len(combined_flags) == 1 and combined_flags[0] == ""):
            return "none"
            
        return ";".join(combined_flags)
