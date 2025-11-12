Evaluation of Prime, Secondary, Haiku, and GPT-5-mini on Feature & improvement — Refactor

This workspace contains two projects illustrating a refactor from a monolith to a layered architecture.

Prereqs:
- Python 3.10+
- bash (Git Bash or WSL) or run run_all.ps1

How to run:
1) Run full validation: `./run_all.sh` (or PowerShell `./run_all.ps1`).
2) After running, outputs: `results/aggregated_metrics.json`, `compare_report.md`.

Environment toggles:
- `MONOLITH_DB_PATH` - path to monolith DB (default monolith_tasks.db)
- `REFAC_DB_PATH` - path to refactored DB (default refactor_tasks.db)
- `use_mock_scheduler` - set to `true` to use scheduler placeholders (not currently implemented)

