import sys

file_path = "apex_sentinel/api/server.py"
with open(file_path, 'r') as f:
    lines = f.readlines()

# Add import at the top
if "import gaming_pentest" not in "".join(lines):
    lines.insert(0, "from apex_sentinel.api.routes import gaming_pentest\n")

# Add router inclusion - find the last app.include_router
for i in range(len(lines) - 1, 0, -1):
    if "app.include_router" in lines[i]:
        lines.insert(i + 1, "    app.include_router(gaming_pentest.router)\n")
        break

with open(file_path, 'w') as f:
    f.writelines(lines)
print("[+] Successfully patched server.py with gaming_pentest route.")
