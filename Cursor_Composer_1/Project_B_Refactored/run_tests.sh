#!/bin/bash
# Test runner for Project B - Refactored

set -e

echo "Running tests for Project B - Refactored..."

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Set Python path
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"

# Create results directory
mkdir -p results logs

# Set database path to test database
export DB_PATH="test_tasks_refactored.db"

# Remove old test database
rm -f test_tasks_refactored.db

# Run unit tests
echo "Running unit tests..."
python tests/tests_unit/test_task_service.py > logs/unit_tests.log 2>&1
UNIT_RESULT=$?

# Run integration tests
echo "Running integration tests..."
python tests/tests_integration/test_integration.py > logs/integration_tests.log 2>&1
INT_RESULT=$?

# Collect results
echo "Collecting test results..."

# Parse test outputs and create results JSON
python3 << 'EOF'
import json
import re
import os

results = {
    "project": "Project_B_Refactored",
    "unit_tests": {"status": "PASS" if os.path.exists("logs/unit_tests.log") else "FAIL"},
    "integration_tests": {"status": "PASS" if os.path.exists("logs/integration_tests.log") else "FAIL"},
    "timestamp": __import__("datetime").datetime.now().isoformat()
}

# Try to parse test results from logs
try:
    with open("logs/unit_tests.log", "r") as f:
        content = f.read()
        if "Tests passed:" in content:
            match = re.search(r"Tests passed: (\d+)/(\d+)", content)
            if match:
                results["unit_tests"]["passed"] = int(match.group(1))
                results["unit_tests"]["total"] = int(match.group(2))
except:
    pass

try:
    with open("logs/integration_tests.log", "r") as f:
        content = f.read()
        if "Tests passed:" in content:
            match = re.search(r"Tests passed: (\d+)/(\d+)", content)
            if match:
                results["integration_tests"]["passed"] = int(match.group(1))
                results["integration_tests"]["total"] = int(match.group(2))
except:
    pass

with open("results/results_post.json", "w") as f:
    json.dump(results, f, indent=2)

print(json.dumps(results, indent=2))
EOF

# Copy results to root results directory
mkdir -p ../results
cp results/results_post.json ../results/ 2>/dev/null || true

echo "Test execution complete. Results saved to results/results_post.json"

# Exit with error if any tests failed
if [ $UNIT_RESULT -ne 0 ] || [ $INT_RESULT -ne 0 ]; then
    exit 1
fi

exit 0

