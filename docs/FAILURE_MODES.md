# System Failure Modes Report

This document audits the potential failure modes, performance limits, and operational risks of the Claims Verification system. It maps each risk category to its impact, existing mitigation strategies, and recommended future enhancements.

---

## 1. Known Weaknesses (Offline Dependency)

*   **Risk:** In offline/fallback mode (due to missing API key or network limits), the system must rely entirely on user transcripts rather than actual image pixels.
*   **Impact:** Customers submitting blank or irrelevant images can successfully claim damage if their chat description contains the matching keywords, resulting in false-positive approvals.
*   **Mitigation:** The system raises `manual_review_required` on claims containing historical risk indicators, minimizing automated payouts. If online, the Gemini VLM detects the absence of damage (`damage_not_visible`) and overrides the transcript.
*   **Future Improvement:** Train a small, lightweight edge classifier (e.g. MobileNet) that runs locally to check basic category structure (e.g. car vs. laptop vs. package) without requiring cloud APIs.

---

## 2. Gemini Quota and API Failures

*   **Risk:** The Gemini API key may exceed project limits (e.g. free tier limits of 15 requests per minute or daily caps) when processing large batch datasets.
*   **Impact:** API queries throw `429 Resource Exhausted` exceptions, causing the pipeline to miss visual validation on subsequent rows.
*   **Mitigation:** Built a robust exception-handling block in [vlm_client.py](file:///c:/Users/Admin/Downloads/hackerrank-orchestrate-june26/code/vlm_client.py) that catches 429 errors and falls back to transcript-based heuristics. Successful API outputs are cached in [image_analysis.json](file:///c:/Users/Admin/Downloads/hackerrank-orchestrate-june26/code/cache/image_analysis.json) to eliminate duplicate requests.
*   **Future Improvement:** Implement asynchronous execution with queue management, exponential backoff retries, and token-rate-limiting buckets to automatically space out requests.

---

## 3. Duplicate Detection Limitations (OpenCV Match Template)

*   **Risk:** Normalized cross-correlation template matching (`cv2.matchTemplate`) requires the duplicate crop to align horizontally/vertically without skew or rotation.
*   **Impact:** If a user rotates the cropped image, changes its color profile, or submits a heavily distorted version of the same photo, the correlation check may score below the `0.85` threshold, bypassing duplicate crop detection.
*   **Mitigation:** Assigned dimensions dynamically to ensure smaller images are templates. If template matching fails, the system propagates quality check flags.
*   **Future Improvement:** Implement feature-based matching using SIFT, ORB, or FLANN matcher. By analyzing keypoint feature vectors, the system can detect duplicates even if they are rotated, color-shifted, or warped.

---

## 4. Model Hallucination Risks

*   **Risk:** The Gemini VLM may hallucinate details not physically present (e.g., misidentifying glare reflections on a windshield as a crack, or reading product details incorrectly).
*   **Impact:** Valid claims might be rejected due to false-positive damage types, or claims might be flagged as mismatches based on hallucinated attributes.
*   **Mitigation:** The VLM prompt enforces strict, objective options for keys like `visible_damage_type`, `severity_assessment`, and `image_style`. Custom engines cross-reference VLM responses with user transcripts to verify consistency before final decisions.
*   **Future Improvement:** Implement a consensus validation method. For high-value claims, query the VLM twice with different temperature profiles or use two different models (e.g. Gemini and Claude) and verify that their outputs agree.

---

## 5. Wrong-Object Identification Risks

*   **Risk:** The VLM may fail to resolve brand models (e.g., classifying a generic silver laptop as a Macbook, or misidentifying a specific car bumper design).
*   **Impact:** Mismatching objects or parts might bypass the visual verification checks, allowing swap frauds to pass.
*   **Mitigation:** The [identity_engine.py](file:///c:/Users/Admin/Downloads/hackerrank-orchestrate-june26/code/identity_engine.py) checks primary colors and model identifiers across all claim images. If colors differ (e.g. silver vs. rose gold), it flags `wrong_object`, immediately blocking the claim.
*   **Future Improvement:** Build a downstream classification lookup database. Use model-specific vector embeddings of known product catalogs to verify brand designs.

---

## 6. Multilingual Ambiguity Risks

*   **Risk:** Customers may submit claims in multiple languages (e.g. Spanish, Hindi, or mixed colloquial dialects) containing complex negation structures (e.g., *"faro no roto"* / *"headlight not broken"*).
*   **Impact:** A naive keyword extractor may parse `"roto"` / `"broken"` and incorrectly assume the headlight is damaged, approving a contradicted claim.
*   **Mitigation:** The [claim_extractor.py](file:///c:/Users/Admin/Downloads/hackerrank-orchestrate-june26/code/claim_extractor.py) splits transcripts into individual turns and parses Spanish synonyms. In Spanish, negation checks are performed to ensure words are not incorrectly mapped as issues.
*   **Future Improvement:** Integrate a lightweight LLM text-processing step (e.g., using Gemini text-only parsing) to translate and structure the claim transcript before passing context to the visual engines.
