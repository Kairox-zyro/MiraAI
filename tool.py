"""MIRA tool layer: safe workspace files and Windows computer controls.

This module deliberately contains no Gemini client, chat loop, or imports from itself.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
import hashlib
from pathlib import Path
from typing import Any

import pyautogui
import browser as mira_browser

BASE_DIR = Path(__file__).resolve().parent
WORKSPACE = BASE_DIR / "workspace"
SCREENSHOT_FILE = BASE_DIR / "mira_screen.png"
WORKSPACE.mkdir(parents=True, exist_ok=True)

pyautogui.PAUSE = 0.03
pyautogui.MINIMUM_DURATION = 0.03

_SCREENSHOT_CAPTURED_AT = 0.0
_SCREENSHOT_HASH = ""
_LAST_MOUSE_POSITION: tuple[int, int] | None = None


def _ok(**data: Any) -> dict[str, Any]:
    return {"success": True, **data}


def _error(message: str, **data: Any) -> dict[str, Any]:
    return {"success": False, "error": message, **data}


def safe_workspace_path(file_name: str) -> Path:
    """Resolve a path inside workspace and reject traversal outside it."""
    if not isinstance(file_name, str) or not file_name.strip():
        raise ValueError("A non-empty workspace path is required.")
    root = WORKSPACE.resolve()
    candidate = (root / file_name).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Access denied: paths must stay inside the workspace.")
    return candidate


def create_folder(folder_name: str) -> dict[str, Any]:
    try:
        path = safe_workspace_path(folder_name)
        path.mkdir(parents=True, exist_ok=True)
        return _ok(path=str(path.relative_to(WORKSPACE.resolve())), message="Folder is ready.")
    except Exception as exc:
        return _error(str(exc))


def create_file(file_name: str, content: str = "") -> dict[str, Any]:
    try:
        path = safe_workspace_path(file_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            return _error("File already exists; use edit_file to replace its contents.", path=str(path.relative_to(WORKSPACE.resolve())))
        path.write_text(str(content), encoding="utf-8")
        return _ok(path=str(path.relative_to(WORKSPACE.resolve())), characters=len(str(content)))
    except Exception as exc:
        return _error(str(exc))


def read_file(file_name: str) -> dict[str, Any]:
    try:
        path = safe_workspace_path(file_name)
        if not path.is_file():
            return _error("File not found.")
        content = path.read_text(encoding="utf-8", errors="replace")
        return _ok(path=str(path.relative_to(WORKSPACE.resolve())), content=content[:30000], truncated=len(content) > 30000)
    except Exception as exc:
        return _error(str(exc))


def list_files() -> dict[str, Any]:
    try:
        items = []
        for path in sorted(WORKSPACE.rglob("*")):
            try:
                rel = str(path.relative_to(WORKSPACE))
                items.append({"path": rel, "type": "folder" if path.is_dir() else "file"})
            except OSError:
                continue
        return _ok(files=items[:1000], count=len(items))
    except Exception as exc:
        return _error(str(exc))


def find_files(pattern: str) -> dict[str, Any]:
    try:
        if not isinstance(pattern, str) or not pattern.strip():
            return _error("Provide a filename pattern, such as '*.py'.")
        matches = [str(p.relative_to(WORKSPACE)) for p in WORKSPACE.rglob(pattern) if p.is_file()]
        return _ok(matches=matches[:500], count=len(matches))
    except Exception as exc:
        return _error(str(exc))


def edit_file(file_name: str, content: str) -> dict[str, Any]:
    try:
        path = safe_workspace_path(file_name)
        if not path.is_file():
            return _error("File not found; use create_file to create a new file.")
        path.write_text(str(content), encoding="utf-8")
        return _ok(path=str(path.relative_to(WORKSPACE.resolve())), characters=len(str(content)))
    except Exception as exc:
        return _error(str(exc))


def delete_file(file_name: str, confirmed: bool = False) -> dict[str, Any]:
    """Deletion always requires an explicit confirmation from the local user."""
    try:
        path = safe_workspace_path(file_name)
        if not path.exists():
            return _error("Path not found.")
        if not confirmed:
            return {"success": False, "needs_confirmation": True, "action": "delete", "path": str(path.relative_to(WORKSPACE.resolve()))}
        if path.is_dir():
            return _error("Deleting folders recursively is not supported. Delete files individually.")
        path.unlink()
        return _ok(path=str(path.relative_to(WORKSPACE.resolve())), message="File deleted.")
    except Exception as exc:
        return _error(str(exc))


def normalize_app_name(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip()).lower()


# Restricted allowlist of safe built-in Windows applications that open_application
# may launch directly by exact normalized name. Only fixed, vetted paths relative
# to the Windows system directory are allowed - never arbitrary commands, user
# supplied paths, or shell/PowerShell execution. Add new entries only after
# verifying they are safe, built-in Windows applications.
_SAFE_APPLICATIONS: dict[str, str] = {
    "notepad": r"System32\notepad.exe",
}


def list_installed_applications() -> dict[str, Any]:
    """List shortcuts in the current user's and all users' Start Menu."""
    try:
        roots = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
        ]
        apps: list[str] = []
        for root in roots:
            if root.is_dir():
                apps.extend(str(p.relative_to(root)) for p in root.rglob("*.lnk"))
                apps.extend(str(p.relative_to(root)) for p in root.rglob("*.url"))
        return _ok(applications=sorted(set(apps))[:500], count=len(set(apps)), note="Lists Start Menu shortcuts, not every installed application.")
    except Exception as exc:
        return _error(str(exc))


def open_application(app_name: str) -> dict[str, Any]:
    """Open a safe allowlisted Windows app or a matching Start Menu shortcut."""
    try:
        query = normalize_app_name(app_name)
        if not query:
            return _error("Provide an application name.")
        # Exact allowlisted names launch from a fixed vetted path first, so a
        # fuzzy shortcut match (for example "Notepad++") cannot hijack them.
        allowed_relative = _SAFE_APPLICATIONS.get(query)
        if allowed_relative:
            allowed_path = (
                Path(os.environ.get("SystemRoot", r"C:\Windows"))
                / allowed_relative
            )
            if allowed_path.is_file():
                os.startfile(str(allowed_path))  # type: ignore[attr-defined]
                return _ok(application=query, message="Application launch requested.")
        roots = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
        ]
        shortcuts: list[Path] = []
        for root in roots:
            if root.is_dir():
                shortcuts.extend(root.rglob("*.lnk"))
                shortcuts.extend(root.rglob("*.url"))
        exact = [p for p in shortcuts if normalize_app_name(p.stem) == query]
        non_uninstall = [
            p for p in shortcuts
            if not any(kw in normalize_app_name(p.stem) for kw in ("uninstall", "unins000", "remove", "setup", "installer"))
        ]
        pool = non_uninstall if non_uninstall else shortcuts
        matches = exact or [p for p in pool if query in normalize_app_name(p.stem)]
        if len(matches) == 0:
            # Safe common Windows URI targets; do not invoke arbitrary shell commands.
            uri_apps = {"calculator": "calculator:", "settings": "ms-settings:", "microsoft store": "ms-windows-store:"}
            if query in uri_apps:
                os.startfile(uri_apps[query])  # type: ignore[attr-defined]
                return _ok(application=app_name, message="Application launch requested.")
            return _error("No matching Start Menu shortcut was found. Use list_installed_applications to inspect available names.")
        if len(matches) > 1 and not exact:
            return _error("Multiple applications matched; use a more specific name.", matches=[p.stem for p in matches[:10]])
        os.startfile(str(matches[0]))  # type: ignore[attr-defined]
        return _ok(application=matches[0].stem, message="Application launch requested.")
    except Exception as exc:
        return _error(str(exc))


def take_screenshot() -> dict[str, Any]:
    global _SCREENSHOT_CAPTURED_AT, _SCREENSHOT_HASH
    try:
        image = pyautogui.screenshot()
        image.save(SCREENSHOT_FILE)
        width, height = image.size
        image_bytes = SCREENSHOT_FILE.read_bytes()
        image_hash = hashlib.sha256(image_bytes).hexdigest()
        changed = bool(_SCREENSHOT_HASH) and image_hash != _SCREENSHOT_HASH
        previous_hash = _SCREENSHOT_HASH
        _SCREENSHOT_CAPTURED_AT = time.time()
        _SCREENSHOT_HASH = image_hash
        return _ok(
            file=str(SCREENSHOT_FILE),
            screen_width=width,
            screen_height=height,
            message="Screenshot captured.",
            screenshot_hash=image_hash,
            previous_screenshot_hash=previous_hash,
            screen_changed=changed,
            captured_at=_SCREENSHOT_CAPTURED_AT,
        )
    except Exception as exc:
        return _error(str(exc))


def get_mouse_position() -> dict[str, Any]:
    try:
        position = pyautogui.position()
        return _ok(
            x=int(position.x),
            y=int(position.y),
            last_known_position=(
                {"x": _LAST_MOUSE_POSITION[0], "y": _LAST_MOUSE_POSITION[1]}
                if _LAST_MOUSE_POSITION is not None
                else None
            ),
        )
    except Exception as exc:
        return _error(str(exc))


def verify_screen_change() -> dict[str, Any]:
    """Capture the current screen and compare it with the previous capture."""
    before_hash = _SCREENSHOT_HASH
    before_age = (
        time.time() - _SCREENSHOT_CAPTURED_AT
        if _SCREENSHOT_CAPTURED_AT > 0
        else None
    )
    screenshot = take_screenshot()
    if not screenshot.get("success"):
        return screenshot
    return _ok(
        file=screenshot["file"],
        screen_width=screenshot["screen_width"],
        screen_height=screenshot["screen_height"],
        screenshot_hash=screenshot["screenshot_hash"],
        previous_screenshot_hash=before_hash,
        screen_changed=(
            bool(before_hash)
            and screenshot["screenshot_hash"] != before_hash
        ),
        previous_capture_age_seconds=before_age,
        verification="Screen recaptured after the action.",
    )


def wait_seconds(seconds: float = 1.5) -> dict[str, Any]:
    try:
        seconds = max(0.0, min(float(seconds), 30.0))
        time.sleep(seconds)
        return _ok(waited_seconds=seconds)
    except Exception as exc:
        return _error(str(exc))


def mouse_move(
    x: int,
    y: int,
    target_description: str = "",
    confidence: float = 0.0,
) -> dict[str, Any]:
    global _LAST_MOUSE_POSITION
    try:
        width, height = pyautogui.size()
        x_value = float(x)
        y_value = float(y)
        if 0.0 <= x_value <= 1.0:
            x_value *= width
        if 0.0 <= y_value <= 1.0:
            y_value *= height
        x, y = int(round(x_value)), int(round(y_value))
        if not (0 <= x < width and 0 <= y < height):
            return _error(f"Coordinates must be within the screen (0..{width-1}, 0..{height-1}).")
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0
        if confidence < 0.70:
            return _error(
                "Target confidence is insufficient for mouse movement.",
                confidence=confidence,
                minimum_confidence=0.70,
                target_description=str(target_description),
            )
        if not str(target_description).strip():
            return _error(
                "A target description is required for visual mouse movement.",
                confidence=confidence,
            )
        before = pyautogui.position()
        pyautogui.moveTo(x, y, duration=0.15)
        after = pyautogui.position()
        _LAST_MOUSE_POSITION = (int(after.x), int(after.y))
        return _ok(
            x=x,
            y=y,
            before_position={"x": int(before.x), "y": int(before.y)},
            after_position={"x": int(after.x), "y": int(after.y)},
            target_description=str(target_description),
            confidence=confidence,
        )
    except Exception as exc:
        return _error(str(exc))


def mouse_click(
    x: int,
    y: int,
    button: str = "left",
    clicks: int = 1,
    target_description: str = "",
    confidence: float = 0.0,
) -> dict[str, Any]:
    global _LAST_MOUSE_POSITION
    try:
        width, height = pyautogui.size()
        x_value = float(x)
        y_value = float(y)
        if 0.0 <= x_value <= 1.0:
            x_value *= width
        if 0.0 <= y_value <= 1.0:
            y_value *= height
        x, y, clicks = int(round(x_value)), int(round(y_value)), int(clicks)
        button = str(button).lower()
        if not (0 <= x < width and 0 <= y < height):
            return _error(f"Coordinates must be within the screen (0..{width-1}, 0..{height-1}).")
        if button not in {"left", "right", "middle"}:
            return _error("button must be left, right, or middle.")
        if clicks not in {1, 2}:
            return _error("clicks must be 1 or 2.")
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 0.0
        if confidence < 0.80:
            return _error(
                "Target confidence is insufficient for clicking.",
                confidence=confidence,
                minimum_confidence=0.80,
                target_description=str(target_description),
            )
        if not str(target_description).strip():
            return _error(
                "A target description is required before clicking.",
                confidence=confidence,
            )
        before = pyautogui.position()
        pyautogui.click(x=x, y=y, button=button, clicks=clicks, interval=0.12)
        after = pyautogui.position()
        _LAST_MOUSE_POSITION = (int(after.x), int(after.y))
        return _ok(
            x=x,
            y=y,
            button=button,
            clicks=clicks,
            before_position={"x": int(before.x), "y": int(before.y)},
            after_position={"x": int(after.x), "y": int(after.y)},
            target_description=str(target_description),
            confidence=confidence,
            verification_required=True,
        )
    except Exception as exc:
        return _error(str(exc))


def keyboard_type(text: str) -> dict[str, Any]:
    try:
        text = str(text)
        if len(text) > 5000:
            return _error("Text is too long for one typing action (maximum 5000 characters).")

        is_ascii = all(ord(c) < 128 for c in text)
        if is_ascii:
            pyautogui.write(text, interval=0.005)
        else:
            try:
                import pyperclip
                pyperclip.copy(text)
                time.sleep(0.05)
                pyautogui.hotkey("ctrl", "v")
            except Exception:
                pyautogui.write(text, interval=0.005)

        return _ok(characters=len(text))
    except Exception as exc:
        return _error(str(exc), note="PyAutoGUI typing supports basic characters; Unicode may need clipboard-based typing.")


def keyboard_press(key: str) -> dict[str, Any]:
    try:
        key = str(key).lower().strip()
        if not key or len(key) > 30:
            return _error("Provide one valid PyAutoGUI key name.")
        pyautogui.press(key)
        return _ok(key=key)
    except Exception as exc:
        return _error(str(exc))


def keyboard_hotkey(keys: list[str] | str) -> dict[str, Any]:
    try:
        if isinstance(keys, str):
            keys = [k.strip().lower() for k in keys.split("+") if k.strip()]
        else:
            keys = [str(k).strip().lower() for k in keys]
        if not keys or len(keys) > 5:
            return _error("Provide 1 to 5 key names.")
        pyautogui.hotkey(*keys)
        return _ok(keys=keys)
    except Exception as exc:
        return _error(str(exc))


_READ_ONLY_COMMANDS = {
    "dir", "ls", "pwd", "whoami", "hostname", "ver", "systeminfo", "ipconfig",
    "get-childitem", "get-location", "get-date", "get-computerinfo", "git status",
    "git log", "git diff", "python --version", "py --version", "node --version", "npm --version",
}


_DANGEROUS_SHELL_PATTERNS = re.compile(r"[&|;><`$\n\r]")


def _command_needs_confirmation(command: str) -> bool:
    trimmed = command.strip()
    if not trimmed:
        return True
    # If the command contains shell chaining, piping, or redirection, require confirmation.
    if _DANGEROUS_SHELL_PATTERNS.search(trimmed):
        return True

    normalized = re.sub(r"\s+", " ", trimmed.lower())
    # Only clearly read-only commands without dangerous metacharacters avoid confirmation.
    return not any(
        normalized == item or normalized.startswith(item + " ")
        for item in _READ_ONLY_COMMANDS
    )


def run_safe_command(command: str, confirmed: bool = False) -> dict[str, Any]:
    """Run a command only after explicit user confirmation unless clearly read-only."""
    if not isinstance(command, str) or not command.strip():
        return _error("Provide a non-empty command.")
    command = command.strip()
    if len(command) > 1000:
        return _error("Command is too long.")
    if _command_needs_confirmation(command) and not confirmed:
        return {"success": False, "needs_confirmation": True, "command": command, "message": "This command requires explicit confirmation in the local terminal."}
    try:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=str(WORKSPACE),
            capture_output=True,
            text=True,
            timeout=30,
            errors="replace",
        )
        return {
            "success": completed.returncode == 0,
            "returncode": completed.returncode,
            "stdout": completed.stdout[-12000:],
            "stderr": completed.stderr[-12000:],
            "command": command,
        }
    except subprocess.TimeoutExpired:
        return _error("Command timed out after 30 seconds.", command=command)
    except Exception as exc:
        return _error(str(exc), command=command)


def run_python_file(file_name: str, confirmed: bool = False) -> dict[str, Any]:
    """Run a Python file inside workspace. Execution requires local confirmation."""
    try:
        path = safe_workspace_path(file_name)
        if not path.is_file() or path.suffix.lower() != ".py":
            return _error("Provide an existing .py file inside workspace.")
        if not confirmed:
            return {"success": False, "needs_confirmation": True, "file": str(path.relative_to(WORKSPACE.resolve())), "message": "Running code can change files or use system resources; confirmation is required."}
        completed = subprocess.run(
            [sys.executable, str(path)], cwd=str(WORKSPACE), capture_output=True,
            text=True, timeout=60, errors="replace",
        )
        return {"success": completed.returncode == 0, "returncode": completed.returncode,
                "stdout": completed.stdout[-12000:], "stderr": completed.stderr[-12000:],
                "file": str(path.relative_to(WORKSPACE.resolve()))}
    except subprocess.TimeoutExpired:
        return _error("Python script timed out after 60 seconds.")
    except Exception as exc:
        return _error(str(exc))


def git_status() -> dict[str, Any]:
    try:
        completed = subprocess.run(["git", "status", "--short", "--branch"], cwd=str(WORKSPACE), capture_output=True, text=True, timeout=15)
        if completed.returncode != 0:
            return _error(completed.stderr.strip() or "Git status failed.", returncode=completed.returncode)
        return _ok(status=completed.stdout.strip() or "Working tree clean.")
    except FileNotFoundError:
        return _error("Git is not installed or not on PATH.")
    except Exception as exc:
        return _error(str(exc))


TOOL_FUNCTIONS = {
    "create_folder": create_folder,
    "create_file": create_file,
    "read_file": read_file,
    "list_files": list_files,
    "find_files": find_files,
    "edit_file": edit_file,
    "delete_file": delete_file,
    "list_installed_applications": list_installed_applications,
    "open_application": open_application,
    "take_screenshot": take_screenshot,
    "wait_seconds": wait_seconds,
    "mouse_move": mouse_move,
    "mouse_click": mouse_click,
    "keyboard_type": keyboard_type,
    "keyboard_press": keyboard_press,
    "keyboard_hotkey": keyboard_hotkey,
    "run_safe_command": run_safe_command,
    "run_python_file": run_python_file,
    "git_status": git_status,
    "get_mouse_position": get_mouse_position,
    "verify_screen_change": verify_screen_change,
}

TOOL_FUNCTIONS.update(mira_browser.TOOL_FUNCTIONS)
