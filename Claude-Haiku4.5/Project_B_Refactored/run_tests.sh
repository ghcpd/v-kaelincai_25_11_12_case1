#!/bin/bash
# Test execution script for Project B - Refactored Implementation

set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo "======================================================================"
echo "Testing Project B - Refactored Implementation"
echo "======================================================================"
echo ""

# Create logs and results directory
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
python -m pytest tests/integration/test_refactored.py -v --tb=short \
    --cov=src \
    --cov-report=term-missing \
    --cov-report=xml:results/coverage_post.xml \
    2>&1 | tee logs/log_post.txt

# Record end time
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

echo ""
echo "======================================================================"
echo "Test execution completed at: $(date)"
echo "Duration: ${DURATION}s"
echo "======================================================================"

# Save timing info
echo $DURATION > results/time_post.txt

echo ""
echo "Results saved to:"
echo "  - logs/log_post.txt"
echo "  - results/coverage_post.xml"
echo "  - results/time_post.txt"
echo ""
