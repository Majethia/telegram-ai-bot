#!/bin/bash

echo "==============================================="
echo "   Starting Telegram AI Bot"
echo "==============================================="
echo

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Check if .env exists
if [ ! -f ".env" ]; then
    echo
    echo "ERROR: .env file not found!"
    echo "Please run setup.py first or copy env_example.txt to .env"
    echo
    exit 1
fi

# Start the bot
echo
echo "Starting bot..."
echo "Press Ctrl+C to stop the bot"
echo
python main.py

