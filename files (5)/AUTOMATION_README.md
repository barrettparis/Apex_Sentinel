# 🤖 Apex Sentinel Automated Builder

**Fully automated Aider workflow** that builds Apex Sentinel from scratch while you sleep.

---

## 🎯 What This Does

This script:
- ✅ Runs Aider automatically
- ✅ Feeds phases sequentially from the master plan
- ✅ Detects "I HAVE FINISHED" completion signal
- ✅ Auto-accepts file additions (hits enter)
- ✅ Handles stuck states and errors
- ✅ Resumes from where it left off
- ✅ Logs everything
- ✅ **Builds Apex Sentinel with zero human intervention**

---

## 📋 Prerequisites

### 1. Install Python Dependencies

```bash
pip install pexpect
```

### 2. Install Aider

```bash
pip install aider-chat
```

### 3. Set Up API Keys

```bash
# For OpenRouter (Qwen 3)
export OPENROUTER_API_KEY="your-key-here"

# OR for OpenAI
export OPENAI_API_KEY="your-key-here"

# OR for Anthropic
export ANTHROPIC_API_KEY="your-key-here"
```

### 4. Verify Aider Works

```bash
aider --model openrouter/qwen/qwq-32b-preview --help
```

---

## 🚀 Quick Start

### Run Complete Automation

```bash
python apex_sentinel_builder.py
```

That's it! The script will:
1. Start Aider
2. Feed Phase 1.1 instructions
3. Wait for "I HAVE FINISHED"
4. Automatically move to Phase 1.2
5. Continue until all phases complete
6. Auto-handle all prompts along the way

---

## 📖 Usage Examples

### Start Fresh Build

```bash
python apex_sentinel_builder.py
```

### Resume After Interruption

```bash
# Script automatically resumes from last completed phase
python apex_sentinel_builder.py
```

### Start From Specific Phase

```bash
# Start from Phase 2.1 (skip Phase 1.x)
python apex_sentinel_builder.py --start-from 4
```

### Reset State

```bash
# Clear all progress and start over
python apex_sentinel_builder.py --reset
```

### Use Different Model

```bash
# Use Claude Sonnet instead of Qwen 3
python apex_sentinel_builder.py --model anthropic/claude-sonnet-4

# Use GPT-4
python apex_sentinel_builder.py --model openai/gpt-4-turbo
```

### Specify Working Directory

```bash
python apex_sentinel_builder.py --working-dir /path/to/apex_sentinel
```

---

## 🔍 Monitoring Progress

### Watch Real-Time Logs

```bash
# Terminal 1: Run automation
python apex_sentinel_builder.py

# Terminal 2: Watch logs
tail -f automation.log

# Terminal 3: Watch Aider output
tail -f aider_output.log
```

### Check Current Phase

```bash
cat automation_state.json
```

Output:
```json
{
  "current_phase": 3,
  "timestamp": "2026-02-15T10:30:00"
}
```

---

## 🛠️ Configuration

### Modify Phases

Edit `apex_sentinel_builder.py` and update the `_load_phases()` method:

```python
def _load_phases(self) -> List[Dict]:
    phases = [
        {
            "id": "1.1",
            "name": "Your Custom Phase",
            "instruction": "Your instruction here...",
            "max_tokens": 2000,
            "priority": "critical"
        },
        # Add more phases...
    ]
    return phases
```

### Adjust Timeouts

```python
automation = AiderAutomation(
    model="openrouter/qwen/qwq-32b-preview",
    working_dir=".",
    max_retries=5,      # Try 5 times before giving up
    timeout=1200        # 20 minutes per operation
)
```

### Change Instruction Block

Edit the `_load_instruction_block()` method to use MEDIUM or FULL block for larger models.

---

## 🐛 Troubleshooting

### Problem: Script hangs indefinitely

**Solution:** Check `aider_output.log` to see what Aider is waiting for.

```bash
tail -f aider_output.log
```

Press `Ctrl+C` to pause, then resume.

---

### Problem: "Token limit exceeded"

**Solution:** The instruction is too long for the model.

1. Open `apex_sentinel_builder.py`
2. Find the failing phase
3. Split it into smaller sub-phases
4. Use the MINIMAL instruction block

---

### Problem: API rate limits

**Solution:** The script automatically retries after 30 seconds.

If persistent:
```python
# In handle_stuck_state(), increase wait time
time.sleep(60)  # Wait 60 seconds instead of 30
```

---

### Problem: Aider crashes or exits

**Solution:** Script detects this and restarts Aider automatically.

Check logs:
```bash
grep "ERROR" automation.log
```

---

### Problem: Phase keeps failing

**Solution:** Skip to next phase manually.

```bash
# Check current phase
cat automation_state.json
# Shows: "current_phase": 3

# Skip to phase 4
python apex_sentinel_builder.py --start-from 4
```

Or manually fix the issue and resume:
```bash
# Fix code manually, then resume
python apex_sentinel_builder.py
```

---

## 📊 What Gets Automated

### Auto-Handled Prompts

The script automatically handles:

| Prompt | Action |
|--------|--------|
| "Add file.py to chat?" | Press **Y** |
| "(Y)es/(N)o [Yes]:" | Press **Y** |
| "Press ENTER to continue" | Press **Enter** |
| Aider waiting for input | Continue waiting |
| "I HAVE FINISHED" | Move to next phase |

