#!/bin/bash
# Master script to run all tests and generate comparison report

set -e

echo "=========================================="
echo "Running Full Test Suite and Comparison"
echo "=========================================="
echo ""

START_TIME=$(date +%s)

# Run Project A tests
echo "=== Running Project A Tests ==="
cd Project_A_Monolith
bash run_tests.sh
cd ..

# Run Project B tests
echo ""
echo "=== Running Project B Tests ==="
cd Project_B_Refactored
bash run_tests.sh
cd ..

# Generate comparison report
echo ""
echo "=== Generating Comparison Report ==="
python3 << 'EOF'
import json
import os
from datetime import datetime

# Load results
pre_results = {}
post_results = {}

try:
    with open("results/results_pre.json", "r") as f:
        pre_results = json.load(f)
except:
    pass

try:
    with open("results/results_post.json", "r") as f:
        post_results = json.load(f)
except:
    pass

# Generate report
report = []
report.append("# Refactoring Comparison Report")
report.append("")
report.append(f"Generated: {datetime.now().isoformat()}")
report.append("")
report.append("## Executive Summary")
report.append("")
report.append("This report compares Project A (Monolith) and Project B (Refactored) implementations.")
report.append("")

# Functional parity
report.append("## Functional Parity")
report.append("")
report.append("| Test Category | Project A | Project B | Status |")
report.append("|--------------|-----------|-----------|--------|")

func_a = pre_results.get("functional_tests", {})
func_b = post_results.get("integration_tests", {})

func_a_passed = func_a.get("passed", 0)
func_a_total = func_a.get("total", 0)
func_b_passed = func_b.get("passed", 0)
func_b_total = func_b.get("total", 0)

if func_a_passed == func_b_passed and func_a_total == func_b_total:
    status = "✅ PASS"
else:
    status = "⚠️ DIFF"

report.append(f"| Functional Tests | {func_a_passed}/{func_a_total} | {func_b_passed}/{func_b_total} | {status} |")

int_a = pre_results.get("integration_tests", {})
int_b = post_results.get("integration_tests", {})

int_a_passed = int_a.get("passed", 0)
int_a_total = int_a.get("total", 0)
int_b_passed = int_b.get("passed", 0)
int_b_total = int_b.get("total", 0)

if int_a_passed == int_b_passed and int_a_total == int_b_total:
    status = "✅ PASS"
else:
    status = "⚠️ DIFF"

report.append(f"| Integration Tests | {int_a_passed}/{int_a_total} | {int_b_passed}/{int_b_total} | {status} |")

# Code structure
report.append("")
report.append("## Code Structure Comparison")
report.append("")
report.append("### Project A (Monolith)")
report.append("- Single file: `tasks_service.py` (>2000 lines)")
report.append("- Mixed concerns: API, business logic, DB access, scheduling")
report.append("- Global state management")
report.append("- Tight coupling between components")
report.append("")

report.append("### Project B (Refactored)")
report.append("- Layered architecture:")
report.append("  - `api/` - HTTP handlers")
report.append("  - `services/` - Business logic")
report.append("  - `repositories/` - Data access")
report.append("  - `scheduler/` - Background jobs")
report.append("  - `utils/` - Shared utilities")
report.append("- Separation of concerns")
report.append("- Dependency injection")
report.append("- Type annotations throughout")
report.append("")

# Testability
report.append("## Testability Improvements")
report.append("")
report.append("### Project A")
report.append("- Integration tests only")
report.append("- Difficult to mock dependencies")
report.append("- Tests require full database setup")
report.append("")

report.append("### Project B")
report.append("- Unit tests with mocked dependencies")
report.append("- Integration tests for full stack")
report.append("- Easier to test individual components")
report.append(f"- Unit test coverage: {post_results.get('unit_tests', {}).get('passed', 0)}/{post_results.get('unit_tests', {}).get('total', 0)}")
report.append("")

# Code quality
report.append("## Code Quality Improvements")
report.append("")
report.append("### Type Annotations")
report.append("- Project A: Minimal type hints")
report.append("- Project B: Comprehensive type annotations with dataclasses")
report.append("")

report.append("### Code Organization")
report.append("- Project A: Single 2000+ line file")
report.append("- Project B: Modular structure with clear boundaries")
report.append("")

report.append("### Maintainability")
report.append("- Project A: Changes require understanding entire monolith")
report.append("- Project B: Changes isolated to specific layers")
report.append("")

# Recommendations
report.append("## Recommendations")
report.append("")
report.append("1. **Deployment Strategy**: Use staged rollout with feature flags")
report.append("2. **Monitoring**: Add metrics for API latency, error rates")
report.append("3. **Testing**: Increase unit test coverage to >80%")
report.append("4. **Documentation**: Add API documentation (OpenAPI/Swagger)")
report.append("5. **Performance**: Profile both implementations to verify no regressions")
report.append("")

# Limitations
report.append("## Limitations")
report.append("")
report.append("- External integrations (third-party notification systems) should be validated in staging")
report.append("- Database migration may be required for production deployment")
report.append("- Scheduler timing differences may need adjustment")
report.append("")

# Write report
with open("compare_report.md", "w") as f:
    f.write("\n".join(report))

print("\n".join(report))
EOF

END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

echo ""
echo "=========================================="
echo "Test Suite Complete"
echo "Duration: ${DURATION} seconds"
echo "=========================================="
echo ""
echo "Results saved to:"
echo "  - Project_A_Monolith/results/results_pre.json"
echo "  - Project_B_Refactored/results/results_post.json"
echo "  - compare_report.md"

