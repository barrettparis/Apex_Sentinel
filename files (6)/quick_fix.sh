#!/bin/bash
# One-line fix for Python 3.13 + Aider compatibility

echo "🔧 QUICK FIX - Installing compatible Aider for Python 3.13..."
echo ""

# Install dependencies
pip install --upgrade pip pexpect colorama python-dotenv tiktoken

# Install compatible Aider version
echo "Installing Aider 0.16.0 (compatible with Python 3.13)..."
pip install aider-chat==0.16.0

# Verify
python -c "import aider, pexpect; print('✅ All dependencies installed successfully!')"

echo ""
echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║                    ✅ FIX APPLIED                                   ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""
echo "🚀 Next steps:"
echo ""
echo "1. Set your API key:"
echo "   export OPENROUTER_API_KEY='your-key-here'"
echo ""
echo "2. Run the automation:"
echo "   python apex_sentinel_builder.py"
echo ""
echo "3. Monitor progress:"
echo "   tail -f automation.log"
echo ""
