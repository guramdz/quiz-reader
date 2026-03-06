# -*- coding: utf-8 -*-
"""
Quiz screenshot -> OCR -> GPT -> Speak

Hotkeys:
  - Ctrl+Shift+Q : capture full-screen, analyze one-time
  - Ctrl+Shift+S : toggle auto mode (every 20s)
  - Ctrl+Shift+M : force multi-choice mode (all plausible correct answers)
  - Ctrl+Shift+X : exit program
"""

import os
import json
import time
import threading
from typing import Dict, List, Optional, Tuple

from PIL import Image
import mss
import pytesseract
import pyttsx3
import keyboard
from dotenv import load_dotenv

# ---- LOAD ENV ----
load_dotenv()
API_KEY = os.getenv("OPENAI_API_KEY")

# ---- CONFIGURATION ----
CAPTURE_MONITOR = 1
CAPTURE_REGION: Optional[Tuple[int, int, int, int]] = None
VOICE_RATE = 180
VOICE_NAME = None
OPENAI_MODEL = "gpt-4o-mini"
AUTO_INTERVAL_SEC = 20

# ---- OpenAI client ----
try:
    from openai import OpenAI
    if not API_KEY or not API_KEY.startswith("sk-"):
        raise RuntimeError(
            "OPENAI_API_KEY არ არის მითითებული! "
            "შეამოწმე .env ფაილი."
        )
    _openai_client = OpenAI(api_key=API_KEY)
except Exception as e:
    _openai_client = None
    print("[ERROR] OpenAI client init failed:", e)

# ---- Helpers ----
def speak(text: str) -> None:
    try:
        engine = pyttsx3.init()
        if VOICE_RATE:
            engine.setProperty('rate', VOICE_RATE)
        if VOICE_NAME:
            for v in engine.getProperty('voices'):
                if VOICE_NAME.lower() in (v.name or "").lower():
                    engine.setProperty('voice', v.id)
                    break
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print("[TTS ERROR]", e)

def capture_screenshot() -> Image.Image:
    with mss.mss() as sct:
        if CAPTURE_REGION:
            left, top, width, height = CAPTURE_REGION
            monitor = {"left": left, "top": top, "width": width, "height": height}
            img = sct.grab(monitor)
        else:
            monitors = sct.monitors
            idx = CAPTURE_MONITOR if CAPTURE_MONITOR < len(monitors) else 1
            monitor = monitors[idx]
            img = sct.grab(monitor)
    return Image.frombytes("RGB", img.size, img.rgb)

def preprocess_for_ocr(pil_img: Image.Image) -> Image.Image:
    gray = pil_img.convert("L")
    upscale = 1.5
    new_size = (int(gray.width * upscale), int(gray.height * upscale))
    gray = gray.resize(new_size, Image.LANCZOS)
    return gray

def run_ocr(pil_img: Image.Image) -> str:
    config = "--oem 3 --psm 6"
    return pytesseract.image_to_string(pil_img, lang="eng", config=config)

# ---- GPT Helpers ----
def ask_gpt(messages: List[Dict], force_json: bool = True) -> str:
    if _openai_client is None:
        raise RuntimeError("OpenAI client not initialized.")
    resp = _openai_client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=messages,
        temperature=0.2,
        response_format={"type": "json_object"} if force_json else None,
    )
    return resp.choices[0].message.content

def analyze_once(verbose: bool = True) -> Optional[List[Dict]]:
    """Screenshot -> OCR -> GPT (single/multi questions)."""
    pil = capture_screenshot()
    text = run_ocr(preprocess_for_ocr(pil))
    if verbose:
        print("\n=== OCR TEXT ===\n", text, "\n=== END ===\n")

    sys_prompt = (
        "You are a precise exam solver. OCR text may contain multiple questions. "
        "For each question, detect choices and solve. If multi-answer is correct, return all. "
        "Return STRICT JSON: "
        '{"items":[{"question":"...","choices":["...","..."],'
        '"multi":false,"answer_indices":[0],"answer_letters":["A"],'
        '"answer_texts":["..."],"reason":"..."}]}'
    )
    user = "OCR page text:\n\n" + text
    try:
        content = ask_gpt([
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user}
        ])
        data = json.loads(content)
        items = data.get("items", [])
    except Exception as e:
        print("[PARSE ERROR]", e)
        return None

    for idx, it in enumerate(items, start=1):
        letters = it.get("answer_letters", [])
        texts = it.get("answer_texts", [])
        letters_str = ", ".join(letters)
        texts_str = " ; ".join(texts)
        spoken = f"{idx}-ე კითხვა: {letters_str}. {texts_str}"
        speak(spoken)

    print("---- RESULT ----")
    print(json.dumps({"items": items}, ensure_ascii=False, indent=2))
    return items

