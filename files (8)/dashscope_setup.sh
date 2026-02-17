#!/bin/bash
# ONE-COMMAND SETUP FOR DASHSCOPE USERS

echo "🚀 Setting up Apex Sentinel with DashScope (Qwen3-Max)..."
echo ""

# Install dependencies
echo "📦 Installing dependencies..."
pip install --upgrade pip setuptools wheel
pip install pexpect colorama python-dotenv tiktoken
pip install aider-chat==0.16.0
echo ""

# Create .env file for DashScope
echo "📝 Creating .env file..."
cat > .env << 'EOF'
# DashScope Configuration for Qwen3-Max
AIDER_MODEL=dashscope/qwen3-max
DASHSCOPE_API_KEY=your-api-key-here
DASHSCOPE_API_BASE=https://dashscope-us.aliyuncs.com/compatible-mode/v1
EOF

echo "✅ Created .env file"
echo ""

# Create apex_sentinel directory
if [ ! -d "apex_sentinel" ]; then
    mkdir -p apex_sentinel
    cd apex_sentinel
    git init
    cd ..
    echo "✅ Created apex_sentinel directory"
else
    echo "✅ apex_sentinel directory exists"
fi
echo ""

echo "╔════════════════════════════════════════════════════════════════════╗"
echo "║                    ✅ SETUP COMPLETE                                ║"
echo "╚════════════════════════════════════════════════════════════════════╝"
echo ""
echo "⚠️  IMPORTANT: Edit .env file and add your DashScope API key!"
echo ""
echo "   nano .env"
echo "   # Change: DASHSCOPE_API_KEY=your-api-key-here"
echo "   # To:     DASHSCOPE_API_KEY=sk-your-actual-key"
echo ""
echo "Then run:"
echo "   python apex_sentinel_builder.py --model dashscope/qwen3-max"
echo ""
