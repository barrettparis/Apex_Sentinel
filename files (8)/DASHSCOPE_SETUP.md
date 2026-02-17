# 🚀 DashScope Configuration for Apex Sentinel

## Your Current Setup

You're using:
- **Provider:** DashScope (Alibaba Cloud)
- **Model:** Qwen3-Max
- **API Base:** https://dashscope-us.aliyuncs.com/compatible-mode/v1

Perfect choice! Qwen3-Max has excellent capabilities for this task.

---

## ✅ QUICK START

### Step 1: Set Environment Variables

```bash
export AIDER_MODEL=dashscope/qwen3-max
export DASHSCOPE_API_KEY='your-actual-api-key'
export DASHSCOPE_API_BASE=https://dashscope-us.aliyuncs.com/compatible-mode/v1
```

### Step 2: Run Automation

```bash
python apex_sentinel_builder.py --model dashscope/qwen3-max
```

That's it! The automation will use your DashScope credentials.

---

## 📝 CREATE .env FILE (Recommended)

Instead of exporting each time, create a `.env` file:

```bash
cat > .env << 'EOF'
# DashScope Configuration
AIDER_MODEL=dashscope/qwen3-max
DASHSCOPE_API_KEY=sk-your-actual-key-here
DASHSCOPE_API_BASE=https://dashscope-us.aliyuncs.com/compatible-mode/v1
EOF
```

Then the automation will automatically load these settings.

---

## 🔧 VERIFY YOUR SETUP

Test that Aider can connect to DashScope:

```bash
# Test with aider directly
aider --model dashscope/qwen3-max --no-git

# Type this in aider:
# /ask hello

# If you see a response, it's working!
# Exit with: /exit
```

---

## ⚡ RUN AUTOMATION WITH YOUR SETTINGS

### Option 1: Using Environment Variables

```bash
# Set variables
export AIDER_MODEL=dashscope/qwen3-max
export DASHSCOPE_API_KEY='your-key'
export DASHSCOPE_API_BASE=https://dashscope-us.aliyuncs.com/compatible-mode/v1

# Run automation
python apex_sentinel_builder.py --model dashscope/qwen3-max
```

### Option 2: Using .env File

```bash
# Create .env file (see above)

# Run automation (will auto-load .env)
python apex_sentinel_builder.py --model dashscope/qwen3-max
```

---

## 📊 QWEN3-MAX SPECS

**Context Window:** 128K tokens (much larger than Qwen3 32K!)

This means you can use **MEDIUM or FULL instruction blocks** instead of minimal:

```bash
# Use the MEDIUM block (800 tokens)
# More detailed instructions, better results
```

**Performance:**
- Speed: Very fast responses
- Quality: Excellent for coding tasks
- Cost: Competitive pricing

**Expected Timeline:**
- ~3-5 minutes per phase
- **Total: ~45 minutes to 1 hour** (faster than Qwen3!)

---

## 🎯 OPTIMIZED SETTINGS FOR QWEN3-MAX

Since Qwen3-Max has 128K context, you can:

1. **Use fuller instructions** (not limited to 2K tokens)
2. **Add more files to context** (Aider can see more code)
3. **Get better results** (more context = smarter decisions)

Edit `apex_sentinel_builder.py` to use MEDIUM block:

