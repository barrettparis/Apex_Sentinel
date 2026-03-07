# Apex Sentinel – Global Rules (Cursor version)

Project goals: autonomous + manual penetration testing platform
Must be noticeably better than existing tools (deep chaining, reflection, browser analysis, easy manual UI)

Hard rules – NEVER break these:
• No placeholders, mocks, or simulated outputs
• Every change must be testable (run without syntax/runtime errors)
• Use real tools in Docker sandbox (nmap, nuclei, playwright, etc.)
• Build one small working piece at a time
• Prefer real implementations over comments like "# TODO"

Current phase: [update this line every time you move forward]
Current focus: Manual tester UI (tool cards, minimal typing, smart defaults)

When suggesting changes:
• Only edit files I explicitly mention or highlight
• Show diffs or full file if small
• After each change, suggest how to test it
