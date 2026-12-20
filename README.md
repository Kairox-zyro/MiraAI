# MIRA AI

> **A local Windows assistant for conversation, voice, and careful computer control.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows-0078D4?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![AI](https://img.shields.io/badge/AI-Google%20Gemini-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/gemini-api/docs)

MIRA AI is a Python-based personal assistant for Windows. It connects a terminal chat loop to Google Gemini and a set of tools for workspace files, browser tasks, and desktop input. Voice input and speech use Windows' installed speech components. This repository is an active project: browser workflows and safeguards have regression coverage, while live AI access and several OS integrations depend on each user's environment.

## About MIRA

MIRA is intended to help with everyday tasks on a Windows computer through a conversational interface. The current application supports Gemini as its AI provider and can call local Python tools to inspect or change files under its workspace, operate the desktop, and control a MIRA-managed Microsoft Edge session.

The assistant's instructions mention English, Nepali, and Hindi. That is a language goal for conversation; voice support is more limited. Speech recognition uses the Windows-installed recognizers, and text-to-speech uses installed Windows voices. Availability and language coverage vary by machine. In particular, the current TTS implementation reports that it cannot speak Nepali or Hindi text in Devanagari.

## Features

### Implemented

- **Gemini chat and tool calls:** uses the Google Gen AI Python SDK; the default model string is `gemini-3.5-flash`, configurable with `MIRA_MODEL`.
- **Workspace files:** create, find, list, read, edit, and delete files under the project `workspace/` directory. Paths are checked to remain inside that workspace.
- **Windows desktop controls:** open applications, capture screenshots, move/click the mouse, type, press keys, and verify screen changes through PyAutoGUI.
- **Browser controls:** launch a Playwright Chromium session using the installed Microsoft Edge channel; navigate/search, read pages, inspect visible elements, manage tabs, and perform bounded workflows.
- **Memory:** store and retrieve facts, preferences, projects, tasks, and recent task summaries in a local JSON file. Memory helpers reject values matching several secret/private-data patterns.
- **Optional voice:** offline speech recognition and text-to-speech through Windows `System.Speech`, when suitable recognizers and voices are installed.
- **Command tools:** a guarded command runner and workspace Python runner are available. Higher-risk actions require a local typed confirmation.

### Safeguards and current limits

Browser actions use target checks, stale-element and tab protections, bounded workflows, verification, and confirmation gates for sensitive actions. Webpage content is treated as untrusted input. These safeguards reduce risk but do not make computer automation infallible; review actions on screen, especially before submitting forms or changing data.

Browser automation and voice are environment-dependent. The regression suite contains local fixture-based browser workflow checks and checks for memory filtering, tool registration, and voice capability reporting; browser tests skip when the required browser cannot start. A Gemini live-provider check runs only when `GEMINI_API_KEY` is available from the process environment or `.env`. This repository does not include a dependency lockfile or a declared test matrix.

## Screenshots and demo

No public demo link is currently provided. Add a reviewed screenshot or recording here when one is ready. Do not commit screenshots that contain personal information, credentials, browser sessions, or private files.

## Technology stack

| Area | Technology |
| --- | --- |
| Language | Python |
| AI service | Google Gemini API via `google-genai` |
| Environment configuration | `python-dotenv` |
| Desktop input and screenshots | `PyAutoGUI` |
| Browser automation | Playwright for Python, Chromium through the installed Microsoft Edge channel |
| Windows speech | PowerShell and .NET `System.Speech` |
| Tests | Python `unittest`, local HTTP server and HTML fixtures |

## System requirements

- **Operating system:** Windows with PowerShell. Desktop control and voice are designed for Windows; voice functions explicitly report unsupported platforms elsewhere.
- **Python:** 3.10 or newer (the source uses modern Python type syntax). Install a current 64-bit Python release when possible.
- **Browser:** Microsoft Edge installed for browser tools. Playwright's Chromium package is also used by the browser module.
- **Audio:** a microphone and audio output device for voice use; installed Windows speech recognizers and voices for the desired languages.
- **Hardware:** no project-specific minimum has been declared. Desktop automation needs an interactive Windows session; Gemini calls need internet access. Actual memory and response time depend on Windows, Edge, and the selected Gemini model.

## Installation

Open PowerShell in the project directory:

```powershell
cd C:\Users\<you>\path\to\Mira-Ai

# Create and activate an isolated environment
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install the imports used by the application
python -m pip install --upgrade pip
python -m pip install google-genai python-dotenv pyautogui playwright

# Install Playwright's Chromium runtime
python -m playwright install chromium
```

The browser implementation launches Playwright with `channel="msedge"`, so install Microsoft Edge as well. If PowerShell blocks activation under the machine's execution policy, use the environment's interpreter directly instead:

```powershell
.\.venv\Scripts\python.exe -m pip install google-genai python-dotenv pyautogui playwright
```

Dependencies are listed from the current source imports because the project does not yet provide `requirements.txt` or `pyproject.toml`.

## Configuration

MIRA reads `.env` from the project directory at startup. Create it locally and keep it out of version control:

```powershell
@(
    'GEMINI_API_KEY=replace_with_your_own_key'
    '# MIRA_MODEL=gemini-3.5-flash'
    '# MIRA_VOICE_ENABLED=false'
    '# MIRA_VOICE_STT_LANGUAGE=en-US'
    '# MIRA_VOICE_TTS_VOICE='
    '# MIRA_VOICE_TTS_RATE=0'
    '# MIRA_VOICE_TTS_VOLUME=85'
    '# MIRA_VOICE_LISTEN_SECONDS=12'
    '# MIRA_VERBOSE=false'
) | Set-Content -Encoding Ascii .env
```

Replace the placeholder with a key from your own Google AI Studio account. Never share `.env`, paste credentials into issues, or commit real keys. The application requires `GEMINI_API_KEY` to start a Gemini chat. The voice options are read from `.env`; voice input is off by default. `MIRA_VOICE_STT_LANGUAGE` defaults to `en-US`. `MIRA_MODEL` defaults to the model string in `main.py`; confirm model availability for your account and SDK before changing it.

No `.env.example` is included because the commands above provide a placeholder-only configuration without adding another project file.

## Run MIRA

With the virtual environment active and `.env` configured:

```powershell
python main.py
```

Type a request at the `You:` prompt. Enter `exit` or `quit` to end the session. Enter `reset memory` to clear saved conversation summaries. MIRA creates `workspace/` as needed and writes local memory to `zyro_memory.json`; both can contain user data and should remain private.

## Project structure

```text
Mira-Ai/
├── main.py                 # Gemini chat loop, tool declarations, safety coordination
├── tool.py                 # Workspace, Windows desktop, and command tools
├── browser.py              # Playwright / Microsoft Edge browser tools and workflows
├── memory.py               # Local memory schema, filtering, and retrieval
├── voice.py                # Windows offline speech recognition and TTS
├── tests/
│   ├── test_phase5221.py   # Regression tests
│   └── fixtures/           # Local HTML pages for browser workflow tests
├── workspace/              # User files managed by MIRA (created/used at runtime)
├── .env                    # Local Gemini key and optional settings (create locally)
└── zyro_memory.json        # Local assistant memory (created at runtime)
```

The repository also contains `archive/` and editor configuration locally; they are not part of the core runtime instructions above. Keep local environments, archives, screenshots, and memory data out of public commits unless individually reviewed.

## Security and privacy

- Keep the Gemini API key in your private `.env` file. Do not share it or include it in screenshots, logs, or commits.
- MIRA's file tools are scoped to `workspace/`; command execution is separate and higher-risk commands prompt for local confirmation.
- Computer and browser actions can still have consequences. Review targets and confirmations before allowing sensitive actions.
- Memory screening catches common secret patterns, but it is not a complete privacy filter. Avoid asking MIRA to retain sensitive personal data.
- Browser content is untrusted. Do not treat pages or tool output as user approval.
- Browser automation depends on Edge and Playwright; voice depends on locally installed Windows speech components. Neither has uniform behavior across all Windows installations.

## Roadmap

This repository does not contain a formal roadmap. The following items are possible follow-up work, not claims about existing functionality:

- Add a maintained dependency manifest and supported Python/Windows test matrix.
- Document voice-language compatibility across Windows recognizers and voices.
- Add more repeatable tests for desktop and voice behavior.
- Add reviewed screenshots or a demo when privacy-safe materials are available.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| `GEMINI_API_KEY is missing from .env` | Confirm `.env` is in the same directory as `main.py` and contains a valid `GEMINI_API_KEY=...` line. Do not post the key when asking for help. |
| Gemini reports an authentication, permission, or model error | Check that the key is valid for the Gemini API and that `MIRA_MODEL` names a model available to your account. |
| Browser cannot start | Install Microsoft Edge and the Playwright Chromium runtime with `python -m playwright install chromium`; then restart MIRA. |
| Browser or desktop tools are unavailable | Run in an interactive Windows desktop session and check that the virtual environment has `pyautogui` and `playwright` installed. |
| Voice input says a recognizer is unavailable | Check Windows installed speech recognition languages and set `MIRA_VOICE_STT_LANGUAGE` to an installed culture code. Voice input is disabled by default. |
| Speech output has no voice or cannot speak Devanagari | Check installed Windows text-to-speech voices. The current implementation does not support Nepali/Hindi Devanagari output through its TTS path. |
| PowerShell activation is blocked | Follow your organization's execution-policy guidance or call `.venv\Scripts\python.exe` directly rather than changing machine-wide policy. |

## Tests

Run the regression suite from the repository root:

```powershell
python -m unittest discover -s tests -v
```

Browser workflow tests use local HTML fixtures and may skip when Playwright cannot start the configured browser. The Gemini provider test only makes a live request when `GEMINI_API_KEY` is present in the process environment (the test also loads the local `.env`). Running the suite with a configured key can therefore contact the Gemini API.

## Contributing

1. Open an issue to describe a bug or proposed change, without including credentials or private memory data.
2. Create a focused branch and make a small change that preserves the existing module boundaries.
3. Add or update tests where practical, using local fixtures and no real secrets.
4. Run `python -m unittest discover -s tests -v` and describe any environment-dependent skips.
5. Open a pull request with the motivation, behavior change, and verification details.

Please do not add dependencies, paid services, or provider changes without discussing them first.

## License

No license file is present in the inspected project, so a license has not yet been specified. Do not assume permission to reuse, modify, or redistribute the code.

## Acknowledgements

MIRA uses Python, Google Gemini, the Google Gen AI SDK, PyAutoGUI, Playwright, Microsoft Edge, Windows PowerShell, and .NET `System.Speech`. Thanks to the maintainers of these tools and the Python `unittest` library.\n