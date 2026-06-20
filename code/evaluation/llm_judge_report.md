# LLM-as-a-Judge Evaluation Report

> **Generated:** 2026-06-19T22:12   
> **Judge Mode:** Heuristic  
> **Cases Evaluated:** 20

---

## Average Scores

| Dimension | Weight | Score |
| :--- | :---: | :---: |
| Semantic Correctness | 25% | **0.775** |
| Evidence Grounding | 20% | **0.918** |
| Decision Quality | 35% | **0.825** |
| Fraud Detection | 20% | **0.893** |
| **Composite** | **100%** | **0.844** |

---

## Per-Case Breakdown

| User | Object | Semantic | Evidence | Decision | Fraud | Composite | Status Match |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| user_001 | car | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_002 | car | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_004 | car | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_007 | car | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_005 | car | 1.00 | 1.00 | 0.50 | 0.33 | 0.691 | ❌ |
| user_006 | car | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_003 | car | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_008 | car | 0.00 | 0.67 | 0.25 | 0.75 | 0.372 | ❌ |
| user_009 | laptop | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_010 | laptop | 0.00 | 0.67 | 0.25 | 1.00 | 0.421 | ❌ |
| user_011 | laptop | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_012 | laptop | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_018 | laptop | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_020 | laptop | 1.00 | 1.00 | 1.00 | 0.67 | 0.934 | ✅ |
| user_015 | package | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_030 | package | 0.00 | 0.67 | 0.25 | 1.00 | 0.421 | ❌ |
| user_031 | package | 1.00 | 1.00 | 1.00 | 0.50 | 0.900 | ✅ |
| user_032 | package | 1.00 | 1.00 | 1.00 | 1.00 | 1.000 | ✅ |
| user_033 | package | 0.50 | 0.67 | 1.00 | 0.60 | 0.729 | ✅ |
| user_034 | package | 0.00 | 0.67 | 0.25 | 1.00 | 0.421 | ❌ |

---

## Weakest Cases

- **user_008** (car): composite=0.372
  - Predicted: issue=`unknown` status=`not_enough_information` | Reference: issue=`broken_part` status=`contradicted`
- **user_010** (laptop): composite=0.421
  - Predicted: issue=`unknown` status=`not_enough_information` | Reference: issue=`broken_part` status=`supported`
- **user_030** (package): composite=0.421
  - Predicted: issue=`unknown` status=`not_enough_information` | Reference: issue=`torn_packaging` status=`supported`
- **user_034** (package): composite=0.421
  - Predicted: issue=`unknown` status=`not_enough_information` | Reference: issue=`none` status=`contradicted`
- **user_005** (car): composite=0.691
  - Predicted: issue=`scratch` status=`supported` | Reference: issue=`scratch` status=`contradicted`

---

## Methodology

Traditional exact-match accuracy remains the primary metric. This LLM-as-a-Judge evaluation complements it by assessing:

1. **Semantic Correctness** — Whether predicted issue types and parts are semantically reasonable even if not string-identical
2. **Evidence Grounding** — Whether justifications reference observable visual evidence
3. **Decision Quality** — Whether claim_status decisions are defensible given the evidence
4. **Fraud Detection** — Whether risk flags correctly identify fraud patterns

Weights: Decision Quality (35%) > Semantic Correctness (25%) > Evidence Grounding (20%) = Fraud Detection (20%)

*Report generated automatically by the evaluation pipeline.*
