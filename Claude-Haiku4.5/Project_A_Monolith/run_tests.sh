#!/bin/bash
# Test execution script for Project A - Monolithic Implementation

set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo "======================================================================"
echo "Testing Project A - Monolithic Implementation"
echo "======================================================================"
echo ""

# Create logs directory
mkdir -p logs results

# Activate virtual environment
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Record start time
START_TIME=$(date +%s)
echo "Test execution started at: $(date)"

# Run pytest with coverage
echo ""
echo "Running unit and functional tests..."
python -m pytest tests/test_monolith.py -v --tb=short \
    --cov=src/tasks_service \
    --cov-report=term-missing \
    --cov-report=xml:results/coverage_pre.xml \
    2>&1 | tee logs/log_pre.txt

# Run unit test again to get JSON results format
echo ""
echo "Collecting detailed test results..."
python -m pytest tests/test_monolith.py --tb=short -v --json-report --json-report-file=results/results_pre.json 2>/dev/null || \
python -m pytest tests/test_monolith.py --tb=short -v 2>&1 | tee -a logs/log_pre.txt

# Record end time
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

echo ""
echo "======================================================================"
echo "Test execution completed at: $(date)"
echo "Duration: ${DURATION}s"
echo "======================================================================"

# Save timing info
echo $DURATION > results/time_pre.txt

echo ""
echo "Results saved to:"
echo "  - logs/log_pre.txt"
echo "  - results/coverage_pre.xml"
echo "  - results/time_pre.txt"
echo ""
