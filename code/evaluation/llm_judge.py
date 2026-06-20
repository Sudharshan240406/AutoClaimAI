"""
LLM-as-a-Judge Evaluation Module

Complements exact-match evaluation with semantic scoring across four dimensions:
1. Semantic Correctness   — issue_type and object_part alignment
2. Evidence Grounding     — justification supported by visual evidence
3. Decision Quality       — claim_status justified by available evidence
4. Fraud Detection        — risk_flags and fraud signal identification

Uses Gemini as the judge model. Falls back to a heuristic scorer when no API key.
"""

import os
import sys
import csv
import json
import re
from datetime import datetime

# Add parent for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

try:
    from dotenv import load_dotenv
    dotenv_path = os.path.join(os.path.dirname(parent_dir), ".env")
    load_dotenv(dotenv_path=dotenv_path)
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Semantic similarity tables for heuristic fallback
# ---------------------------------------------------------------------------

ISSUE_TYPE_GROUPS = {
    "crack": {"crack", "glass_shatter", "shatter"},
    "glass_shatter": {"crack", "glass_shatter", "shatter"},
    "dent": {"dent", "crushed_packaging"},
    "crushed_packaging": {"dent", "crushed_packaging"},
    "scratch": {"scratch", "scuff", "mark"},
    "broken_part": {"broken_part", "missing_part"},
    "missing_part": {"broken_part", "missing_part"},
    "torn_packaging": {"torn_packaging", "open_packaging"},
    "water_damage": {"water_damage", "stain"},
    "stain": {"stain", "water_damage"},
}

PART_GROUPS = {
    "front_bumper": {"front_bumper", "bumper"},
    "rear_bumper": {"rear_bumper", "bumper"},
    "windshield": {"windshield", "front_glass"},
    "screen": {"screen", "display", "lcd"},
    "package_corner": {"package_corner", "corner"},
    "package_side": {"package_side", "side"},
}


def _semantic_similarity(val_a, val_b, groups):
    """Returns 1.0 for exact match, 0.7 for same semantic group, 0.0 otherwise."""
    a, b = val_a.strip().lower(), val_b.strip().lower()
    if a == b:
        return 1.0
    group = groups.get(a, set())
    if b in group:
        return 0.7
    return 0.0


def _flags_overlap_score(expected_flags, predicted_flags):
    """Jaccard-style overlap for semicolon-delimited flag lists."""
    exp = set(f.strip().lower() for f in expected_flags.split(";") if f.strip() and f.strip().lower() != "none")
    pred = set(f.strip().lower() for f in predicted_flags.split(";") if f.strip() and f.strip().lower() != "none")
    if not exp and not pred:
        return 1.0
    if not exp or not pred:
        return 0.0
    intersection = exp & pred
    union = exp | pred
    return len(intersection) / len(union)


# ---------------------------------------------------------------------------
# Heuristic judge (no API required)
# ---------------------------------------------------------------------------

