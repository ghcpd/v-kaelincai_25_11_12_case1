# Refactor Experiment

This workspace contains two projects: Project_A_Monolith and Project_B_Refactored, plus shared test data and scripts.

Run the full validation pipeline:

./run_all.sh

This will run tests for Project A and Project B and produce compare_report.md

## How to run

- Ensure you have Python 3.10+ installed.
- Run `./run_all.sh` from the workspace root to execute full validation pipeline.

Outputs saved:
- `Project_A_Monolith/results` contains pre-refactor results
- `Project_B_Refactored/results` contains post-refactor results
- `results/aggregated_metrics.json` contains comparison metrics
- `compare_report.md` summary

