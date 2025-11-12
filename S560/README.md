# Evaluation of Prime, Secondary, Haiku, and GPT-5-mini on Feature & improvement — Refactor

This workspace contains two projects: Project_A_Monolith (the original monolithic implementation) and Project_B_Refactored (the refactored, modular implementation).

Each project includes source code, tests, and scripts.

How to run full evaluation:

- Run the master script from the repo root: ./run_all.sh

Outputs:
- results/aggregated_results.json
- compare_report.md (summary)

Notes:
- Project A contains a large, intentionally monolithic file at `Project_A_Monolith/src/tasks_service.py` (approx 10k lines) simulating a monolith with multiple concerns mixed.
- Project B has been refactored into layers: `api/`, `services/`, `repositories/`, `scheduler/`, and `utils/` with unit and integration tests.
- Use `generate_compare_report.py` to produce the comparison report if you don't have a Bash environment to run `run_all.sh`.

Limitations & Risks:
- The monolith includes many placeholder helper functions to increase file size; they are no-ops and exist for evaluation only.
- Some tests simulate DB failure using `SIMULATE_DB_FAILURE` environment variable - ensure environments are properly reloaded within tests.
- External dependencies (e.g., notification systems) are mocked or replaced by in-process tables for reproducibility.
- Performance metrics are basic; for deeper analysis, add profiling harnesses or load tests.

