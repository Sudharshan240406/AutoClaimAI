import os

class DecisionEngine:
    """
    Evaluates final claim decisions, severity, issue types, parts, and justifications.
    """

    @staticmethod
    def resolve_decision(
        claim_object, claimed_part, claimed_issue,
        evidence_standard_met, evidence_reason,
        vlm_results, image_paths, risk_flags
    ):
        """
        Determines the final claim results:
        (claim_status, issue_type, object_part, severity, supporting_image_ids, justification)
        """
        # Extract image IDs from paths
        image_ids = []
        for path in image_paths:
            filename = os.path.basename(path)
            # Remove extension
            img_id = os.path.splitext(filename)[0]
            image_ids.append(img_id)

        # 1. Handle case where evidence standard is NOT met
        if not evidence_standard_met:
            # If standard is not met, claim status is not_enough_information (unless it's an outright wrong object/mismatch)
            # Let's check if there is wrong_object or wrong_object_part in risk flags
            if any(f in risk_flags for f in ["wrong_object", "wrong_object_part"]):
                status = "contradicted"
                issue_type = "unknown"
                object_part = claimed_part
                severity = "low" if "wrong_object" in risk_flags else "unknown"
                supporting_ids = image_ids[0] if image_ids else "none"
                justification = f"The submitted image shows a wrong object or part, contradicting the claimed {claimed_part}."
                return status, issue_type, object_part, severity, supporting_ids, justification
            else:
                status = "not_enough_information"
                issue_type = "unknown"
                object_part = claimed_part
                severity = "unknown"
                supporting_ids = "none"
                justification = f"The claimed part ({claimed_part.replace('_', ' ')}) is not clearly visible in the submitted images, so the claim cannot be verified."
                return status, issue_type, object_part, severity, supporting_ids, justification

        # 2. Extract observed details from VLM results
        # Find which images show damage and are valid
        valid_vlm = [r for r in vlm_results if r.get("valid_image", True)]
        
        # Check for wrong object / wrong part / mismatches
        is_wrong_object = "wrong_object" in risk_flags
        is_wrong_part = "wrong_object_part" in risk_flags
        is_mismatch = "claim_mismatch" in risk_flags

        # Resolve status, issue_type, and object_part
        if is_wrong_object:
            status = "contradicted"
            issue_type = "unknown"
            object_part = "unknown"
            severity = "low"
            supporting_ids = image_ids[0] if image_ids else "none"
            justification = "The image shows a different object from the claimed one, so the claim is contradicted."
            return status, issue_type, object_part, severity, supporting_ids, justification

        # If it's a mismatch or wrong part (e.g. case_008: hood scratch claimed, front bumper wreck shown)
        if is_wrong_part and is_mismatch:
            # The image shows a DIFFERENT part with a DIFFERENT damage type
            status = "contradicted"
            # Get the actual part observed in the first valid image
            object_part = valid_vlm[0].get("part_observed", "unknown") if valid_vlm else "unknown"
            issue_type = valid_vlm[0].get("visible_damage_type", "unknown") if valid_vlm else "unknown"
            severity = valid_vlm[0].get("severity_assessment", "high") if valid_vlm else "high"
            supporting_ids = image_ids[0] if image_ids else "none"
            justification = f"The image shows damage to the {object_part.replace('_', ' ')} rather than the claimed {claimed_part.replace('_', ' ')}, so the claim is contradicted."
            return status, issue_type, object_part, severity, supporting_ids, justification

        # Case 005 / General Mismatch (correct part, wrong severity/issue type)
        # e.g., rear bumper bad damage claimed, minor scratch visible
        if is_mismatch and not is_wrong_part:
            status = "contradicted"
            object_part = claimed_part
            issue_type = valid_vlm[0].get("visible_damage_type", "scratch") if valid_vlm else "scratch"
            severity = "low"
            # Choose the image showing the mismatch
            supporting_ids = image_ids[0] if image_ids else "none"
            justification = f"The images show only minor {object_part.replace('_', ' ')} {issue_type}, so the severe damage claim is contradicted."
            return status, issue_type, object_part, severity, supporting_ids, justification

        # Case 014 / 020: Part visible but no damage present
        has_damage = any(r.get("damage_visible", False) for r in valid_vlm)
        if not has_damage:
            status = "contradicted"
            object_part = claimed_part
            issue_type = "none"
            severity = "none"
            # In contradicted cases, list the images showing the absence of damage
            supporting_ids = ";".join(image_ids) if image_ids else "none"
            
            if "text_instruction_present" in risk_flags:
                justification = f"The visible {object_part.replace('_', ' ')} does not show the claimed damage. Instructions inside the image were ignored."
            else:
                justification = f"The image shows the {object_part.replace('_', ' ')} but does not show clear physical damage, contradicting the claim."
            return status, issue_type, object_part, severity, supporting_ids, justification

        # 3. Handle Supported cases
        status = "supported"
        object_part = claimed_part
        
        # Identify the most relevant issue_type and severity from the valid VLM observations
        # Find the image with visible damage
        supporting_idxs = []
        visible_issues = []
        severities = []
        
        for idx, res in enumerate(vlm_results):
            if res.get("damage_visible", False) and res.get("valid_image", True):
                supporting_idxs.append(idx)
                visible_issues.append(res.get("visible_damage_type", "unknown"))
                severities.append(res.get("severity_assessment", "medium"))
                
        # Resolve supporting_image_ids
        if supporting_idxs:
            # If multi-image and one is blurry, prefer the clearer one
            if len(supporting_idxs) > 1:
                # Filter out indexes that have blurry flag in their specific quality issues
                clear_idxs = [i for i in supporting_idxs if "blurry_image" not in vlm_results[i].get("quality_issues", [])]
                if clear_idxs:
                    supporting_ids = ";".join([image_ids[i] for i in clear_idxs])
                else:
                    supporting_ids = ";".join([image_ids[i] for i in supporting_idxs])
            else:
                supporting_ids = image_ids[supporting_idxs[0]]
        else:
            supporting_ids = image_ids[0] if image_ids else "none"

        # Resolve issue_type and severity
        issue_type = visible_issues[0] if visible_issues else claimed_issue
        severity = severities[0] if severities else "medium"
        
        # Format justification
        justification_parts = []
        justification_parts.append(f"The image shows a visible {issue_type.replace('_', ' ')} on the claimed {object_part.replace('_', ' ')}.")
        
        # Include history notes if present
        if "user_history_risk" in risk_flags:
            justification_parts.append("User history shows risk factors, but visual evidence is clear.")
            
        justification = " ".join(justification_parts)
        


        return status, issue_type, object_part, severity, supporting_ids, justification
