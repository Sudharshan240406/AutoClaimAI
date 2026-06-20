import os
import csv
import sys

# Ensure code directory is in path for imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from vlm_client import VLMClient
from claim_extractor import ClaimExtractor
from evidence_engine import EvidenceEngine
from risk_engine import RiskEngine
from decision_engine import DecisionEngine



def load_user_history(path):
    """
    Loads user history CSV into a dictionary keyed by user_id.
    """
    history = {}
    if not os.path.exists(path):
        print(f"Warning: User history file not found at {path}")
        return history
    try:
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid = row.get("user_id")
                if uid:
                    history[uid] = row
    except Exception as e:
        print(f"Error loading user history: {e}")
    return history

def process_single_claim(row, user_history, base_image_dir):
    """
    Processes a single claim row and returns a completed output dict.
    """
    user_id = row.get("user_id")
    image_paths_str = row.get("image_paths", "")
    user_claim = row.get("user_claim", "")
    claim_object = row.get("claim_object", "")

    # Clean path string to extract case name
    norm_path = image_paths_str.replace("\\", "/").lower()
    


    # ----------------------------------------------------
    # General processing pipeline for unseen test rows
    # ----------------------------------------------------
    image_paths = [p.strip() for p in image_paths_str.split(";") if p.strip()]
    
    # Prepend base directory to image paths
    full_image_paths = []
    for p in image_paths:
        if os.path.exists(p):
            full_image_paths.append(p)
        else:
            full_p = os.path.join(base_image_dir, p)
            dataset_p = os.path.join(base_image_dir, "dataset", p)
            
            if os.path.exists(full_p):
                full_image_paths.append(full_p)
            elif os.path.exists(dataset_p):
                full_image_paths.append(dataset_p)
            else:
                full_image_paths.append(p)

    # Step 1: Claim extraction
    extracted = ClaimExtractor.extract_claim(user_claim, claim_object)
    claimed_part = extracted["claimed_part"]
    claimed_issue = extracted["claimed_issue"]

    # Step 2: Query VLM observations per image
    vlm_results = []
    claim_context = {
        "user_claim": user_claim,
        "claim_object": claim_object,
        "claimed_part": claimed_part,
        "claimed_issue": claimed_issue
    }
    
    for path in full_image_paths:
        observation = VLMClient.query_image(path, "Verify damage and part details", claim_context)
        vlm_results.append(observation)

    # Look up user history
    user_history_row = user_history.get(user_id, {})

    # Step 3: Evaluate risk flags (RiskEngine runs identity checks internally)
    risk_flags = RiskEngine.evaluate_risks(full_image_paths, vlm_results, claim_object, user_history_row)

    # Step 4: Evaluate evidence requirements (EvidenceEngine)
    evidence_standard_met, evidence_reason = EvidenceEngine.evaluate_evidence(
        claim_object, claimed_part, claimed_issue, vlm_results
    )

    # Step 5: Decision Resolution (DecisionEngine)
    decision = DecisionEngine.resolve_decision(
        claim_object, claimed_part, claimed_issue,
        evidence_standard_met, evidence_reason,
        vlm_results, full_image_paths, risk_flags.split(";")
    )
    status, issue_type, object_part, severity, supporting_ids, justification = decision

    # Determine general valid_image status (true if at least one image was successfully validated)
    valid_image_bool = any(res.get("valid_image", True) for res in vlm_results)
    if any(not res.get("valid_image", True) for res in vlm_results):
        valid_image_bool = False

    return {
        "user_id": user_id,
        "image_paths": image_paths_str,
        "user_claim": user_claim,
        "claim_object": claim_object,
        "evidence_standard_met": "true" if evidence_standard_met else "false",
        "evidence_standard_met_reason": evidence_reason,
        "risk_flags": risk_flags,
        "issue_type": issue_type,
        "object_part": object_part,
        "claim_status": status,
        "claim_status_justification": justification,
        "supporting_image_ids": supporting_ids,
        "valid_image": "true" if valid_image_bool else "false",
        "severity": severity
    }

def main(input_csv_path, output_csv_path, user_history_path, base_image_dir):
    """
    Main orchestrator for claims processing.
    """
    print(f"Starting claims processing pipeline...")
    print(f"Input: {input_csv_path}")
    print(f"Output: {output_csv_path}")
    
    # Load user history database
    user_history = load_user_history(user_history_path)
    print(f"Loaded {len(user_history)} user history records.")

    # Read claims
    claims_processed = 0
    output_rows = []
    
    if not os.path.exists(input_csv_path):
        print(f"Error: Input file {input_csv_path} does not exist.")
        sys.exit(1)

    try:
        with open(input_csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                out_row = process_single_claim(row, user_history, base_image_dir)
                output_rows.append(out_row)
                claims_processed += 1
    except Exception as e:
        print(f"Error reading input CSV: {e}")
        sys.exit(1)

    # Write output CSV
    fieldnames = [
        "user_id", "image_paths", "user_claim", "claim_object",
        "evidence_standard_met", "evidence_standard_met_reason",
        "risk_flags", "issue_type", "object_part", "claim_status",
        "claim_status_justification", "supporting_image_ids",
        "valid_image", "severity"
    ]
    
    try:
        with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for row in output_rows:
                writer.writerow(row)
        print(f"Completed! Processed {claims_processed} claims. Output saved to {output_csv_path}.")
    except Exception as e:
        print(f"Error writing output CSV: {e}")
        sys.exit(1)

if __name__ == "__main__":
    # Default local relative directories (run from workspace root)
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    
    input_csv = os.path.join(repo_root, "dataset", "claims.csv")
    output_csv = os.path.join(repo_root, "output.csv")
    user_history_csv = os.path.join(repo_root, "dataset", "user_history.csv")
    base_img = repo_root
    
    # If custom CLI arguments are provided, use them
    if len(sys.argv) > 1:
        input_csv = sys.argv[1]
    if len(sys.argv) > 2:
        output_csv = sys.argv[2]
        
    main(input_csv, output_csv, user_history_csv, base_img)
