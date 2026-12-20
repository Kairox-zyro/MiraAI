# MIRA AI — Project Instructions

## Project mission
Build MIRA as a reliable personal Windows AI assistant.

## Architecture protection
- Inspect the current architecture before making changes.
- Preserve existing working features and interfaces.
- Do not replace or rewrite the architecture without approval.
- Check existing code before creating duplicate modules.
- Keep changes focused and compatible.

## Existing systems
Pay special attention to these modules if they exist:
- main.py
- tool.py
- memory.py
- voice.py
- browser.py

Do not assume these files are unchanged. Inspect their current contents.

## AI providers
- Gemini is the only AI provider. NVIDIA support was removed by user approval (2026-12-19); do not reintroduce it without approval.
- Legacy `.env` values such as `MIRA_PROVIDER=nvidia` are tolerated at startup and mapped to Gemini with a one-line notice.
- Do not introduce paid APIs or subscriptions.
- Never expose API keys or .env contents.
- Do not change provider settings without approval.

## Browser and computer control
- Respect the existing browser implementation.
- Prefer Microsoft Edge when browser choice is needed.
- Preserve screenshot freshness checks, target validation, confirmations and duplicate-action protections.
- Never perform sensitive actions without confirmation.

## Memory and privacy
- Preserve the existing memory schema and compatibility.
- Never silently store ordinary conversations.
- Reject secrets and private credentials from memory.
- Do not expose private data in logs or responses.

## Development workflow
1. Inspect relevant files and Git status.
2. Explain the intended changes briefly.
3. Implement the smallest reliable solution.
4. Run relevant tests and syntax checks.
5. Report modified files, test results and remaining issues.

## Dependencies
- Prefer Python standard-library solutions.
- Ask before adding dependencies.
- Consider the PC's limited 4 GB RAM.

## Safety
- Never delete user data without permission.
- Never publish, upload or send private information without approval.
- Back up important files before risky migrations.
