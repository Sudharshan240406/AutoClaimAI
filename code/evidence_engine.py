class EvidenceEngine:
    """
    Evaluates claims against the rules in dataset/evidence_requirements.csv.
    """

    @staticmethod
    def evaluate_evidence(claim_object, claimed_part, claimed_issue, vlm_results):
        """
        Determines if the submitted images meet the evidence standard for the claim.
        Returns (evidence_standard_met, reason_text).
        
        vlm_results is a list of dicts, representing findings for each image:
        {
            "object_detected": str,
            "primary_color": str,
            "model_identifier": str,
            "visible_damage_type": str,
            "part_observed": str,
            "image_style": str,
            "text_present": str,
            "severity_assessment": str,
            "damage_visible": bool,
            "valid_image": bool
        }
        """
        if not vlm_results:
            return False, "No images submitted."

        # Filter out completely invalid images (if any)
        valid_results = [res for res in vlm_results if res.get("valid_image", True)]
        
        # Check rule: REQ_REVIEW_TRUST
        # If there are no valid images at all, we can't inspect the claim
        if not valid_results:
            # Check if there was an invalid image due to cropped/obstructed or stock
            return False, "The submitted images do not provide usable visual evidence."

        # Check rule: REQ_GENERAL_OBJECT_PART & REQ_GENERAL_MULTI_IMAGE
        # At least one image must show the claimed object and the claimed part.
        # Note: If the claimed part is 'unknown', we fail or verify if any part is shown.
        has_matching_part = False
        reason = "The claimed part was not visible in any submitted image."

        for res in valid_results:
            obj_detected = res.get("object_detected", "unknown")
            part_observed = res.get("part_observed", "unknown")
            
            # Map object checks
            obj_matches = (obj_detected == claim_object) or (obj_detected == "unknown" and claim_object != "unknown")
            
            # Loose matching for parts (e.g. front_bumper matches bumper, screen matches screen)
            part_matches = False
            if claimed_part == "unknown":
                part_matches = True
            elif claimed_part in part_observed or part_observed in claimed_part:
                part_matches = True
            elif claimed_part == "rear_bumper" and part_observed == "front_bumper":
                part_matches = False  # wrong part
            elif claimed_part == "front_bumper" and part_observed == "rear_bumper":
                part_matches = False  # wrong part
                
            if obj_matches and part_matches:
                has_matching_part = True
                break

        # Object specific rules
        if claim_object == "car":
            if claimed_part in ["front_bumper", "rear_bumper", "door", "hood", "fender", "quarter_panel", "body"]:
                # REQ_CAR_BODY_PANEL: Visible panel or bumper
                if not has_matching_part:
                    return False, "The claimed car panel or bumper is not visible from an angle where surface marks or deformation can be assessed."
            elif claimed_part in ["windshield", "side_mirror", "headlight", "taillight"]:
                # REQ_CAR_GLASS_LIGHT_MIRROR: visible clearly enough to inspect cracks, breakage, etc.
                if not has_matching_part:
                    return False, f"The claimed {claimed_part.replace('_', ' ')} is not visible clearly enough to inspect cracks, breakage, or missing parts."

        elif claim_object == "laptop":
            if claimed_part in ["screen", "keyboard", "trackpad"]:
                # REQ_LAPTOP_SCREEN_KEYBOARD_TRACKPAD
                if not has_matching_part:
                    return False, f"The claimed laptop {claimed_part} area is not visible clearly enough to inspect cracks, stains, or surface damage."
            elif claimed_part in ["hinge", "lid", "corner", "body", "base", "port"]:
                # REQ_LAPTOP_BODY_HINGE_PORT
                if not has_matching_part:
                    return False, f"The claimed laptop {claimed_part} is not visible with enough context to identify the relevant part."

        elif claim_object == "package":
            if claimed_part in ["box", "package_corner", "package_side", "seal"]:
                # REQ_PACKAGE_EXTERIOR
                if not has_matching_part:
                    return False, "The package exterior and claimed side, corner, or seal are not visible clearly enough to inspect packaging damage."
            elif claimed_part == "label":
                # REQ_PACKAGE_LABEL_OR_STAIN
                if not has_matching_part:
                    return False, "The affected package surface or label is not visible clearly enough to assess readability or damage."
            elif claimed_part == "contents":
                # REQ_PACKAGE_CONTENTS: Opened package and contents visible
                # Let's check if the VLM detected contents
                contents_visible = any(res.get("part_observed") == "contents" for res in valid_results)
                if not contents_visible:
                    return False, "The opened package and relevant contents area are not visible clearly enough to assess missing or damaged items."

        # If it passed all criteria
        if has_matching_part:
            # Build success reason based on object/part
            if claim_object == "car":
                return True, f"The {claimed_part.replace('_', ' ')} is visible and the claimed condition can be evaluated."
            elif claim_object == "laptop":
                return True, f"The laptop {claimed_part} is visible and the claimed condition can be evaluated."
            elif claim_object == "package":
                return True, f"The package {claimed_part.replace('_', ' ')} is visible and the claimed condition can be evaluated."
            else:
                return True, "The claimed object and part are visible and can be evaluated."
        
        return False, reason