def heuristic_judge(reference, prediction):
    """
    Scores a single prediction against a reference using heuristic rules.
    Returns a dict with scores (0.0-1.0) for each dimension.
    """
    scores = {}

    # 1. Semantic Correctness
    issue_sim = _semantic_similarity(
        reference.get("issue_type", ""), prediction.get("issue_type", ""), ISSUE_TYPE_GROUPS
    )
    part_sim = _semantic_similarity(
        reference.get("object_part", ""), prediction.get("object_part", ""), PART_GROUPS
    )
    scores["semantic_correctness"] = round((issue_sim + part_sim) / 2.0, 2)

    # 2. Evidence Grounding (based on evidence_standard_met agreement + justification non-empty)
    esm_match = 1.0 if reference.get("evidence_standard_met", "").strip().lower() == prediction.get("evidence_standard_met", "").strip().lower() else 0.0
    has_reason = 1.0 if prediction.get("evidence_standard_met_reason", "").strip() else 0.0
    has_justification = 1.0 if prediction.get("claim_status_justification", "").strip() else 0.0
    scores["evidence_grounding"] = round((esm_match + has_reason + has_justification) / 3.0, 2)

    # 3. Decision Quality
    status_match = 1.0 if reference.get("claim_status", "").strip().lower() == prediction.get("claim_status", "").strip().lower() else 0.0
    severity_ref = reference.get("severity", "").strip().lower()
    severity_pred = prediction.get("severity", "").strip().lower()
    severity_match = 1.0 if severity_ref == severity_pred else (0.5 if severity_ref != "unknown" and severity_pred != "unknown" else 0.0)
    valid_match = 1.0 if reference.get("valid_image", "").strip().lower() == prediction.get("valid_image", "").strip().lower() else 0.0
    scores["decision_quality"] = round((status_match * 2 + severity_match + valid_match) / 4.0, 2)

    # 4. Fraud Detection Reasoning
    scores["fraud_detection"] = round(_flags_overlap_score(
        reference.get("risk_flags", ""), prediction.get("risk_flags", "")
    ), 2)

    # Composite
    weights = {
        "semantic_correctness": 0.25,
        "evidence_grounding": 0.20,
        "decision_quality": 0.35,
        "fraud_detection": 0.20,
    }
    scores["composite"] = round(sum(scores[k] * weights[k] for k in weights), 3)

    return scores


# ---------------------------------------------------------------------------
# LLM judge (Gemini-powered)
# ---------------------------------------------------------------------------

JUDGE_PROMPT_TEMPLATE = """You are an expert evaluator for insurance claim verification systems.

Compare the PREDICTION against the REFERENCE output for a damage claim. Score each dimension from 0.0 to 1.0.

## Reference
- claim_object: {ref_object}
- issue_type: {ref_issue}
- object_part: {ref_part}
- claim_status: {ref_status}
- risk_flags: {ref_flags}
- severity: {ref_severity}
- valid_image: {ref_valid}
- evidence_standard_met: {ref_esm}
- claim_status_justification: {ref_justification}

## Prediction
- claim_object: {pred_object}
- issue_type: {pred_issue}
- object_part: {pred_part}
- claim_status: {pred_status}
- risk_flags: {pred_flags}
- severity: {pred_severity}
- valid_image: {pred_valid}
- evidence_standard_met: {pred_esm}
- claim_status_justification: {pred_justification}

## User Claim Context
{user_claim}

## Scoring Dimensions
1. **semantic_correctness** (0.0-1.0): Is the predicted issue_type semantically consistent with the reference? Is object_part reasonable?
2. **evidence_grounding** (0.0-1.0): Is the justification supported by observable evidence? Does the explanation reference visual evidence?
3. **decision_quality** (0.0-1.0): Is claim_status justified by the available evidence? Is severity reasonable?
4. **fraud_detection** (0.0-1.0): Does the prediction correctly identify risk flags like wrong_object, stock image, claim_mismatch, insufficient evidence?

Return ONLY a raw JSON object with these exact keys:
{{"semantic_correctness": <float>, "evidence_grounding": <float>, "decision_quality": <float>, "fraud_detection": <float>, "reasoning": "<1-2 sentence explanation>"}}
"""


