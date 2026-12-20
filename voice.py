from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any


_POLL_INTERVAL_SECONDS = 0.1
_listen_process: subprocess.Popen[Any] | None = None
_tts_process: subprocess.Popen[Any] | None = None
_listen_lock = threading.Lock()
_tts_lock = threading.Lock()
_listen_interrupted = False


def is_supported_platform() -> bool:
    return sys.platform.startswith("win")


def _powershell(script: str, timeout: float | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            script,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
        encoding="utf-8",
        errors="replace",
    )


def get_tts_voices() -> list[dict[str, str]]:
    if not is_supported_platform():
        return []
    script = r'''
Add-Type -AssemblyName System.Speech
$engine = New-Object System.Speech.Synthesis.SpeechSynthesizer
foreach ($voice in $engine.GetInstalledVoices()) {
    $info = $voice.VoiceInfo
    Write-Output ("{0}|{1}|{2}" -f $info.Name, $info.Culture.Name, $info.Gender)
}
$engine.Dispose()
'''
    try:
        result = _powershell(script, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return []
    voices: list[dict[str, str]] = []
    for line in result.stdout.splitlines():
        parts = line.strip().split("|")
        if len(parts) == 3:
            voices.append({
                "name": parts[0],
                "culture": parts[1],
                "gender": parts[2],
            })
    return voices


def get_stt_languages() -> list[str]:
    if not is_supported_platform():
        return []
    script = r'''
Add-Type -AssemblyName System.Speech
foreach ($recognizer in [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()) {
    Write-Output $recognizer.Culture.Name
}
'''
    try:
        result = _powershell(script, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return []
    languages = sorted({
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip()
    })
    return languages


def capabilities() -> dict[str, Any]:
    tts = get_tts_voices()
    stt = get_stt_languages()
    female_tts = [
        voice["name"]
        for voice in tts
        if voice["gender"].lower() == "female"
    ]
    return {
        "platform_supported": is_supported_platform(),
        "stt_languages": stt,
        "tts_voices": tts,
        "default_female_voice": female_tts[0] if female_tts else None,
        "offline": True,
    }


def stop_listening() -> None:
    global _listen_process, _listen_interrupted
    _listen_interrupted = True
    with _listen_lock:
        process = _listen_process
        _listen_process = None
    if process and process.poll() is None:
        process.kill()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()


def stop_speech() -> None:
    global _tts_process
    with _tts_lock:
        process = _tts_process
        _tts_process = None
    if process and process.poll() is None:
        process.kill()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()


def stop_all() -> None:
    stop_listening()
    stop_speech()


def listen_once(
    language: str = "en-US",
    timeout_seconds: float = 12,
) -> dict[str, Any]:
    if not is_supported_platform():
        return {
            "success": False,
            "error": "Voice input is available only on Windows.",
        }

    language = (language or "en-US").strip()
    available = get_stt_languages()
    if language not in available:
        return {
            "success": False,
            "error": (
                f"Offline speech recognition for {language} is not installed "
                "on this Windows system."
            ),
            "available_languages": available,
        }

    global _listen_interrupted
    _listen_interrupted = False
    stop_listening()
    _listen_interrupted = False
    fd, output_path = tempfile.mkstemp(
        prefix="mira-speech-",
        suffix=".txt",
        text=True,
    )
    os.close(fd)
    Path(output_path).write_text("", encoding="utf-8")

    script = f'''
Add-Type -AssemblyName System.Speech
$recognizerInfo = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers() |
    Where-Object {{ $_.Culture.Name -eq '{language}' }} |
    Select-Object -First 1
if (-not $recognizerInfo) {{
    [System.Console]::Error.WriteLine("No recognizer for {language}")
    exit 2
}}
$recognizer = New-Object System.Speech.Recognition.SpeechRecognitionEngine($recognizerInfo)
$recognizer.InitialSilenceTimeout = 5000
$recognizer.BabbleTimeout = 5000
$recognizer.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$recognizer.SetInputToDefaultAudioDevice()
$result = $recognizer.Recognize()
if ($result) {{
    [System.IO.File]::WriteAllText(@'{output_path}'@, $result.Text, [System.Text.Encoding]::UTF8)
}}
$recognizer.Dispose()
'''
    script = script.replace("@'" + output_path + "'@", "'" + output_path.replace("'", "''") + "'")

    global _listen_process
    try:
        process = subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        Path(output_path).unlink(missing_ok=True)
        return {"success": False, "error": f"Could not start microphone recognition: {exc}"}

    with _listen_lock:
        _listen_process = process

    deadline = time.monotonic() + max(1.0, float(timeout_seconds))
    while process.poll() is None and time.monotonic() < deadline:
        if _listen_interrupted:
            break
        time.sleep(_POLL_INTERVAL_SECONDS)

    if _listen_interrupted:
        stop_listening()
        Path(output_path).unlink(missing_ok=True)
        return {
            "success": False,
            "interrupted": True,
            "error": "Listening stopped by the user.",
        }

    if process.poll() is None:
        stop_listening()
        Path(output_path).unlink(missing_ok=True)
        return {
            "success": False,
            "error": "Listening timed out. No speech was recognized.",
        }

    with _listen_lock:
        if _listen_process is process:
            _listen_process = None

    if _listen_interrupted:
        Path(output_path).unlink(missing_ok=True)
        return {
            "success": False,
            "interrupted": True,
            "error": "Listening stopped by the user.",
        }

    text = Path(output_path).read_text(encoding="utf-8", errors="replace").strip()
    Path(output_path).unlink(missing_ok=True)
    stderr = process.stderr.read() if process.stderr else ""
    if not text:
        return {
            "success": False,
            "error": (
                "No speech was recognized."
                + (f" Recognition error: {stderr.strip()[:300]}" if stderr.strip() else "")
            ),
        }
    return {"success": True, "text": text, "language": language}


def _spoken_text(text: str, max_length: int = 700) -> str:
    cleaned = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= max_length:
        return cleaned
    return cleaned[:max_length].rsplit(" ", 1)[0].rstrip(" .,;:-") + "... "


def speak(
    text: str,
    voice_name: str | None = None,
    rate: int = 0,
    volume: int = 85,
) -> dict[str, Any]:
    if not is_supported_platform():
        return {"success": False, "error": "Text-to-speech is available only on Windows."}

    spoken = _spoken_text(text)
    if not spoken:
        return {"success": False, "error": "No text to speak."}

    if re.search(r"[ऀ-\u097f]", spoken):
        return {
            "success": False,
            "error": (
                "No matching offline TTS voice is installed for Nepali or "
                "Hindi Devanagari text."
            ),
        }

    stop_speech()
    voices = get_tts_voices()
    if not voices:
        return {"success": False, "error": "No Windows text-to-speech voices are installed."}

    selected = None
    if voice_name:
        selected = next(
            (voice for voice in voices if voice["name"].lower() == voice_name.lower()),
            None,
        )
    if selected is None:
        selected = next(
            (
                voice for voice in voices
                if voice["gender"].lower() == "female"
                and voice["culture"].lower().startswith("en")
            ),
            voices[0],
        )

    escaped_text = spoken.replace("'", "''")
    escaped_voice = selected["name"].replace("'", "''")
    rate = max(-10, min(10, int(rate)))
    volume = max(0, min(100, int(volume)))
    script = f'''
Add-Type -AssemblyName System.Speech
$engine = New-Object System.Speech.Synthesis.SpeechSynthesizer
$engine.SelectVoice('{escaped_voice}')
$engine.Rate = {rate}
$engine.Volume = {volume}
$engine.Speak('{escaped_text}')
$engine.Dispose()
'''

    global _tts_process
    try:
        process = subprocess.Popen(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        return {"success": False, "error": f"Could not start speech playback: {exc}"}

    with _tts_lock:
        _tts_process = process
    return {
        "success": True,
        "voice": selected["name"],
        "culture": selected["culture"],
        "spoken_characters": len(spoken),
    }
