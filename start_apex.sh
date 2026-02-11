#!/bin/bash

# Ensure we are in the script's directory
cd "$(dirname "$0")"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Set PYTHONPATH to current directory so imports work
export PYTHONPATH=$PYTHONPATH:.

# Find an available port starting from 8000
echo "Finding available port..."
PORT=$(python3 -c '
import socket
port = 8000
while True:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", port))
            print(port)
            break
    except OSError:
        port += 1
')
echo "Selected port: $PORT"

# Start Uvicorn server in the background
echo "--- INITIALIZING APEX SENTINEL ---"
uvicorn apex_sentinel.api.server:app --reload --port $PORT &
SERVER_PID=$!

# Wait a moment for the server to spin up
echo "Waiting for server to start..."
sleep 3

# Open the default web browser
echo "Opening Command Center..."
URL="http://127.0.0.1:$PORT"
if which xdg-open > /dev/null; then
    xdg-open "$URL"
elif which open > /dev/null; then
    open "$URL"
elif which gnome-open > /dev/null; then
    gnome-open "$URL"
else
    echo "Could not detect browser. Please open $URL manually."
fi

# Handle cleanup on exit (CTRL+C)
trap "kill $SERVER_PID" EXIT

# Keep the script running
wait $SERVER_PID
