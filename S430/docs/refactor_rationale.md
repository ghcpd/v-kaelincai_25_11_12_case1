Refactor rationale:
- Break the monolith into clear layers: api, services, repositories, scheduler, utils.
- Use repository pattern to isolate DB access; scheduler is an independent component.

Risks and mitigations:
- DB schema changes should be migrated carefully.
- Scheduler timing differences; use integration tests to validate.
- Ensure idempotency by using unique task IDs and by atomic DB operations.

