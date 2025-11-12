# Project B - Refactored

This refactor splits the monolith into clear layers:
- api/ — Flask route handlers
- services/ — business logic
- repositories/ — DB layer and persistence
- scheduler/ — background scheduler logic
- utils/ — shared DTOs

Rationale:
- Each layer has a focused responsibility and can be tested in isolation.
- The repository pattern reduces coupling to the DB and enables mocking in tests.

Limitations:
- Scheduler uses a simple in-process loop; in production, move to a dedicated scheduler or background task queue.
- Tests use local SQLite and in-memory scheduler — they do not exercise external notification integrations.

