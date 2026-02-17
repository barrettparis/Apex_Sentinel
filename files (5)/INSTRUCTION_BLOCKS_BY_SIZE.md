# INSTRUCTION BLOCKS BY MODEL SIZE

## 📊 Qwen 3 Context Window Analysis

**Qwen 3 (QwQ) Context Window:** ~32K tokens
**Safe working space:** Keep instructions under 2K tokens to leave room for:
- File contents
- Conversation history
- Aider's response

---

## 🔴 MINIMAL BLOCK (USE THIS FOR QWEN 3)
**~300 tokens - Recommended for smaller models**

```
════════════════════════════════════════════════════════════════════════════
🔴 CRITICAL: NO PLACEHOLDERS - PRODUCTION CODE ONLY 🔴
════════════════════════════════════════════════════════════════════════════

❌ FORBIDDEN:
- NO TODO comments
- NO "pass" in functions
- NO mocked/simulated/fake data
- NO placeholders or stubs
- NO hardcoded sample responses

✅ REQUIRED:
- Complete, working implementations
- Real tool integrations (actual subprocess calls)
- Real database operations (SQLAlchemy queries)
- Real AI calls (OpenAI/Anthropic/Ollama APIs)
- Full error handling (try/except blocks)
- Input validation that actually validates
- All tests must pass

❌ WRONG:
    def exploit(target):
        # TODO: implement
        pass

✅ CORRECT:
    async def exploit(target: str) -> ExploitResult:
        msf = MetasploitClient(host=settings.msf_host)
        try:
            result = msf.modules.use('exploit', module)
            return ExploitResult(success=True, data=result)
        except Exception as e:
            return ExploitResult(success=False, error=str(e))

COMPLETION: Say "I HAVE FINISHED" ONLY when 100% complete with zero placeholders.

════════════════════════════════════════════════════════════════════════════
```

---

## 🟡 MEDIUM BLOCK (USE FOR LARGER MODELS)
**~800 tokens - For models with 100K+ context**

```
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
        """Actually exploit using real Metasploit"""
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
VERIFICATION CHECKLIST:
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

COMPLETION SIGNAL: Say "I HAVE FINISHED" as the last thing when 100% complete.

════════════════════════════════════════════════════════════════════════════
```

---

## 🟢 FULL BLOCK (USE FOR CLAUDE/GPT-4)
**~1500 tokens - For large context models**

*(This is the original COPY_THIS_BLOCK.txt version)*

---

## 📏 HOW TO CHOOSE:

| Model | Context Window | Use This Block |
|-------|---------------|----------------|
| Qwen 3 (QwQ) | 32K | **MINIMAL** |
| Qwen 2.5 | 32K-128K | MINIMAL or MEDIUM |
| Claude Sonnet | 200K | FULL |
| GPT-4 | 128K | MEDIUM or FULL |
| GPT-4 Turbo | 128K | FULL |
| Gemini Pro | 1M+ | FULL |
| Llama 3.1 70B | 128K | MEDIUM |
| Llama 3.1 8B | 8K | MINIMAL |

---

## 💡 BEST PRACTICES FOR QWEN 3:

1. **Keep phase instructions short** (~500-1000 tokens)
2. **Use the MINIMAL block** (300 tokens)
3. **Add files one at a time** (don't add entire codebase)
4. **Total per message:** < 2000 tokens
5. **Use `--subtree-only`** flag in Aider (reduces context)

### Example Qwen 3 Message Structure:

```
Total Budget: 2000 tokens

- Phase instruction: 700 tokens
- MINIMAL block: 300 tokens  
- File context: 800 tokens
- Aider overhead: 200 tokens
───────────────────────────
TOTAL: 2000 tokens ✅
```

---

## 🚀 OPTIMAL QWEN 3 WORKFLOW:

**Step 1:** Start Aider with context limits
```bash
aider --model qwen/qwq-32b-preview \
      --subtree-only \
      --no-stream \
      --max-chat-history 5
```

**Step 2:** Send small, focused instructions
```
Implement the BaseTool class in apex_sentinel/tools/base.py

Requirements:
- Abstract class with execute() method
- Input validation
- Result wrapping
- Error handling

[MINIMAL BLOCK HERE]
```

**Step 3:** Wait for "I HAVE FINISHED"

**Step 4:** Move to next small task

---

## 📝 TOKEN COUNTING TIPS:

**Rough estimates:**
- 1 token ≈ 4 characters
- 1 token ≈ 0.75 words
- 100 tokens ≈ 75 words

**Check token count:**
```bash
# Use tiktoken for accurate counts
pip install tiktoken

python -c "
import tiktoken
enc = tiktoken.get_encoding('cl100k_base')
text = open('your_instruction.txt').read()
print(f'Tokens: {len(enc.encode(text))}')
"
```