def analyze_force_multi(verbose: bool = True) -> Optional[List[Dict]]:
    """Force multi: always return ALL plausible answers."""
    pil = capture_screenshot()
    text = run_ocr(preprocess_for_ocr(pil))
    if verbose:
        print("\n=== OCR TEXT (FORCE MULTI) ===\n", text, "\n=== END ===\n")

    sys_prompt = (
        "You are a precise exam solver. OCR text may contain multiple questions. "
        "ASSUME MULTIPLE correct answers may exist. "
        "Return STRICT JSON: "
        '{"items":[{"question":"...","choices":["...","..."],'
        '"multi":true,"correct_indices":[0,2],"correct_letters":["A","C"],'
        '"correct_texts":["...","..."],"reason":"..."}]}'
    )
    user = "OCR page text:\n\n" + text
    try:
        content = ask_gpt([
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user}
        ])
        data = json.loads(content)
        items = data.get("items", [])
    except Exception as e:
        print("[FORCE MULTI ERROR]", e)
        return None

    for idx, it in enumerate(items, start=1):
        letters = it.get("correct_letters", [])
        texts = it.get("correct_texts", [])
        letters_str = ", ".join(letters)
        texts_str = " ; ".join(texts)
        spoken = f"{idx}-ე კითხვა (multi): {letters_str}. {texts_str}"
        speak(spoken)

    print("---- FORCE MULTI RESULT ----")
    print(json.dumps({"items": items}, ensure_ascii=False, indent=2))
    return items

# ---- Auto Mode ----
_auto_thread = None
_auto_stop = threading.Event()

def _auto_worker():
    while not _auto_stop.is_set():
        try:
            analyze_once(verbose=False)
        except Exception as e:
            print("[AUTO ERROR]", e)
        if _auto_stop.wait(AUTO_INTERVAL_SEC):
            break

def toggle_auto_mode():
    global _auto_thread
    if _auto_thread and _auto_thread.is_alive():
        _auto_stop.set()
        _auto_thread.join(timeout=2.0)
        speak("ავტომატური ანალიზი გაითიშა.")
        print("[AUTO] Stopped")
        _auto_thread = None
        _auto_stop.clear()
    else:
        _auto_stop.clear()
        _auto_thread = threading.Thread(target=_auto_worker, daemon=True)
        _auto_thread.start()
        speak("ავტომატური ანალიზი ჩაირთო.")
        print("[AUTO] Started")

# ---- MAIN ----
def main():
    print("Quiz Reader hotkeys:")
    print("  Ctrl+Shift+Q -> capture & analyze once")
    print("  Ctrl+Shift+S -> toggle auto mode (every 20s)")
    print("  Ctrl+Shift+M -> force multi mode (all plausible answers)")
    print("  Ctrl+Shift+X -> exit")
    speak("ქვიზის რეჟიმი ჩართულია.")

    while True:
        if keyboard.is_pressed("ctrl+shift+q"):
            time.sleep(0.2)
            analyze_once(verbose=True)
            time.sleep(0.8)
        if keyboard.is_pressed("ctrl+shift+s"):
            time.sleep(0.2)
            toggle_auto_mode()
            time.sleep(0.8)
        if keyboard.is_pressed("ctrl+shift+m"):
            time.sleep(0.2)
            analyze_force_multi(verbose=True)
            time.sleep(0.8)
        if keyboard.is_pressed("ctrl+shift+x"):
            speak("გამორთვა.")
            print("Exiting...")
            break
        time.sleep(0.05)

if __name__ == "__main__":
    main()
