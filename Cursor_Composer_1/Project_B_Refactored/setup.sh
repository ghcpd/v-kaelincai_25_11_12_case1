#!/bin/bash
# Setup script for Project B - Refactored

echo "Setting up Project B - Refactored..."

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install requirements (none needed for this project)
echo "No external dependencies required for Project B"

# Create necessary directories
mkdir -p logs results data

echo "Setup complete for Project B"

