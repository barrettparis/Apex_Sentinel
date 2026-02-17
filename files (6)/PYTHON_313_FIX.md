# 🔧 QUICK FIX - Python 3.13 Compatibility

## ⚠️ The Issue

You have **Python 3.13**, but **Aider 0.86+ requires Python <3.13**.

This is a common issue with cutting-edge Python versions.

---

## ✅ SOLUTION (Choose One)

### **Option 1: Use Python 3.12 (RECOMMENDED)**

This is the cleanest solution and will give you the latest Aider features.

```bash
# Deactivate current venv
deactivate

# Create new venv with Python 3.12
python3.12 -m venv venv_py312

# Activate new venv
source venv_py312/bin/activate

# Run setup
bash setup.sh
```

**If you don't have Python 3.12:**
```bash
# On Kali/Debian/Ubuntu
sudo apt install python3.12 python3.12-venv

# On macOS with Homebrew
brew install python@3.12

# On Arch Linux
sudo pacman -S python312
```

---

### **Option 2: Use Older Aider (0.16.0)**

Use an older but stable version of Aider that works with Python 3.13.

```bash
# In your current venv
pip install pexpect colorama python-dotenv tiktoken
pip install aider-chat==0.16.0

# Verify installation
python -c "import aider; print('Aider installed successfully')"
```

**Note:** Aider 0.16.0 has fewer features but will work fine for this project.

---

### **Option 3: Install Aider from Source**

Get the bleeding-edge version that may support Python 3.13.

```bash
# In your current venv
pip install pexpect colorama python-dotenv tiktoken
pip install git+https://github.com/paul-gauthier/aider.git

# Verify installation
python -c "import aider; print('Aider installed successfully')"
```

**Note:** This is the development version and may have bugs.

---

## 🚀 QUICK START (After Fix)

Once you've applied one of the solutions above:

```bash
# 1. Make sure you're in the venv
source venv/bin/activate  # or venv_py312/bin/activate

# 2. Set API key
export OPENROUTER_API_KEY='your-key-here'

# 3. Run the automation
python apex_sentinel_builder.py
```

---

## 📋 MANUAL SETUP (If Script Fails)

If the setup script continues to have issues, install manually:

```bash
# 1. Activate venv
source venv/bin/activate

# 2. Install dependencies one by one
pip install --upgrade pip
pip install pexpect
pip install colorama
pip install python-dotenv
pip install tiktoken

# 3. Install Aider (choose based on your Python version)
# For Python 3.13:
pip install aider-chat==0.16.0

# For Python 3.12 or lower:
pip install aider-chat

# 4. Verify everything works
python -c "import pexpect, aider; print('All dependencies installed!')"

# 5. Set API key
export OPENROUTER_API_KEY='your-key-here'

# 6. Run automation
python apex_sentinel_builder.py
```

---

## 🔍 VERIFY YOUR SETUP

Run these commands to check everything is working:

```bash
# Check Python version
python --version
# Should show: Python 3.12.x or 3.13.x

# Check if in venv
echo $VIRTUAL_ENV
# Should show path to venv

# Check Aider installation
python -c "import aider; print('Aider OK')"
# Should print: Aider OK

# Check pexpect installation
python -c "import pexpect; print('pexpect OK')"
# Should print: pexpect OK

# Check API key (optional)
echo $OPENROUTER_API_KEY
# Should show your API key (or nothing if not set)
```

All checks should pass without errors.

---

## ❓ WHICH OPTION SHOULD I CHOOSE?

### **Use Option 1 (Python 3.12) if:**
- ✅ You want the latest Aider features
- ✅ You can install Python 3.12 on your system
- ✅ You want the most stable experience
- ✅ **RECOMMENDED FOR MOST USERS**

### **Use Option 2 (Aider 0.16.0) if:**
- ✅ You must use Python 3.13
- ✅ You can't install Python 3.12
- ✅ You're okay with fewer features
- ✅ You want a quick solution

### **Use Option 3 (Aider from source) if:**
- ✅ You like living on the edge
- ✅ You want the absolute latest features
- ✅ You're comfortable debugging potential issues
- ✅ You want to help test new Aider versions

---

## 🐛 STILL HAVING ISSUES?

### Issue: "aider command not found"

**Solution:** Use the Python module directly:
```bash
python -m aider.main
```

Or update your automation script to use `python -m aider.main` instead of `aider`.

### Issue: "No module named 'aider'"

**Solution:** Aider didn't install correctly. Try:
```bash
pip uninstall aider-chat
pip install --no-cache-dir aider-chat==0.16.0
```

### Issue: "ImportError: cannot import name..."

**Solution:** Dependency conflict. Start fresh:
```bash
deactivate
rm -rf venv
python3.12 -m venv venv
source venv/bin/activate
pip install --upgrade pip
bash setup.sh
```

---

## 📝 UPDATED AUTOMATION SCRIPT

If you're using Aider 0.16.0, you may need to adjust the automation script slightly.

Edit `apex_sentinel_builder.py` and find this line:
```python
cmd = f"aider --model {self.model} --subtree-only --no-stream --max-chat-history 5"
```

If that doesn't work, try:
```python
cmd = f"python -m aider.main --model {self.model} --subtree-only --no-stream"
```

Remove the `--max-chat-history` flag if using older Aider:
```python
cmd = f"aider --model {self.model} --subtree-only --no-stream"
```

---

## ✅ FINAL CHECKLIST

Before running the automation:

- [ ] Python 3.12 or 3.13 installed
- [ ] Virtual environment created and activated
- [ ] `pexpect` installed (`python -c "import pexpect"`)
- [ ] `aider` installed (`python -c "import aider"`)
- [ ] API key set (`echo $OPENROUTER_API_KEY`)
- [ ] Working directory created (`ls apex_sentinel/`)
- [ ] Automation script exists (`ls apex_sentinel_builder.py`)

If all checkboxes are checked, you're ready to run:
```bash
python apex_sentinel_builder.py
```

---

## 🎉 SUCCESS!

Once setup is complete, the automation will:
1. ✅ Start Aider
2. ✅ Feed all phases automatically
3. ✅ Detect "I HAVE FINISHED"
4. ✅ Handle all prompts
5. ✅ Build complete Apex Sentinel

**Estimated time: ~2 hours**

Go grab a coffee and let the AI do the work! ☕
