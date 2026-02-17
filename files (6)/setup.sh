#!/bin/bash
# Quick setup script for Apex Sentinel Automation

set -e

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║        APEX SENTINEL AUTOMATED BUILDER - SETUP                    ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""

# Check if in virtual environment
if [[ -z "$VIRTUAL_ENV" ]]; then
    echo "⚠️  WARNING: Not in a virtual environment"
    echo ""
    echo "   Creating virtual environment..."
    python3 -m venv venv
    echo "✅ Virtual environment created"
    echo ""
    echo "   Please activate it and run this script again:"
    echo "   source venv/bin/activate"
    echo "   bash setup.sh"
    echo ""
    exit 0
fi

echo "✅ Virtual environment active: $VIRTUAL_ENV"
echo ""

# Check Python version
echo "📋 Checking Python version..."
python_version=$(python --version 2>&1 | awk '{print $2}')
python_major=$(python -c 'import sys; print(sys.version_info.major)')
python_minor=$(python -c 'import sys; print(sys.version_info.minor)')
echo "   Found Python $python_version"

if [ "$python_major" -lt 3 ] || ([ "$python_major" -eq 3 ] && [ "$python_minor" -lt 10 ]); then
    echo "❌ Error: Python 3.10+ required"
    exit 1
fi
echo "✅ Python version OK"
echo ""

# Install base requirements
echo "📦 Installing base requirements..."
pip install --upgrade pip
pip install pexpect colorama python-dotenv tiktoken
echo "✅ Base requirements installed"
echo ""

# Install Aider with version detection
echo "📦 Installing Aider..."
if [ "$python_minor" -ge 13 ]; then
    echo "   Detected Python 3.13+ - Installing compatible Aider version..."
    echo ""
    echo "   ⚠️  NOTE: Aider 0.86+ requires Python <3.13"
    echo "   Options:"
    echo "   1. Use Aider 0.16.0 (older, stable)"
    echo "   2. Use Python 3.12 with venv for this project"
    echo "   3. Install latest aider from source (may be unstable)"
    echo ""
    read -p "   Choose option (1/2/3) [1]: " choice
    choice=${choice:-1}
    
    case $choice in
        1)
            echo "   Installing Aider 0.16.0..."
            pip install aider-chat==0.16.0
            ;;
        2)
            echo "   Please create a Python 3.12 virtual environment:"
            echo "   python3.12 -m venv venv_py312"
            echo "   source venv_py312/bin/activate"
            echo "   bash setup.sh"
            exit 0
            ;;
        3)
            echo "   Installing latest Aider from git..."
            pip install git+https://github.com/paul-gauthier/aider.git
            ;;
        *)
            echo "   Invalid choice, installing 0.16.0..."
            pip install aider-chat==0.16.0
            ;;
    esac
else
    echo "   Installing latest stable Aider..."
    pip install aider-chat
fi
echo "✅ Aider installed"
echo ""

# Check for API keys
echo "🔑 Checking API keys..."

api_keys_found=0

if [ -n "$OPENROUTER_API_KEY" ]; then
    echo "✅ OPENROUTER_API_KEY found"
    api_keys_found=1
fi

if [ -n "$OPENAI_API_KEY" ]; then
    echo "✅ OPENAI_API_KEY found"
    api_keys_found=1
fi

if [ -n "$ANTHROPIC_API_KEY" ]; then
    echo "✅ ANTHROPIC_API_KEY found"
    api_keys_found=1
fi

if [ $api_keys_found -eq 0 ]; then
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
fi
echo ""

# Verify Aider installation
echo "🔧 Verifying Aider installation..."
if ! command -v aider &> /dev/null; then
    echo "⚠️  Warning: aider command not found in PATH"
    echo "   This is normal in some installations."
    echo "   You can still run: python -m aider.main"
else
    aider_version=$(aider --version 2>&1 || echo "unknown")
    echo "✅ Aider installed: $aider_version"
fi
echo ""

# Create working directory
echo "📁 Setting up working directory..."
if [ ! -d "apex_sentinel" ]; then
    mkdir -p apex_sentinel
    cd apex_sentinel
    git init
    cd ..
    echo "✅ Created apex_sentinel directory and initialized git"
else
    echo "✅ apex_sentinel directory exists"
fi
echo ""

# Make automation script executable
echo "🔧 Making automation script executable..."
chmod +x apex_sentinel_builder.py 2>/dev/null || true
echo "✅ Script is executable"
echo ""

# Create .env template if it doesn't exist
if [ ! -f ".env" ] && [ $api_keys_found -eq 0 ]; then
    echo "📝 Creating .env template..."
    cat > .env << 'EOF'
# API Keys - Uncomment and fill in the one you're using
# OPENROUTER_API_KEY=sk-or-v1-xxxxx
# OPENAI_API_KEY=sk-xxxxx
# ANTHROPIC_API_KEY=sk-ant-xxxxx
EOF
    echo "✅ Created .env template"
    echo ""
fi

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                                                                    ║"
echo "║                    ✅ SETUP COMPLETE                                ║"
echo "║                                                                    ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""
echo "🚀 Next steps:"
echo ""

if [ $api_keys_found -eq 0 ]; then
    echo "1. Set your API key:"
    echo "   export OPENROUTER_API_KEY='your-key-here'"
    echo "   OR edit .env file and add your key"
    echo ""
    echo "2. Start the automation:"
else
    echo "1. Start the automation:"
fi
echo "   python apex_sentinel_builder.py"
echo ""
echo "3. Monitor progress:"
echo "   tail -f automation.log"
echo ""
echo "4. Go get coffee ☕ - it will take ~2 hours"
echo ""
echo "════════════════════════════════════════════════════════════════════"
