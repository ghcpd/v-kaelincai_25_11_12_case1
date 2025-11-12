# Refactor Notes

Rationale:
- The legacy monolith mixed API handling, business rules, DB access, scheduling and notifications in a single file `tasks_service.py`.
- Refactor splits concerns into `api/`, `services/`, `repositories/`, `scheduler/`, and `utils/`.
- This reduces cyclomatic complexity and improves testability.

Risks & Mitigations:
- Shared mutable global state in monolith replaced with explicit scheduler queue and repository patterns.
- Timing differences in scheduled jobs: tests simulate timing with short delays.
- Behavioural regression due to parsing/legacy bugs (e.g., string -> list conversion) preserved for compatibility where needed and tested.

Testing:
- Both projects use the same `test_data.json` and harness scripts to produce comparable results.

