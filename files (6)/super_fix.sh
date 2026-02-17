#!/bin/bash
# SUPER FIX - Handles Python 3.13 venv setuptools issue

echo "🔧 Installing dependencies for Python 3.13..."
echo ""

# Step 1: Install setuptools (required for Python 3.13)
echo "📦 Installing setuptools..."
pip install --upgrade pip setuptools wheel
echo ""

# Step 2: Install core dependencies
echo "📦 Installing core dependencies..."
pip install pexpect colorama python-dotenv tiktoken
echo ""

# Step 3: Install compatible Aider
echo "📦 Installing Aider 0.16.0 (compatible with Python 3.13)..."
pip install aider-chat==0.16.0
echo ""

# Step 4: Verify everything
echo "🔍 Verifying installation..."
python -c "import pexpect; print('✅ pexpect installed')"
python -c "import aider; print('✅ aider installed')"
python -c "import colorama; print('✅ colorama installed')"
echo ""

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                    ✅ INSTALLATION COMPLETE                         ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""
echo "🚀 Ready to run automation!"
echo ""
echo "Next steps:"
echo "1. Set API key:    export OPENROUTER_API_KEY='your-key'"
echo "2. Run automation: python apex_sentinel_builder.py"
echo ""
