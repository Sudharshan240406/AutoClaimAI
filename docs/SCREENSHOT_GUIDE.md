# Public Showcase Screenshot Guide: AutoClaimAI

This guide outlines the visual assets recommended for the `screenshots/` folder to make the GitHub README stand out to hiring managers and recruiters.

---

## 1. Recommended Showcase Images

### Screenshot 1: System Pipeline Architecture
* **Description:** A render of the system block architecture.
* **Source:** Convert the Mermaid block diagram in `ARCHITECTURE_RELEASE.md` into a visual diagram using Draw.io or Canva.
* **Why Include:** Visual assets immediately make repositories look professional and explain system design in seconds.

### Screenshot 2: Pipeline Execution Console Output
* **Description:** A clean capture of the terminal console running the main entry script.
* **Source:** Run `python code/main.py` in a terminal window and screenshot the logged print statements.
* **Why Include:** Confirms that the pipeline is runnable, functional, and fully configured.

### Screenshot 3: Evaluation Suite Benchmark Report
* **Description:** Capture of the console summary from the regression and LLM-as-a-Judge evaluations.
* **Source:** Run `python code/evaluation/main.py` and print the benchmark matrices.
* **Why Include:** Showcases AI engineering maturity and validation disciplines.

---

## 2. STRICT EXCLUSIONS (Do NOT Include)
To maintain security compliance and avoid licensing issues:

* **No Raw Dataset Images:** Do not capture the vehicle, package, or laptop damage photographs from `dataset/images/`.
* **No API Keys:** Never take screenshots showing terminal printouts or config screens containing the `GEMINI_API_KEY` string.
* **No Hackathon Cheat Sheets:** Do not include pictures of the generated PDF handbooks or interview notes.
* **No `output.csv` sheets:** Do not show screenshots of spreadsheet applications displaying the entire raw predictions sheet.
