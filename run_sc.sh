#!/bin/bash
# Run security scanner script with proper Python environment

# Create virtual environment if it doesn't exist
if [ ! -d "venv_sc" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv_sc
fi

# Activate virtual environment
source venv_sc/bin/activate

# Install dependencies
pip install requests

# Run the script
python sc.py

# Deactivate virtual environment
deactivate