def llm_judge(reference, prediction):
    """
    Uses Gemini to semantically score a prediction against a reference.
    Falls back to heuristic_judge if API call fails.
    """
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        return heuristic_judge(reference, prediction)

    try:
        import google.generativeai as genai
        genai.configure(api_key=gemini_key)
        model = genai.GenerativeModel("gemini-2.5-flash")

        prompt = JUDGE_PROMPT_TEMPLATE.format(
            ref_object=reference.get("claim_object", ""),
            ref_issue=reference.get("issue_type", ""),
            ref_part=reference.get("object_part", ""),
            ref_status=reference.get("claim_status", ""),
            ref_flags=reference.get("risk_flags", ""),
            ref_severity=reference.get("severity", ""),
            ref_valid=reference.get("valid_image", ""),
            ref_esm=reference.get("evidence_standard_met", ""),
            ref_justification=reference.get("claim_status_justification", "")[:200],
            pred_object=prediction.get("claim_object", ""),
            pred_issue=prediction.get("issue_type", ""),
            pred_part=prediction.get("object_part", ""),
            pred_status=prediction.get("claim_status", ""),
            pred_flags=prediction.get("risk_flags", ""),
            pred_severity=prediction.get("severity", ""),
            pred_valid=prediction.get("valid_image", ""),
            pred_esm=prediction.get("evidence_standard_met", ""),
            pred_justification=prediction.get("claim_status_justification", "")[:200],
            user_claim=reference.get("user_claim", "")[:300],
        )

        response = model.generate_content(prompt)
        resp_text = response.text
        json_match = re.search(r"\{.*\}", resp_text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group(0))
            # Validate and clamp scores
            scores = {}
            for dim in ["semantic_correctness", "evidence_grounding", "decision_quality", "fraud_detection"]:
                val = float(result.get(dim, 0.0))
                scores[dim] = round(max(0.0, min(1.0, val)), 2)
            scores["reasoning"] = result.get("reasoning", "")
            # Compute composite
            weights = {"semantic_correctness": 0.25, "evidence_grounding": 0.20, "decision_quality": 0.35, "fraud_detection": 0.20}
            scores["composite"] = round(sum(scores[k] * weights[k] for k in weights), 3)
            return scores

    except Exception as e:
        print(f"  LLM judge failed, falling back to heuristic: {e}")

    return heuristic_judge(reference, prediction)


# ---------------------------------------------------------------------------
# Batch evaluation runner
# ---------------------------------------------------------------------------

