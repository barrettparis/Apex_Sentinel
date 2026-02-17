# Expert Pentester AI Integration Guide (OpenRouter)

## Quick Start

```python
from apex_sentinel.ai import get_analyzer

# Create analyzer with OpenRouter API key
analyzer = get_analyzer(api_key="sk-or-...", model="openrouter/google/gemini-3-pro-preview")

# Analyze scan findings
findings = [
    {
        'service': 'OpenSSH',
        'port': 22,
        'version': '7.4',
        'severity': 'CRITICAL',
        'title': 'Outdated SSH Version',
        'cve': 'CVE-2018-15473'
    }
]

# Get expert analysis
analysis = analyzer.analyze_scan_results(findings)
print(analysis)
```

## Getting Your OpenRouter API Key

1. Go to https://openrouter.ai
2. Sign up or login
3. Go to API Keys section
4. Create a new key
5. Copy the key (starts with `sk-or-`)

## Setting the API Key

```bash
export OPENROUTER_API_KEY="sk-or-YOUR_KEY_HERE"
```

Or pass it directly:

```python
analyzer = get_analyzer(api_key="sk-or-YOUR_KEY_HERE")
```

## Available Models

You can use any OpenRouter model:

```python
# Google Gemini 3 Pro Preview (default)
analyzer = get_analyzer(model="openrouter/google/gemini-3-pro-preview")

# Other models
analyzer = get_analyzer(model="openrouter/anthropic/claude-3-opus")
analyzer = get_analyzer(model="openrouter/meta-llama/llama-2-70b")
```

## Specialists Available

1. **general** - All-purpose APT pentester (default)
2. **web** - Web application security specialist
3. **network** - Network and infrastructure specialist
4. **api** - API security specialist
5. **cloud** - Cloud security specialist

## API Methods

### analyze_scan_results(findings)
Comprehensive vulnerability analysis with attack chains and remediation.

### generate_remediation_steps(vulnerability)
Step-by-step fix instructions for a specific vulnerability.

### generate_attack_plan(findings, target_info)
Complete APT-style attack scenario showing vulnerability chains.

### threat_modeling(scan_data)
STRIDE threat modeling based on findings.

### interactive_chat(message, context_findings)
Interactive questions about vulnerabilities.

## Integration with Flask API

```python
from flask import Flask, request, jsonify
from apex_sentinel.ai import get_analyzer

app = Flask(__name__)

@app.route('/api/scan/<int:scan_id>/analyze', methods=['POST'])
def analyze_scan(scan_id):
    # Get scan findings from database
    findings = get_scan_findings(scan_id)
    
    # Analyze with expert AI
    analyzer = get_analyzer()
    analysis = analyzer.analyze_scan_results(findings)
    
    return jsonify({'analysis': analysis})
```

## Response Format

All methods return expert-level responses structured as:

```
**Vulnerability:** [CVE and name]
**Severity:** [CRITICAL/HIGH/MEDIUM/LOW]

**Technical Details:**
[Root cause, CWE, how it works]

**Attack Vector:**
[How attackers exploit it]

**Proof of Concept:**
[Working code/commands]

**Attack Chain:**
[How vulnerabilities chain together]

**Business Impact:**
[Quantified damage]

**Remediation:**
[Step-by-step fix instructions]

**Verification:**
[How to test the fix]

**References:**
[CVE, CWE, OWASP standards]
```

## Testing

```bash
# Test the analyzer
python3 -c "
from apex_sentinel.ai import get_analyzer

analyzer = get_analyzer()
findings = [{'service': 'SSH', 'port': 22, 'version': '7.4'}]
print(analyzer.analyze_scan_results(findings))
"
```

## Error Handling

```python
try:
    analyzer = get_analyzer()
    analysis = analyzer.analyze_scan_results(findings)
except ValueError as e:
    print(f"API key not found: {e}")
except Exception as e:
    print(f"Error analyzing findings: {e}")
```

## Switching Between OpenRouter Models

```python
# Use different models as needed
analyzers = {
    'gemini': get_analyzer(model="openrouter/google/gemini-3-pro-preview"),
    'claude': get_analyzer(model="openrouter/anthropic/claude-3-opus"),
    'llama': get_analyzer(model="openrouter/meta-llama/llama-2-70b"),
}

# Use specific analyzer
gemini_analysis = analyzers['gemini'].analyze_scan_results(findings)
```

That's it! You now have expert-level AI analysis using OpenRouter + Gemini.
