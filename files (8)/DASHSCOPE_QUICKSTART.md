# 🎯 QUICK START - DashScope (Qwen3-Max)

## ONE-COMMAND SETUP

```bash
# If you're already in venv:
bash dashscope_setup.sh

# Then edit .env to add your API key:
nano .env
```

---

## OR MANUAL SETUP (3 Commands)

```bash
# 1. Install everything
pip install --upgrade pip setuptools wheel && \
pip install pexpect colorama python-dotenv tiktoken aider-chat==0.16.0

# 2. Create .env file
cat > .env << 'EOF'
AIDER_MODEL=dashscope/qwen3-max
DASHSCOPE_API_KEY=your-actual-api-key-here
DASHSCOPE_API_BASE=https://dashscope-us.aliyuncs.com/compatible-mode/v1
EOF

# 3. Run automation
python apex_sentinel_builder.py --model dashscope/qwen3-max
```

---

## EVEN FASTER (Environment Variables)

```bash
# Install dependencies
pip install --upgrade pip setuptools wheel pexpect aider-chat==0.16.0

# Set variables and run
export AIDER_MODEL=dashscope/qwen3-max
export DASHSCOPE_API_KEY='your-key'
export DASHSCOPE_API_BASE='https://dashscope-us.aliyuncs.com/compatible-mode/v1'

python apex_sentinel_builder.py --model dashscope/qwen3-max
```

---

## VERIFY IT'S WORKING

```bash
# Test Aider with your model
aider --model dashscope/qwen3-max --no-git

# In Aider, type:
/ask hello

# Should get a response from Qwen3-Max
# Exit with: /exit
```

---

## 📊 WHAT TO EXPECT

- **Model:** Qwen3-Max (128K context)
- **Speed:** 3-5 minutes per phase
- **Total Time:** 45 minutes to 1 hour
- **Cost:** ~$0.15-0.25
- **Quality:** Excellent coding capabilities

---

## 🐛 TROUBLESHOOTING

### Can't connect to DashScope?

```bash
# Check your settings
echo $DASHSCOPE_API_KEY
echo $DASHSCOPE_API_BASE

# Test API directly
curl -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
     $DASHSCOPE_API_BASE/models
```

### Aider not installed?

```bash
pip install aider-chat==0.16.0
python -c "import aider; print('OK')"
```

---

## ✅ READY TO GO

Once setup is complete:

```bash
python apex_sentinel_builder.py --model dashscope/qwen3-max
```

Sit back and let Qwen3-Max build your pentesting platform!