def run_judge_evaluation(sample_csv_path, user_history_path, base_image_dir, report_output_path, use_llm=True):
    """
    Runs the full LLM-as-a-Judge evaluation pipeline on sample_claims.csv.
    Produces predictions via the main pipeline, then scores each against reference.
    """
    from main import process_single_claim, load_user_history

    print("=== LLM-as-a-Judge Evaluation ===")

    user_history = load_user_history(user_history_path)

    samples = []
    with open(sample_csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            samples.append(row)

    print(f"Evaluating {len(samples)} claims...")

    judge_fn = llm_judge if use_llm else heuristic_judge
    judge_mode = "LLM (Gemini)" if use_llm and os.environ.get("GEMINI_API_KEY") else "Heuristic"
    print(f"Judge mode: {judge_mode}")

    results = []
    dim_totals = {"semantic_correctness": 0.0, "evidence_grounding": 0.0, "decision_quality": 0.0, "fraud_detection": 0.0, "composite": 0.0}

    for i, row in enumerate(samples):
        pred = process_single_claim(row, user_history, base_image_dir)
        scores = judge_fn(row, pred)

        case_id = row.get("user_id", f"row_{i}")
        obj = row.get("claim_object", "")
        print(f"  [{case_id}/{obj}] sem={scores['semantic_correctness']:.2f} evi={scores['evidence_grounding']:.2f} dec={scores['decision_quality']:.2f} fraud={scores['fraud_detection']:.2f} -> composite={scores['composite']:.3f}")

        for dim in dim_totals:
            dim_totals[dim] += scores[dim]

        results.append({
            "user_id": case_id,
            "claim_object": obj,
            "scores": scores,
            "pred_status": pred.get("claim_status", ""),
            "ref_status": row.get("claim_status", ""),
            "pred_issue": pred.get("issue_type", ""),
            "ref_issue": row.get("issue_type", ""),
        })

    n = len(results)
    avg = {k: round(v / n, 3) for k, v in dim_totals.items()}

    print(f"\n--- Average Scores ({n} cases) ---")
    for dim, val in avg.items():
        print(f"  {dim:28s}: {val:.3f}")

    # Write report
    _write_judge_report(report_output_path, results, avg, judge_mode, n)
    return avg, results


def _write_judge_report(path, results, avg, judge_mode, n):
    """Writes the LLM-as-a-Judge evaluation report as markdown."""
    os.makedirs(os.path.dirname(path), exist_ok=True)

    ts = datetime.now().strftime("%Y-%m-%dT%H:%M %Z")

    lines = [
        "# LLM-as-a-Judge Evaluation Report\n",
        f"> **Generated:** {ts}  ",
        f"> **Judge Mode:** {judge_mode}  ",
        f"> **Cases Evaluated:** {n}\n",
        "---\n",
        "## Average Scores\n",
        "| Dimension | Weight | Score |",
        "| :--- | :---: | :---: |",
        f"| Semantic Correctness | 25% | **{avg['semantic_correctness']:.3f}** |",
        f"| Evidence Grounding | 20% | **{avg['evidence_grounding']:.3f}** |",
        f"| Decision Quality | 35% | **{avg['decision_quality']:.3f}** |",
        f"| Fraud Detection | 20% | **{avg['fraud_detection']:.3f}** |",
        f"| **Composite** | **100%** | **{avg['composite']:.3f}** |\n",
        "---\n",
        "## Per-Case Breakdown\n",
        "| User | Object | Semantic | Evidence | Decision | Fraud | Composite | Status Match |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for r in results:
        s = r["scores"]
        status_ok = "✅" if r["pred_status"].strip().lower() == r["ref_status"].strip().lower() else "❌"
        lines.append(
            f"| {r['user_id']} | {r['claim_object']} "
            f"| {s['semantic_correctness']:.2f} | {s['evidence_grounding']:.2f} "
            f"| {s['decision_quality']:.2f} | {s['fraud_detection']:.2f} "
            f"| {s['composite']:.3f} | {status_ok} |"
        )

    # Weak spots
    lines.append("\n---\n")
    lines.append("## Weakest Cases\n")
    sorted_results = sorted(results, key=lambda r: r["scores"]["composite"])
    for r in sorted_results[:5]:
        s = r["scores"]
        reasoning = s.get("reasoning", "")
        lines.append(f"- **{r['user_id']}** ({r['claim_object']}): composite={s['composite']:.3f}")
        if reasoning:
            lines.append(f"  - Judge: {reasoning}")
        lines.append(f"  - Predicted: issue=`{r['pred_issue']}` status=`{r['pred_status']}` | Reference: issue=`{r['ref_issue']}` status=`{r['ref_status']}`")

    lines.append("\n---\n")
    lines.append("## Methodology\n")
    lines.append("Traditional exact-match accuracy remains the primary metric. This LLM-as-a-Judge evaluation complements it by assessing:\n")
    lines.append("1. **Semantic Correctness** — Whether predicted issue types and parts are semantically reasonable even if not string-identical")
    lines.append("2. **Evidence Grounding** — Whether justifications reference observable visual evidence")
    lines.append("3. **Decision Quality** — Whether claim_status decisions are defensible given the evidence")
    lines.append("4. **Fraud Detection** — Whether risk flags correctly identify fraud patterns\n")
    lines.append("Weights: Decision Quality (35%) > Semantic Correctness (25%) > Evidence Grounding (20%) = Fraud Detection (20%)")
    lines.append("\n*Report generated automatically by the evaluation pipeline.*\n")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\nJudge report written to {path}")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    sample_csv = os.path.join(repo_root, "dataset", "sample_claims.csv")
    user_history_csv = os.path.join(repo_root, "dataset", "user_history.csv")
    report_output = os.path.join(repo_root, "code", "evaluation", "llm_judge_report.md")
    base_img = repo_root

    use_llm = "--heuristic" not in sys.argv
    run_judge_evaluation(sample_csv, user_history_csv, base_img, report_output, use_llm=use_llm)
