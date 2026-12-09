# Agentic AI session TA

Template repository for the BME 6120 Project 4 agentic AI session.

**Homework assignment (due Dec 8, 2026):** [docs/homework-before-session-2.md](docs/homework-before-session-2.md)

Opening a GitHub Codespace from this repo builds the dev container defined in
[`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json), so every student gets the
same environment:

- Python 3.12, with numpy, pandas, scipy, matplotlib, seaborn, statsmodels, scikit-learn and
  ipykernel (versions pinned in [`requirements.txt`](requirements.txt))
- Node.js
- Claude Code (`claude`)
- GitHub Copilot CLI (`copilot`)
- OpenAI Codex CLI (`codex`)
- Google Antigravity CLI (`agy`)

## Open a codespace

Click **Use this template → Create a new repository** to make your own copy. Then, in your copy,
click **Code → Codespaces → Create codespace on main**. Do not open a codespace on this repository
itself: you cannot push to it.

## Status

Draft. The dev container was test-built on Nov 16, 2026, and all four agent CLIs installed.
`requirements.txt` was added on Nov 18 and test-installed on Python 3.12. Still to add: R.

## Moore et al. PDAC analysis

The report analysis is collected in [`PDAC_analysis.ipynb`](PDAC_analysis.ipynb). It runs the
29-gene classifier recreation and the IPMN and pooled PDAC-stage differential-expression
analyses, then displays their tables and figures. The analysis scripts are in
[`Moore_cfRNA_inputs/`](Moore_cfRNA_inputs/) and [`PDAC_stage_expression/`](PDAC_stage_expression/).

From a Codespace opened at the repository root, open `PDAC_analysis.ipynb` and choose **Run All**.
The first analysis cell downloads the raw counts, normalized counts, and metadata using
[`download_moore_inputs.py`](download_moore_inputs.py). It stores data in a sibling
`Moore_cfRNA_inputs` directory, outside Git. To download inputs manually, run
`python3 download_moore_inputs.py` from the repository root. To use a different existing input
directory, set `MOORE_INPUTS` before starting Jupyter.

The notebook requires the packages pinned in `requirements.txt`; the Codespaces configuration
installs the Jupyter extension and `ipykernel`. Do not add downloaded count matrices or metadata
to the repository.
