#!/bin/bash

# Ensure we are in the script's directory
cd "$(dirname "$0")"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Set PYTHONPATH to current directory so imports work
export PYTHONPATH=$PYTHONPATH:.

# Start Uvicorn server in the background
echo "--- INITIALIZING APEX SENTINEL ---"
uvicorn apex_sentinel.api.server:app --reload &
SERVER_PID=$!

# Wait a moment for the server to spin up
echo "Waiting for server to start..."
sleep 3

# Open the default web browser
echo "Opening Command Center..."
if which xdg-open > /dev/null; then
    xdg-open http://127.0.0.1:8001
elif which open > /dev/null; then
    open http://127.0.0.1:8001
elif which gnome-open > /dev/null; then
    gnome-open http://127.0.0.1:8001
else
    echo "Could not detect browser. Please open http://127.0.0.1:8000 manually."
fi

# Handle cleanup on exit (CTRL+C)
trap "kill $SERVER_PID" EXIT

# Keep the script running
wait $SERVER_PID
