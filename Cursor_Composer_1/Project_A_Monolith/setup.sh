#!/bin/bash
# Setup script for Project A - Monolith

echo "Setting up Project A - Monolith..."

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install requirements (none needed for this project)
echo "No external dependencies required for Project A"

# Create necessary directories
mkdir -p logs results data

echo "Setup complete for Project A"