```python
def _load_instruction_block(self) -> str:
    """Load the MEDIUM instruction block for Qwen3-Max"""
    block = """
════════════════════════════════════════════════════════════════════════════
🔴 CRITICAL IMPLEMENTATION REQUIREMENTS - READ CAREFULLY 🔴
════════════════════════════════════════════════════════════════════════════

⚠️ ABSOLUTE RULES - NO EXCEPTIONS:

❌ NO PLACEHOLDERS
❌ NO MOCKED ELEMENTS  
❌ NO SIMULATION
❌ NO SIMULATED DATA
❌ NO STUB FUNCTIONS
❌ NO TODO COMMENTS
❌ NO "IMPLEMENT LATER" NOTES
❌ NO "pass" IN FUNCTION BODIES
❌ NO FAKE/SAMPLE/DUMMY DATA
❌ NO HARDCODED RESPONSES

✅ ONLY FINISHED, PRODUCTION-READY CODE
✅ EVERY FUNCTION MUST ACTUALLY WORK
✅ ALL INTEGRATIONS MUST BE REAL
✅ ALL FEATURES MUST BE COMPLETE
✅ ALL ERROR HANDLING MUST BE IMPLEMENTED
✅ ALL VALIDATIONS MUST WORK
✅ ALL DATABASE OPERATIONS MUST BE REAL
✅ ALL AI CALLS MUST BE REAL
✅ ALL TOOL EXECUTIONS MUST BE REAL

────────────────────────────────────────────────────────────────────────────
EXAMPLES:
────────────────────────────────────────────────────────────────────────────

❌ FORBIDDEN:
    def exploit(target):
        # TODO: implement
        pass

✅ REQUIRED:
    async def exploit(target: str, vuln: Dict) -> ExploitResult:
        msf = MetasploitClient(host=settings.msf_host)
        try:
            exploit = msf.modules.use('exploit', vuln['module'])
            exploit['RHOSTS'] = target
            result = exploit.execute(payload='linux/x64/meterpreter/reverse_tcp')
            if result.get('session_id'):
                return ExploitResult(success=True, session_id=result['session_id'])
        except Exception as e:
            logger.error(f"Exploitation failed: {e}")
            return ExploitResult(success=False, error=str(e))

────────────────────────────────────────────────────────────────────────────
VERIFICATION:
────────────────────────────────────────────────────────────────────────────

□ All functions have complete implementations
□ All external tools are actually called
□ All error handling is implemented
□ All validation is functional
□ All database operations work
□ All API endpoints return real data
□ All AI integrations are functional
□ Code runs without errors
□ Tests pass with >90% coverage

COMPLETION: Say "I HAVE FINISHED" ONLY when 100% complete with zero placeholders.

════════════════════════════════════════════════════════════════════════════
"""
    return block.strip()
```

---

## 🔍 TROUBLESHOOTING

### Issue: "Model not found" or authentication error

**Check:**
```bash
echo $DASHSCOPE_API_KEY
echo $DASHSCOPE_API_BASE
echo $AIDER_MODEL
```

All three should show values.

### Issue: API rate limits

DashScope has generous rate limits, but if you hit them:
- The automation will auto-retry after 30 seconds
- Usually resolves itself

### Issue: Connection timeout

Check the API base URL is correct:
```bash
curl -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
     $DASHSCOPE_API_BASE/models
```

Should return a list of available models.

---

## 💰 COST ESTIMATE

Qwen3-Max pricing (approximate):
- **Input:** ~$0.50 per 1M tokens
- **Output:** ~$1.50 per 1M tokens
- **Total tokens needed:** ~80K
- **Estimated cost:** **$0.15 - $0.25**

Very affordable!

---

## 🎉 READY TO GO!

Your complete setup:

```bash
# 1. Set environment (if not using .env)
export AIDER_MODEL=dashscope/qwen3-max
export DASHSCOPE_API_KEY='your-key'
export DASHSCOPE_API_BASE=https://dashscope-us.aliyuncs.com/compatible-mode/v1

# 2. Run automation
python apex_sentinel_builder.py --model dashscope/qwen3-max

# 3. Monitor (optional)
tail -f automation.log
```

**Expected completion:** ~45 minutes to 1 hour

Go grab a coffee and come back to a complete AI pentesting platform! ☕

---

## 📋 CHECKLIST

Before running:
- [ ] Aider installed (`pip install aider-chat==0.16.0`)
- [ ] pexpect installed (`pip install pexpect`)
- [ ] Environment variables set (or .env file created)
- [ ] API key is valid (test with `aider --model dashscope/qwen3-max`)
- [ ] In virtual environment (`echo $VIRTUAL_ENV` shows path)

All checked? Run it!

```bash
python apex_sentinel_builder.py --model dashscope/qwen3-max
```
