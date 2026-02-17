#!/bin/bash
# Quick setup script for Apex Sentinel Automation

set -e

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║        APEX SENTINEL AUTOMATED BUILDER - SETUP                    ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

# Check Python version
echo "📋 Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "   Found Python $python_version"

if ! python3 -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    echo "❌ Error: Python 3.10+ required"
    exit 1
fi
echo "✅ Python version OK"
echo ""

# Install requirements
echo "📦 Installing automation requirements..."
pip install -r automation_requirements.txt
echo "✅ Requirements installed"
echo ""

# Check for API keys
echo "🔑 Checking API keys..."

if [ -z "$OPENROUTER_API_KEY" ] && [ -z "$OPENAI_API_KEY" ] && [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "⚠️  Warning: No API keys found in environment"
    echo ""
    echo "   Set one of these:"
    echo "   export OPENROUTER_API_KEY='your-key'"
    echo "   export OPENAI_API_KEY='your-key'"
    echo "   export ANTHROPIC_API_KEY='your-key'"
    echo ""
    echo "   Or create a .env file:"
    echo "   echo 'OPENROUTER_API_KEY=your-key' > .env"
    echo ""
else
    echo "✅ API key found"
fi
echo ""

# Verify Aider installation
echo "🔧 Verifying Aider installation..."
if ! command -v aider &> /dev/null; then
    echo "❌ Error: Aider not found"
    echo "   Installing Aider..."
    pip install aider-chat
fi
echo "✅ Aider installed"
echo ""

# Create working directory
echo "📁 Setting up working directory..."
if [ ! -d "apex_sentinel" ]; then
    mkdir -p apex_sentinel
    cd apex_sentinel
    git init
    echo "✅ Created apex_sentinel directory and initialized git"
else
    echo "✅ apex_sentinel directory exists"
fi
echo ""

# Make automation script executable
echo "🔧 Making automation script executable..."
chmod +x apex_sentinel_builder.py
echo "✅ Script is executable"
echo ""

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║                    ✅ SETUP COMPLETE                                ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""
echo "🚀 Next steps:"
echo ""
echo "1. Set your API key (if not already set):"
echo "   export OPENROUTER_API_KEY='your-key-here'"
echo ""
echo "2. Start the automation:"
echo "   python apex_sentinel_builder.py"
echo ""
echo "3. Monitor progress:"
echo "   tail -f automation.log"
echo ""
echo "4. Go get coffee ☕ - it will take ~2 hours"
echo ""
echo "════════════════════════════════════════════════════════════════════"