### Auto-Recovered Errors

| Error | Recovery |
|-------|----------|
| API rate limit | Wait 30s, retry |
| Token limit | Skip phase |
| Timeout | Send Ctrl+C, retry |
| Aider crash | Restart Aider |
| Network error | Retry 3 times |

---

## 📁 Generated Files

The script creates:

```
automation.log          # Main automation log
aider_output.log        # Raw Aider output
automation_state.json   # Current progress
```

**DO NOT DELETE** `automation_state.json` if you want to resume!

---

## ⚡ Performance Tips

### For Qwen 3 (32K context)

```python
automation = AiderAutomation(
    model="openrouter/qwen/qwq-32b-preview",
    timeout=600  # 10 minutes
)
```

- Uses MINIMAL instruction block (300 tokens)
- Keeps phases under 1500 tokens
- Total per message: ~2000 tokens

### For Claude Sonnet (200K context)

```python
automation = AiderAutomation(
    model="anthropic/claude-sonnet-4",
    timeout=300  # 5 minutes (faster)
)
```

- Can use FULL instruction block (1500 tokens)
- Phases can be 3000-4000 tokens
- Faster completion

### For GPT-4 Turbo (128K context)

```python
automation = AiderAutomation(
    model="openai/gpt-4-turbo",
    timeout=300
)
```

- Use MEDIUM instruction block (800 tokens)
- Phases up to 2500 tokens

---

## 🎯 Expected Timeline

| Model | Time Per Phase | Total Time (11 phases) |
|-------|---------------|----------------------|
| Qwen 3 | 8-12 minutes | **~2 hours** |
| Claude Sonnet | 3-5 minutes | **~45 minutes** |
| GPT-4 Turbo | 4-7 minutes | **~1 hour** |

**Run overnight and wake up to a complete pentesting platform!**

---

## 🔐 Security Notes

### API Keys

Never commit API keys. Use environment variables:

```bash
# .env file (add to .gitignore)
OPENROUTER_API_KEY=sk-or-v1-xxxxx
OPENAI_API_KEY=sk-xxxxx
ANTHROPIC_API_KEY=sk-ant-xxxxx
```

Load in script:
```python
from dotenv import load_dotenv
load_dotenv()
```

### Logs May Contain Sensitive Info

The logs (`automation.log`, `aider_output.log`) may contain:
- API keys if accidentally printed
- File contents
- Error messages with paths

**Review logs before sharing!**

---

## 🧪 Testing the Automation

### Dry Run (Test Without Actually Building)

```python
# Add to script
class AiderAutomation:
    def __init__(self, ..., dry_run=False):
        self.dry_run = dry_run
    
    def send_instruction(self, instruction):
        if self.dry_run:
            logger.info(f"[DRY RUN] Would send: {instruction[:100]}...")
            return
        # ... actual sending ...
```

Then:
```bash
python apex_sentinel_builder.py --dry-run
```

---

## 📝 Advanced: Custom Phase Detection

### Add Custom Completion Patterns

```python
PATTERNS = {
    'completion': r'I HAVE FINISHED|COMPLETED|DONE',
    'partial': r'PARTIAL COMPLETION',
    # Add yours...
}
```

### Handle Partial Completions

```python
def wait_for_completion_or_prompt(self):
    # ... existing code ...
    
    elif index == X:  # Your custom pattern
        logger.info("Partial completion - continuing to next step")
        return "PARTIAL"
```

---

## 🚨 Emergency Stop

### Pause Automation

Press **Ctrl+C** once:
- Saves current state
- Can resume later

### Force Stop

Press **Ctrl+C** twice:
- Immediate termination
- State may not be saved

### Resume After Emergency Stop

```bash
# State is saved, just run again
python apex_sentinel_builder.py
```

---

## 📚 Integration with Master Plan

The automation script uses phases defined in `APEX_SENTINEL_MASTER_PLAN.md`.

### To add phases from the master plan:

1. Open `APEX_SENTINEL_MASTER_PLAN.md`
2. Find the phase you want to add
3. Copy the instruction
4. Add to `_load_phases()` in the script:

```python
{
    "id": "3.1",
    "name": "Advanced Tool Suite",
    "instruction": """
    [PASTE INSTRUCTION FROM MASTER PLAN HERE]
    """,
    "max_tokens": 2000,
    "priority": "high"
}
```

---

## 🎉 Success!

When automation completes all phases:

```
═══════════════════════════════════════════════════════════════════════════
                        AUTOMATION COMPLETE
Completed 11/11 phases
═══════════════════════════════════════════════════════════════════════════
```

### Verify the Build

```bash
# Check structure
ls -la apex_sentinel/

# Run tests
pytest apex_sentinel/tests/

# Start the platform
python -m apex_sentinel.cli.main --help
```

### Next Steps

1. Review generated code
2. Run integration tests
3. Configure `.env` file
4. Start the API server
5. Begin pentesting!

---

## 🤝 Contributing

Found a bug or improvement?

1. Check `automation.log` for details
2. Open an issue with:
   - Phase that failed
   - Error message
   - Model used
   - Log snippets

---

## 📄 License

MIT License - Use freely for building Apex Sentinel

---

## ⚠️ Disclaimer

This automation script runs AI-generated code. Always review the generated code before deploying to production.

The script is designed to build a penetration testing tool. Only use on authorized targets.

---

**Happy Automating! 🚀**
