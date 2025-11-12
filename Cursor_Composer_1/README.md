# Tasks Service Refactoring Evaluation

This repository contains two complete, runnable Python projects demonstrating a behavior-preserving refactor from a monolithic implementation to a modular, layered architecture.

## Project Structure

```
.
├── Project_A_Monolith/          # Pre-refactor monolithic implementation
│   ├── src/
│   │   └── tasks_service.py     # Single 2000+ line file
│   ├── tests/
│   │   ├── test_monolith_functional.py
│   │   └── test_monolith_integration.py
│   ├── requirements.txt
│   ├── setup.sh
│   └── run_tests.sh
│
├── Project_B_Refactored/        # Post-refactor modular implementation
│   ├── src/
│   │   ├── api/                 # HTTP handlers
│   │   ├── services/           # Business logic
│   │   ├── repositories/        # Data access
│   │   ├── scheduler/          # Background jobs
│   │   ├── utils/              # Shared utilities
│   │   └── compat.py           # Compatibility layer
│   ├── tests/
│   │   ├── tests_unit/         # Unit tests
│   │   └── tests_integration/  # Integration tests
│   ├── requirements.txt
│   ├── setup.sh
│   └── run_tests.sh
│
├── test_data.json               # Canonical test cases
├── run_all.sh                   # Master test runner
├── compare_report.md            # Comparison report (generated)
└── README.md                    # This file
```

## Quick Start

### Prerequisites

- Python 3.8 or higher
- Bash shell (for running scripts)
- No external dependencies required (uses only Python standard library)

### Running Tests

#### Run All Tests and Generate Comparison Report

```bash
bash run_all.sh
```

This will:
1. Run Project A tests
2. Run Project B tests
3. Generate `compare_report.md` with comparison results

#### Run Individual Project Tests

**Project A:**
```bash
cd Project_A_Monolith
bash setup.sh
bash run_tests.sh
```

**Project B:**
```bash
cd Project_B_Refactored
bash setup.sh
bash run_tests.sh
```

## Project A - Monolith

### Overview

Project A is a monolithic implementation where all functionality is contained in a single `tasks_service.py` file (>2000 lines). It mixes:
- API request handling
- Business logic
- Database access
- Scheduling logic
- Notification management

### Key Characteristics

- **Single file**: All code in `tasks_service.py`
- **Global state**: Uses module-level variables for database connections, scheduler queue, etc.
- **Tight coupling**: Components are directly dependent on each other
- **Mixed concerns**: API, business logic, and data access are intertwined

### Testing

- Functional tests: Test external API behavior
- Integration tests: Test component interactions

## Project B - Refactored

### Overview

Project B refactors the monolith into a clean, layered architecture with clear separation of concerns:

- **API Layer** (`api/`): HTTP request handlers, response formatting
- **Service Layer** (`services/`): Business logic and orchestration
- **Repository Layer** (`repositories/`): Data access abstraction
- **Scheduler** (`scheduler/`): Background job management
- **Utils** (`utils/`): Shared utilities, validators, type definitions

### Key Improvements

1. **Separation of Concerns**: Each layer has a single responsibility
2. **Dependency Injection**: Components receive dependencies rather than creating them
3. **Type Annotations**: Comprehensive type hints using dataclasses
4. **Testability**: Unit tests with mocked dependencies, integration tests for full stack
5. **Maintainability**: Changes isolated to specific layers

### Architecture

```
API Layer (routes.py)
    ↓
Service Layer (task_service.py)
    ↓
Repository Layer (task_repo.py)  ←→  Database
    ↓
Scheduler (scheduler.py)  ←→  Background Jobs
```

## Test Data

The `test_data.json` file contains canonical test cases covering:

1. **Normal CRUD flows**: Create, read, update, delete operations
2. **Task duplication**: Preserving metadata, attachments, and scheduled notifications
3. **Edge cases**: Missing optional fields, long text fields, invalid types
4. **Failure modes**: Validation errors, not found scenarios
5. **Concurrency**: Simultaneous creates/updates

## Evaluation Criteria

### Functional Equivalence

Both projects must produce identical API responses and side effects for the same inputs. The test suite verifies this by running the same test cases against both implementations.

### Modularity

Project B demonstrates clear separation of concerns with distinct layers:
- API handlers don't contain business logic
- Business logic doesn't directly access the database
- Scheduler is isolated from other components

### Testability

- **Project A**: Primarily integration tests requiring full database setup
- **Project B**: Unit tests with mocked dependencies + integration tests

### Code Quality

- **Type annotations**: Project B uses comprehensive type hints
- **Code organization**: Modular structure vs. single large file
- **Cyclomatic complexity**: Reduced through separation of concerns

### Performance

Both implementations should have similar performance characteristics. The refactoring focuses on code organization, not optimization.

## Refactoring Rationale

### Why Repository Pattern?

The repository pattern abstracts data access, making it easier to:
- Swap database implementations
- Mock data access in tests
- Centralize query logic

### Why Service Layer?

The service layer encapsulates business logic, providing:
- Single place for business rules
- Easier to test business logic in isolation
- Clear API for the presentation layer

### Why Separate Scheduler?

Separating the scheduler:
- Makes background job logic testable
- Allows independent scaling
- Simplifies error handling and retry logic

## Potential Pitfalls and Mitigations

### Behavioral Regressions

**Risk**: Changes might introduce subtle behavior differences

**Mitigation**:
- Comprehensive test suite covering all scenarios
- Side-by-side comparison of outputs
- Staged rollout with feature flags

### Database Schema Migration

**Risk**: Production database may need migration

**Mitigation**:
- Schema is identical between projects
- Use database migration tools if schema changes needed
- Test migrations on staging first

### Timing Differences

**Risk**: Scheduler timing might differ slightly

**Mitigation**:
- Use same scheduling logic
- Test with time-based assertions
- Monitor in production

### Hidden Assumptions

**Risk**: Monolith might have undocumented assumptions

**Mitigation**:
- Thorough code review
- Integration tests covering edge cases
- Canary deployment to catch issues early

## Limitations

- **External integrations**: Third-party notification systems should be validated in staging
- **Performance profiling**: Both implementations should be profiled under load
- **Production deployment**: Requires careful migration planning

## Results

After running `run_all.sh`, check:

- `Project_A_Monolith/results/results_pre.json` - Project A test results
- `Project_B_Refactored/results/results_post.json` - Project B test results
- `compare_report.md` - Detailed comparison report

## Next Steps

1. **Increase test coverage**: Aim for >80% unit test coverage
2. **Add API documentation**: Generate OpenAPI/Swagger specs
3. **Performance testing**: Profile both implementations under load
4. **Production deployment**: Plan staged rollout with monitoring

## License

This is an evaluation project for demonstrating refactoring capabilities.

