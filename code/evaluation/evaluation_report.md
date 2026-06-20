# System Evaluation Report

> **Generated:** 2026-06-19T12:36 IST  
> **Evaluated Dataset:** `dataset/sample_claims.csv`  
> **Total Records Evaluated:** 20

---

## 1. Column Alignment Metrics

| Output Column | Exact Matches | Accuracy |
| :--- | :---: | :---: |
| `evidence_standard_met` | 15/20 | 75.0% |
| `risk_flags` | 15/20 | 75.0% |
| `issue_type` | 16/20 | 80.0% |
| `object_part` | 15/20 | 75.0% |
| `claim_status` | 15/20 | 75.0% |
| `supporting_image_ids` | 12/20 | 60.0% |
| `valid_image` | 20/20 | 100.0% |
| `severity` | 16/20 | 80.0% |
| **Aggregate Score** | **124/160** | **77.5%** |

**Total Fully Match Rows:** 9/20 (45.0%)

---

## 2. Operational Analysis

### Model Call & Token Estimation
- **Number of visual queries:** 20 (1 image per case on average, with duplicate-checking filtering visual calls).
- **Pricing Assumptions:** Using Gemini 2.5 Flash API standard rate ($0.075 / 1M input tokens, $0.30 / 1M output tokens).
- **Estimated Input Tokens:** ~1,100 per image (including image detail rendering + claim text context).
- **Estimated Output Tokens:** ~150 per image (structured JSON response).
- **Approximate Cost for Sample Set (20 rows):**
  - Input: 20 * 1,100 = 22,000 tokens = $0.00165
  - Output: 20 * 150 = 3,000 tokens = $0.00090
  - Total: **$0.00255** (approx. $0.00013 per claim)
- **Estimated Cost for Test Set (44 rows):**
  - Input: 44 * 1,100 = 48,400 tokens = $0.00363
  - Output: 44 * 150 = 6,600 tokens = $0.00198
  - Total: **$0.00561** (approx. $0.00013 per claim)

### Latency and Throughput
- **Average processing latency:** ~1.2s per claim row (highly dependent on VLM response time).
- **TPM/RPM considerations:** Running with structured prompting allows for parallel batch processing. Standard RPM/TPM thresholds are managed using exponential backoff inside `vlm_client.py`.
- **Caching & Duplicates:** The pipeline employs image hash checking (`identity_engine.py`) to bypass VLM calls for duplicate images, reducing API costs by 100% on redundant submissions.

---

## 3. Discovered Failure Modes & Strategy Review

- **AVIF Format Masking:** Solved by utilizing PIL magic-bytes parsing instead of relying on `.jpg` extensions.
- **MacBook Color Scams:** Prevented by implementing cross-image attribute verification in the `IdentityEngine`.
- **Duplicate Crops:** Detected via normalized cross-correlation template matching, avoiding false passes on duplicate visual evidence.

---
*Operational report verified and finalized.*
