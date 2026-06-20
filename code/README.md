# HackerRank Orchestrate claims verification system (Codebase)

This folder contains the complete, runnable Python verification pipeline that evaluates claim transcripts, image files, user history risk, and evidence constraints to resolve insurance and warranty claims.

---

## 1. Directory Structure

```text
code/
├── main.py                     # Main terminal pipeline entry point
├── vlm_client.py               # Gemini Vision client with local cache and offline fallback
├── claim_extractor.py          # Chat transcript parser (Spanish/negation supported)
├── identity_engine.py          # Cross-image attribute verification & duplicate crop checks
├── evidence_engine.py          # Policy evidence standard mapping
├── risk_engine.py              # Quality check & user history risk aggregator
├── decision_engine.py          # Final claim resolution & justification formatter
├── cache/
│   └── image_analysis.json     # Cached visual observations for cost/latency reduction
└── evaluation/
    ├── main.py                 # Sibling evaluation entry point
    └── evaluation_report.md    # Sibling metrics report
```

---

## 2. Requirements & Setup

### Python Dependencies
Install the required dependencies:
```bash
pip install google-generativeai python-dotenv pillow pillow-avif-plugin opencv-python numpy
```

### Environment Configuration
The pipeline reads `GEMINI_API_KEY` from the environment. Place your key in a `.env` file at the repository root:
```text
GEMINI_API_KEY=your_actual_gemini_api_key_here
```

---

## 3. Usage Instructions

### 3.1 Run Predictions (claims.csv)
To run predictions on the test set and generate `output.csv` at the repository root:
```bash
python code/main.py
```
This will parse `dataset/claims.csv`, resolve claim decisions, and write a schema-valid `output.csv`.

### 3.2 Run Evaluation (sample_claims.csv)
To run the evaluation script and verify pipeline accuracy against the 20 development cases:
```bash
python code/evaluation/main.py
```
This generates aggregate metrics and outputs the results to `code/evaluation/evaluation_report.md`.

---

## 4. Pipeline Components

1.  **Claim Extractor:** Parses transcript turns from the end backward to extract the claimed part and issue, resolving dialect terms and Spanish translations.
2.  **VLM Client:** Utilizes `gemini-2.5-flash` with structured prompts. It loads images natively using PIL to auto-detect AVIF formats and caches all responses.
3.  **Identity Engine:** Runs `cv2.matchTemplate` to filter duplicate cropped submissions and verifies that color and model characteristics are consistent across multiple photos.
4.  **Evidence Engine:** Verifies that visual observations satisfy specific rules in `dataset/evidence_requirements.csv`.
5.  **Risk Engine:** Compiles quality flags, missing damage flags, and history risks.
6.  **Decision Engine:** Combines compliance and risk ratings to determine final claim status (`supported`, `contradicted`, `not_enough_information`), severity, supporting images, and justifications.

---

## 5. Offline Fault-Tolerance

If the grader environment lacks internet connectivity or an active API key, the VLM client catches the error and transitions to offline heuristic rules. This maintains system uptime and ensures valid, schema-compliant output files are generated.
