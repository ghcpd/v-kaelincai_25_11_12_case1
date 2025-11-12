#!/bin/bash
# Setup script for Project A - Monolithic Implementation

set -e

echo "=== Setting up Project A (Monolithic) ==="

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

echo "=== Setup complete ==="
