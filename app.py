"""
MindMitra — Cognitive Games
Run: streamlit run mindmitra.py
Core dependencies: streamlit>=1.37, pandas
Optional voice transcription: SpeechRecognition (and a supported audio backend).
"""
from collections import Counter
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
import hashlib
import hmac
import html
import io
import json
import os
from pathlib import Path
import random
import re
import secrets
import tempfile
import time
import uuid
import wave

import pandas as pd
import streamlit as st

st.set_page_config(page_title="MindMitra | Brain Games", page_icon="🧠", layout="wide")
DATA = Path(__file__).resolve().parent / "data"
DATA.mkdir(exist_ok=True)
USERS = DATA / "users.json"

# ---------- Visual system ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root { color-scheme: dark; }
.stApp {
  background: radial-gradient(ellipse at 12% 0%, #1d3150 0%, #101a2d 44%, #090f1b 100%);
  color:#f4f7ff; font-family:Inter, sans-serif;
}
[data-testid="stHeader"] {background:rgba(7,10,18,.55);}
[data-testid="stSidebar"] {
  background:linear-gradient(180deg,rgba(22,30,54,.94),rgba(9,13,25,.98));
  border-right:1px solid rgba(150,170,255,.18);
}
h1,h2,h3,h4,p,label,span,small {color:#f4f7ff;}
h1 {letter-spacing:-.04em;font-weight:800;}
.glass {
 background:linear-gradient(135deg,rgba(255,255,255,.105),rgba(255,255,255,.035));
 border:1px solid rgba(190,205,255,.19); border-radius:24px;
 padding:24px; box-shadow:0 18px 50px rgba(0,0,0,.25),inset 0 1px rgba(255,255,255,.10);
 backdrop-filter:blur(18px); -webkit-backdrop-filter:blur(18px);
}
.hero {
 background:linear-gradient(115deg,rgba(91,76,210,.34),rgba(0,190,220,.16));
 border:1px solid rgba(165,180,255,.22); border-radius:26px;
 padding:28px 30px; margin:5px 0 22px;
 box-shadow:0 18px 55px rgba(0,0,0,.22);
}
.hero h1 {margin:0 0 8px;font-size:2.45rem;}
.hero p {color:#c5cce0;margin:0;font-size:1.02rem;}
div.stButton>button,div.stFormSubmitButton>button {
 border-radius:14px; min-height:46px; border:1px solid rgba(160,175,255,.28);
 background:linear-gradient(110deg,#6656d9,#287fba); color:white;font-weight:700;
 transition:all .18s ease;
}
div.stButton>button:hover,div.stFormSubmitButton>button:hover {
 transform:translateY(-2px); box-shadow:0 8px 24px rgba(81,105,220,.28); color:white;
}
[data-testid="stMetric"] {
 background:rgba(255,255,255,.055);border:1px solid rgba(190,205,255,.15);
 padding:15px;border-radius:17px;
}
[data-testid="stMetricLabel"],[data-testid="stMetricValue"] {color:#f4f7ff!important;}
[data-baseweb="select"]>div,input,textarea {
 background:rgba(10,16,32,.88)!important;color:#fff!important;border-color:#455174!important;
}
.stRadio label,.stCheckbox label {color:#f4f7ff!important;}
hr {border-color:rgba(190,205,255,.16);}
.timer {
 font-size:2.15rem;font-weight:800;letter-spacing:-.04em;color:#7ce7ff;
 padding:12px 18px;border-radius:16px;text-align:center;
 background:rgba(37,190,220,.10);border:1px solid rgba(70,210,245,.28);
}
.option-note {color:#b8c2dc;font-size:.92rem;}
.badge-grid {display:flex;flex-wrap:wrap;gap:12px;margin:12px 0;}
.badge-card {
 background:rgba(255,255,255,.06);border:1px solid rgba(190,205,255,.18);
 border-radius:16px;padding:14px 16px;min-width:170px;flex:1;
}
.badge-card.locked {opacity:.48;filter:grayscale(1);}
.badge-card.earned {border-color:rgba(242,184,75,.75);}
@media(prefers-reduced-motion:no-preference) {
 .glass,.hero {animation:rise .45s ease both;}
 @keyframes rise {from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
}
</style>
""", unsafe_allow_html=True)

# ---------- Accessibility state ----------
st.session_state.setdefault("voice_enabled", True)
st.session_state.setdefault("large_text", False)
st.session_state.setdefault("auto_read", False)
st.session_state.setdefault("high_contrast", False)


def _sync_flag(state_key, widget_key):
    st.session_state[state_key] = bool(st.session_state[widget_key])


# ---------- Persistence ----------
def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def atomic_write(path, obj):
    fd, tmp = tempfile.mkstemp(dir=DATA, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError:
        Path(tmp).unlink(missing_ok=True)
        return False


def progress_file(uid):
    return DATA / ("progress_" + re.sub(r"[^A-Za-z0-9_-]", "", uid) + ".json")


def load_users():
    # Preserve the original single-player installation during upgrade.
    if not USERS.exists():
        legacy = DATA / "progress.json"
        if legacy.exists():
            migrated = [{"id": "main", "name": "Player 1", "avatar": "🙂", "salt": "", "pin_hash": ""}]
            atomic_write(USERS, migrated)
            try:
                os.replace(legacy, progress_file("main"))
            except OSError:
                pass
            return migrated
        return []
    data = read_json(USERS, [])
    return [u for u in data if isinstance(u, dict) and u.get("id") and u.get("name")] if isinstance(data, list) else []


def load_records(uid):
    data = read_json(progress_file(uid), [])
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def save_result(game, score, correct, total, difficulty, duration):
    uid = st.session_state.get("uid")
    if not uid:
        return
    rows = load_records(uid)
    rows.append({
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "game": game,
        "score": int(score),
        "correct": int(correct),
        "total": int(total),
        "difficulty": difficulty,
        "duration": int(duration),
    })
    atomic_write(progress_file(uid), rows)


def add_profile(name, avatar, pin):
    name = " ".join(name.split())
    users = load_users()
    if not name:
        return "Please enter a name."
    if any(x["name"].casefold() == name.casefold() for x in users):
        return "That profile name already exists."
    if pin and (not pin.isdigit() or len(pin) != 4):
        return "PIN must contain exactly four digits."
    salt = secrets.token_hex(8) if pin else ""
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100000).hex() if pin else ""
    users.append({"id": uuid.uuid4().hex[:10], "name": name[:20], "avatar": avatar, "salt": salt, "pin_hash": digest})
    atomic_write(USERS, users)
    return ""


def verify_pin(user, pin):
    if not user.get("pin_hash"):
        return True
    candidate = hashlib.pbkdf2_hmac("sha256", pin.encode(), user["salt"].encode(), 100000).hex()
    return hmac.compare_digest(candidate, user["pin_hash"])


def delete_profile(uid):
    """Remove a player's profile and their saved progress file."""
    users = load_users()
    remaining = [u for u in users if u.get("id") != uid]
    if len(remaining) == len(users):
        return False
    if not atomic_write(USERS, remaining):
        return False
    progress_file(uid).unlink(missing_ok=True)
    return True


def _parse_record_dt(rec):
    raw = str(rec.get("date", ""))
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def streaks(records):
    """Return (current streak, longest streak) in consecutive days."""
    days = sorted({dt.date() for r in records if (dt := _parse_record_dt(r)) is not None})
    if not days:
        return 0, 0
    longest = run = 1
    for prev, cur in zip(days, days[1:]):
        run = run + 1 if (cur - prev).days == 1 else 1
        longest = max(longest, run)
    day_set = set(days)
    d = date.today()
    if d not in day_set:
        d -= timedelta(days=1)
    current = 0
    while d in day_set:
        current += 1
        d -= timedelta(days=1)
    return current, longest


def earned_badges(records):
    total = len(records)
    best = max((int(r.get("score", 0)) for r in records), default=0)
    _, longest = streaks(records)
    games = len({r.get("game") for r in records if r.get("game")})
    return [
        ("🌱", "First Step", "Complete your first activity", total >= 1),
        ("🔥", "Warming Up", "Complete 5 activities", total >= 5),
        ("🏅", "Sharp Mind", "Score 100% in any activity", best >= 100),
        ("📅", "On a Roll", "Play on 3 days in a row", longest >= 3),
        ("🎯", "All-Rounder", "Try all 5 games", games >= 5),
    ]


# ---------- Five redesigned cognitive games ----------
# Each activity targets a different cognitive skill. Questions are practice
# activities only and are not clinical tests or diagnostic assessments.
GAME_INFO = {
    "Sequence Safari": ("🧠", "Memory", "Remember the order of numbers, letters and everyday items."),
    "Focus Finder": ("🔎", "Attention", "Notice details, scan carefully and find the target."),
    "Number Navigator": ("🔢", "Reasoning", "Discover number patterns and solve gentle logic challenges."),
    "Word Connections": ("🔤", "Language", "Build word associations, identify meanings and spot categories."),
    "Daily Life Planner": ("🧭", "Planning", "Use everyday reasoning to organise steps and make practical choices."),
}

BANK = {
    "Sequence Safari": [
        ("Study these items for a few seconds: 🍋 → 🗝️ → 🧣 → 🐦 → 🕰️",
         "After the display disappears, which item was immediately before the bird?",
         ["The lemon", "The key", "The scarf", "The clock"], 2,
         "The scarf came immediately before the bird."),
        ("Study this route: Kitchen → Hall → Garden → Bedroom → Balcony",
         "Without looking back, which room came two places after the hall?",
         ["Kitchen", "Garden", "Bedroom", "Balcony"], 2,
         "Two places after Hall is Bedroom."),
        ("Remember these numbers: 8 – 3 – 9 – 1 – 6 – 4",
         "What is the sum of the second and fifth numbers?",
         ["7", "8", "9", "10"], 2,
         "The second number was 3 and the fifth was 6. Their sum is 9."),
        ("Remember this shopping list in order: rice, soap, apples, tea, bread",
         "Which two items were directly next to tea?",
         ["Soap and apples", "Apples and bread", "Rice and bread", "Bread and soap"], 1,
         "Tea was between apples and bread."),
        ("Study this pattern: ▲ ● ● ■ ▲ ● ● ■ ▲",
         "What were the two symbols immediately before the final triangle?",
         ["▲ ●", "● ■", "■ ▲", "● ●"], 1,
         "Before the final triangle were circle and square."),
        ("Remember the appointments: 9:15 dentist, 11:00 bank, 1:30 lunch, 3:00 pharmacy",
         "Which appointment was scheduled immediately after the bank?",
         ["Dentist", "Lunch", "Pharmacy", "None"], 1,
         "Lunch at 1:30 followed the bank appointment."),
        ("Study these letters: M – R – A – T – K – P",
         "Which letter was third from the end?",
         ["T", "K", "R", "A"], 0,
         "Reading from the end gives P, K, T. The third from the end is T."),
        ("Remember the sequence of actions: lock door, switch off light, collect bag, wear shoes, leave",
         "What happened just before leaving?",
         ["Collect bag", "Switch off light", "Wear shoes", "Lock door"], 2,
         "Wearing shoes came immediately before leaving."),
        ("Study these pairs: 2–B, 4–D, 6–F, 8–H",
         "Which letter was paired with the number immediately before 8?",
         ["B", "D", "F", "H"], 2,
         "The number immediately before 8 was 6, paired with F."),
        ("Remember this order: red, silver, blue, gold, green, white",
         "If blue is removed, which colour becomes fourth?",
         ["Gold", "Green", "White", "Silver"], 1,
         "After removing blue, the fourth colour is green."),
    ],
    "Focus Finder": [
        ("Count the letter A:  B A C A D A F", ["2", "3", "4", "5"], 1, "There are three A letters."),
        ("Which symbol appears most often?  ★ ● ★ ▲ ● ★", ["★", "●", "▲", "They appear equally"], 0, "The star appears three times."),
        ("Find the word that is different from the others.", ["Chair", "Table", "Sofa", "Banana"], 3, "Banana is food; the others are furniture."),
        ("How many even numbers are here?  3, 8, 5, 2, 7, 4", ["2", "3", "4", "5"], 1, "8, 2 and 4 are even: three numbers."),
        ("Which pair is exactly the same?", ["M7Q – M7Q", "B2D – B2O", "P4R – P4K", "L8S – I8S"], 0, "Only the first pair matches exactly."),
        ("Count the word SUN:  SUN, MOON, SUN, STAR, SUN", ["1", "2", "3", "4"], 2, "SUN appears three times."),
        ("Which one does not belong?", ["January", "March", "Sunday", "July"], 2, "Sunday is a day; the others are months."),
        ("How many times does 5 appear?  5 2 5 8 1 5 3", ["2", "3", "4", "5"], 1, "The number 5 appears three times."),
        ("Choose the exact match for:  K8P3", ["K8P3", "KBP3", "K8R3", "K8P8"], 0, "The exact match is K8P3."),
    ],
    "Number Navigator": [
        ("What number comes next?  2, 4, 6, 8, …", ["9", "10", "11", "12"], 1, "The pattern adds 2 each time."),
        ("What number comes next?  3, 6, 12, 24, …", ["30", "36", "42", "48"], 3, "Each number is doubled, so 24 becomes 48."),
        ("Which number is the largest?", ["47", "74", "44", "67"], 1, "74 is the largest number."),
        ("A basket has 12 apples. You use 4. How many remain?", ["6", "7", "8", "9"], 2, "12 minus 4 equals 8."),
        ("Find the missing number: 5, 10, 15, __, 25", ["18", "20", "22", "30"], 1, "The sequence increases by 5; the missing number is 20."),
        ("Which number is odd?", ["18", "24", "31", "42"], 2, "31 is not divisible by 2."),
        ("If today is 10, what number will it be in 3 days?", ["11", "12", "13", "14"], 2, "10 plus 3 days is 13."),
        ("What is half of 36?", ["16", "18", "20", "22"], 1, "Half of 36 is 18."),
        ("Complete the pattern: 1, 4, 7, 10, …", ["11", "12", "13", "14"], 2, "Add 3 each time, giving 13."),
    ],
    "Word Connections": [
        ("Which word is most closely connected to the word 'garden'?", ["Flower", "Engine", "Wallet", "Keyboard"], 0, "Flowers commonly grow in a garden."),
        ("Which word means the opposite of 'generous'?", ["Kind", "Selfish", "Helpful", "Giving"], 1, "Selfish is the opposite of generous."),
        ("Which two words belong to the same group?", ["Rose and Lily", "Rose and Spoon", "Cloud and Shoe", "Book and Orange"], 0, "Rose and lily are both flowers."),
        ("What is a synonym for 'calm'?", ["Peaceful", "Noisy", "Angry", "Busy"], 0, "Peaceful has a meaning similar to calm."),
        ("Complete the phrase: a piece of …", ["Advice", "Window", "River", "Chair"], 0, "A piece of advice is a common expression."),
        ("Which word does not belong?", ["Doctor", "Nurse", "Teacher", "Surgeon"], 2, "Teacher is not a medical profession."),
        ("What is the opposite of 'empty'?", ["Full", "Open", "Small", "Quiet"], 0, "Full is the opposite of empty."),
        ("Which animal is commonly associated with a hive?", ["Bee", "Horse", "Elephant", "Rabbit"], 0, "Bees live together in a hive."),
        ("Which word is closest in meaning to 'begin'?", ["Start", "Finish", "Forget", "Rest"], 0, "Begin means to start."),
    ],
    "Daily Life Planner": [
        ("You want to make tea. What should you do first?", ["Pour the tea", "Boil water", "Wash the cup after drinking", "Put the cup away"], 1, "Boiling water is an early step before making tea."),
        ("You are going outside and it is raining. What is the most useful item to take?", ["Umbrella", "Sunglasses", "Blanket", "Fan"], 0, "An umbrella helps protect you from rain."),
        ("You need to attend an appointment at 10:00. Which plan is sensible?", ["Leave with no time to spare", "Prepare beforehand and leave early", "Forget the address", "Start getting ready at 10:00"], 1, "Preparing and leaving early helps avoid rushing."),
        ("You have bread, vegetables and a plate. What should you do before preparing food?", ["Wash your hands", "Put on shoes", "Water a plant", "Turn off every light"], 0, "Washing hands is an important food-safety step."),
        ("You cannot find your house keys. What is a sensible first step?", ["Search the usual place calmly", "Buy a new house", "Leave the door open", "Ignore the problem"], 0, "Check the usual storage places first."),
        ("You have two tasks: take medicine at the scheduled time and water a plant. Which should guide your choice?", ["Follow the medicine schedule; water the plant afterwards", "Forget both tasks", "Water the plant and skip medicine", "Do neither"], 0, "A prescribed medicine schedule should be followed; the plant can be watered afterwards."),
        ("You spill water on the floor. What should you do?", ["Leave it", "Wipe it up to prevent slipping", "Walk through it", "Cover it with paper and leave"], 1, "Cleaning the spill reduces the risk of slipping."),
        ("You are preparing to go shopping. What is most helpful to do first?", ["Make a shopping list", "Buy random items", "Leave your wallet at home", "Forget what you need"], 0, "A list helps you remember what you need."),
        ("A phone is ringing while the kettle is boiling. What is the safest choice?", ["Attend to the kettle safely before answering", "Leave the boiling kettle unattended", "Ignore all safety", "Touch the hot kettle"], 0, "Attend to the hot appliance safely before dealing with the phone."),
    ],
}
DIFFICULTY = {"Easy": (3, 75), "Medium": (5, 60), "Hard": (7, 50)}
GAMES = list(BANK)


def make_questions(game, difficulty):
    count, seconds = DIFFICULTY[difficulty]
    source = BANK[game]
    chosen = random.sample(source, min(count, len(source)))
    while len(chosen) < count:
        chosen += random.sample(source, min(count - len(chosen), len(source)))
    out = []
    for item in chosen:
        if len(item) == 5:
            study, q, opts, answer, explain = item
        else:
            q, opts, answer, explain = item
            study = None
        pairs = list(enumerate(opts))
        random.shuffle(pairs)
        newopts = [p[1] for p in pairs]
        newanswer = next(i for i, p in enumerate(pairs) if p[0] == answer)
        out.append({"study": study, "q": q, "options": newopts, "answer": newanswer, "explain": explain})
    return out, seconds


def begin_game(game, difficulty):
    qs, seconds = make_questions(game, difficulty)
    st.session_state.play = {
        "game": game,
        "difficulty": difficulty,
        "questions": qs,
        "index": 0,
        "score": 0,
        "answered": False,
        "selected": None,
        "started": time.time(),
        "deadline": time.time() + seconds * len(qs),
        "seconds_per_question": seconds,
        "paused": False,
        "remaining": seconds * len(qs),
        "finished": False,
        "saved": False,
        "study_hidden": False,
        "spoken_study": False,
    }


def finish_game(timed_out=False):
    p = st.session_state.play
    if p.get("finished"):
        return
    p["finished"] = True
    total = len(p["questions"])
    score = round(p["score"] / total * 100) if total else 0
    p["final_score"] = score
    p["timed_out"] = timed_out
    p["elapsed"] = int(time.time() - p["started"])
    if not p.get("saved"):
        save_result(p["game"], score, p["score"], total, p["difficulty"], p["elapsed"])
        p["saved"] = True


def speak(text, key):
    if not st.session_state.get("voice_enabled", True):
        return
    safe = json.dumps(str(text))
    st.components.v1.html(f"""<script>
    try {{ const u=new SpeechSynthesisUtterance({safe}); u.rate=1; u.volume=1;
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u); }} catch(e) {{}}
    </script>""", height=0)


def browser_speech_widget(widget_id):
    """Browser microphone dictation fallback using Web Speech API when available."""
    st.components.v1.html(
        f"""
        <div style="font-family:Inter,sans-serif;color:#f4f7ff;background:rgba(255,255,255,.055);border:1px solid rgba(190,205,255,.22);border-radius:16px;padding:12px 14px;margin-bottom:10px;">
          <button id="btn_{widget_id}" type="button"
            style="background:linear-gradient(110deg,#6656d9,#287fba);color:#fff;border:1px solid rgba(160,175,255,.35);border-radius:10px;padding:6px 14px;font-weight:700;cursor:pointer;">
            🎤 Browser Voice Dictation
          </button>
          <span id="status_{widget_id}" style="margin-left:10px;font-size:0.9rem;color:#c5cce0;">Ready</span>
          <div id="transcript_{widget_id}" style="margin-top:8px;padding:6px 10px;background:rgba(10,16,32,.88);border-radius:8px;min-height:22px;font-size:0.95rem;"></div>
        </div>
        <script>
        (function() {{
          const btn = document.getElementById("btn_{widget_id}");
          const status = document.getElementById("status_{widget_id}");
          const box = document.getElementById("transcript_{widget_id}");
          const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
          if (!SR) {{
            btn.disabled = true;
            status.textContent = "Browser dictation unavailable here; use recording or choose an option below.";
            return;
          }}
          const rec = new SR();
          rec.lang = "en-IN";
          rec.interimResults = true;
          rec.continuous = false;
          btn.onclick = () => {{
            status.textContent = "Listening...";
            rec.start();
          }};
          rec.onresult = (e) => {{
            let text = "";
            for (let i = 0; i < e.results.length; i++) {{
              text += e.results[i][0].transcript + " ";
            }}
            box.textContent = text.trim();
            if (navigator.clipboard) {{
              navigator.clipboard.writeText(text.trim()).catch(() => {{}});
            }}
          }};
          rec.onend = () => {{
            status.textContent = box.textContent ? "Captured (copied to clipboard if permitted)" : "Stopped";
          }};
          rec.onerror = (e) => {{
            status.textContent = "Speech notice: " + e.error;
          }};
        }})();
        </script>
        """,
        height=96,
    )


def _has_wav_header(raw_bytes):
    try:
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            return wf.getnframes() > 0 and wf.getframerate() > 0
    except wave.Error:
        return False


def transcribe_audio(audio):
    """Transcribe a browser-recorded WAV file; PyAudio is not required for st.audio_input."""
    if audio is None:
        return None, "Record an answer first."
    try:
        import speech_recognition as sr

        audio_bytes = audio.getvalue() if hasattr(audio, "getvalue") else audio.read()
        if not audio_bytes:
            return None, "The recording was empty. Please record your answer again."
        if not _has_wav_header(audio_bytes):
            return None, "This browser recorded in an unsupported audio container. Try Browser Voice Dictation or select an option below."
        recognizer = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            clip = recognizer.record(source)
        try:
            return recognizer.recognize_google(clip, language="en-IN"), ""
        except sr.UnknownValueError:
            return None, "I couldn't make out those words. Please speak clearly and try again."
        except sr.RequestError as exc:
            return None, f"Speech service unavailable. Check your internet connection and try again. ({exc})"
    except ImportError:
        return None, "Voice input needs SpeechRecognition. Install it with: python -m pip install SpeechRecognition"
    except Exception as exc:
        return None, f"Voice input error: {exc}"


def _match_spoken_option(transcript, options):
    spoken = transcript.strip().casefold()
    match = re.search(r"\b(?:option\s*)?(a|ay|b|bee|c|see|sea|d|dee)\b", spoken)
    letter_map = {"a": 0, "ay": 0, "b": 1, "bee": 1, "c": 2, "see": 2, "sea": 2, "d": 3, "dee": 3}
    if match:
        return letter_map[match.group(1)]
    best_idx, best_score = None, 0.0
    for ix, opt in enumerate(options):
        candidate = str(opt).casefold().strip()
        if candidate and (candidate in spoken or spoken in candidate):
            return ix
        ratio = SequenceMatcher(None, candidate, spoken).ratio()
        if ratio > best_score:
            best_idx, best_score = ix, ratio
    return best_idx if best_score >= 0.78 else None


# ---------- Session and profile ----------
if "uid" not in st.session_state:
    st.session_state.uid = None
if "page" not in st.session_state:
    st.session_state.page = "Home"
if "play" not in st.session_state:
    st.session_state.play = None

users = load_users()
if st.session_state.uid and not any(u["id"] == st.session_state.uid for u in users):
    st.session_state.uid = None

if not users or not st.session_state.uid:
    st.markdown('<div class="hero"><h1>🧠 MindMitra</h1><p>A calm, welcoming space for brain games and cognitive practice.</p></div>', unsafe_allow_html=True)
    if users and not st.session_state.uid:
        st.subheader("Choose a player")
        cols = st.columns(min(4, len(users)))
        for col, u in zip(cols, users):
            with col:
                st.markdown(f'<div class="glass"><h3>{u["avatar"]} {html.escape(u["name"])}</h3></div>', unsafe_allow_html=True)
                if st.button("Play", key="login_" + u["id"], use_container_width=True):
                    if u.get("pin_hash"):
                        st.session_state.pending = u["id"]
                    else:
                        st.session_state.uid = u["id"]
                        st.rerun()
        if st.session_state.get("pending"):
            u = next(x for x in users if x["id"] == st.session_state.pending)
            pin = st.text_input("Enter your 4-digit PIN", type="password", max_chars=4)
            if st.button("Unlock profile"):
                if verify_pin(u, pin):
                    st.session_state.uid = u["id"]
                    st.session_state.pop("pending", None)
                    st.rerun()
                else:
                    st.error("Incorrect PIN.")
    with st.expander("Create a player profile", expanded=not users):
        with st.form("create_profile"):
            name = st.text_input("Name", max_chars=20)
            avatar = st.selectbox("Avatar", ["🙂", "👵", "👴", "👩", "👨", "🧑", "🌸", "🌻", "⭐"])
            pin = st.text_input("Optional 4-digit PIN", type="password", max_chars=4)
            create = st.form_submit_button("Create profile")
        if create:
            err = add_profile(name, avatar, pin)
            if err:
                st.error(err)
            else:
                st.session_state.uid = next(u["id"] for u in load_users() if u["name"] == " ".join(name.split()))
                st.rerun()
    st.stop()

user = next(u for u in users if u["id"] == st.session_state.uid)
records = load_records(user["id"])
current_streak, longest_streak = streaks(records)

with st.sidebar:
    st.markdown("# 🧠 MindMitra")
    st.markdown(f"### {user['avatar']} {user['name']}")
    st.caption("COGNITIVE GAME STUDIO")
    page = st.radio("Navigate", ["Home", "Play Games", "My Progress", "Caregiver Dashboard", "Accessibility", "About"], key="nav")
    st.session_state.page = page
    st.divider()
    st.markdown("**Today's practice**")
    today = sum(1 for r in records if r.get("date", "").startswith(date.today().isoformat()))
    st.progress(min(today / 3, 1), text=f"{today} of 3 activities")
    st.caption(f"🔥 {current_streak}-day streak (best: {longest_streak}d)")
    st.toggle(
        "Voice assistance",
        value=st.session_state["voice_enabled"],
        key="sidebar_voice_toggle",
        on_change=_sync_flag,
        args=("voice_enabled", "sidebar_voice_toggle"),
    )
    st.toggle(
        "Larger text",
        value=st.session_state["large_text"],
        key="sidebar_large_text_toggle",
        on_change=_sync_flag,
        args=("large_text", "sidebar_large_text_toggle"),
    )
    if st.button("Switch player", use_container_width=True):
        st.session_state.uid = None
        st.session_state.play = None
        st.rerun()

    with st.expander("⚠️ Delete player"):
        st.warning(
            f"Permanently delete {user['name']}'s profile and all saved game history? "
            "This cannot be undone."
        )
        confirm_delete = st.checkbox(
            "I understand. Delete this player and their history.",
            key="confirm_delete_player",
        )
        pin_is_valid = True
        if user.get("pin_hash"):
            entered_pin = st.text_input(
                "Enter the player's PIN to confirm",
                type="password",
                max_chars=4,
                key="delete_player_pin",
            )
            pin_is_valid = bool(entered_pin) and verify_pin(user, entered_pin)

        if st.button(
            "Delete player permanently",
            disabled=not (confirm_delete and pin_is_valid),
            use_container_width=True,
            key="delete_player_permanently",
        ):
            if delete_profile(user["id"]):
                st.session_state.uid = None
                st.session_state.play = None
                st.session_state.pop("pending", None)
                st.session_state.pop("confirm_delete_player", None)
                st.session_state.pop("delete_player_pin", None)
                st.rerun()
            else:
                st.error("The profile could not be deleted. Please try again.")

if st.session_state.get("large_text"):
    st.markdown("<style>.stApp p,.stApp label,.stApp button{font-size:1.15rem!important}</style>", unsafe_allow_html=True)

if st.session_state.get("high_contrast"):
    st.markdown(
        "<style>.stApp{background:#000000!important}.glass,.hero,[data-testid='stMetric']{background:#090d16!important;border:2px solid #ffffff!important}</style>",
        unsafe_allow_html=True,
    )


def hero(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


# ---------- Home ----------
if page == "Home":
    hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    hero(f"{greeting}, {user['name']} 👋", "Choose a short activity, enjoy the challenge and track your progress.")
    total = len(records)
    avg = round(sum(r.get("score", 0) for r in records) / total, 1) if total else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Games played", total)
    c2.metric("Average score", f"{avg}%")
    c3.metric("Best score", f"{max([r.get('score', 0) for r in records], default=0)}%")
    c4.metric("Streak 🔥", f"{current_streak} days", help=f"Longest streak: {longest_streak} days")
    st.subheader("Pick up where you like")
    st.markdown("Choose from five activities, each designed to practise a different thinking skill.")
    cols = st.columns(3)
    for i, g in enumerate(GAMES):
        with cols[i % 3]:
            icon, domain, description = GAME_INFO[g]
            st.markdown(
                f'<div class="glass"><div style="font-size:2rem">{icon}</div>'
                f'<p style="color:#8ee8f2;font-weight:700;margin:6px 0">{domain.upper()}</p>'
                f'<h3>{g}</h3><p class="option-note">{description}</p></div>',
                unsafe_allow_html=True,
            )
            if st.button("Play this game", key="home_" + g, use_container_width=True):
                st.session_state.selected_game = g
                st.session_state.page = "Play Games"
                st.rerun()
    if records:
        st.subheader("Recent activity")
        st.dataframe(pd.DataFrame(records[-5:][::-1]), hide_index=True, use_container_width=True)

# ---------- Game screen and live countdown ----------
elif page == "Play Games":
    hero("🎮 Game Library", "Choose a game and difficulty. Each round has its own countdown timer.")
    if st.session_state.play is None or st.session_state.play.get("finished"):
        saved_game = st.session_state.get("selected_game", GAMES[0])
        selected = st.selectbox("Choose a game", GAMES, index=GAMES.index(saved_game) if saved_game in GAMES else 0)
        difficulty = st.radio("Difficulty", list(DIFFICULTY), horizontal=True)
        n, secs = DIFFICULTY[difficulty]
        icon, domain, description = GAME_INFO[selected]
        st.markdown(
            f'<div class="glass"><div style="font-size:2.2rem">{icon}</div>'
            f'<p style="color:#8ee8f2;font-weight:700">{domain.upper()}</p>'
            f'<h3>{selected}</h3><p>{description}</p>'
            f'<p class="option-note">{n} questions · {secs} seconds per question · instant feedback after each answer.</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("▶ Start game", use_container_width=True):
            begin_game(selected, difficulty)
            st.rerun()
        if st.session_state.play and st.session_state.play.get("finished"):
            p = st.session_state.play
            st.success(f"Round complete — score {p['final_score']}%.")
            if st.button("Play another game"):
                st.session_state.play = None
                st.rerun()
    else:
        @st.fragment(run_every="1s")
        def live_game():
            p = st.session_state.play
            if not p or p.get("finished"):
                return
            remaining = max(0, int(p["deadline"] - time.time())) if not p["paused"] else int(p["remaining"])
            total_time = p["seconds_per_question"] * len(p["questions"])
            mins, secs = divmod(remaining, 60)
            st.markdown(f'<div class="timer">⏳ {mins:02d}:{secs:02d} remaining</div>', unsafe_allow_html=True)
            st.progress(remaining / max(total_time, 1), text=f"Question {p['index'] + 1} of {len(p['questions'])}")
            if remaining <= 0:
                finish_game(timed_out=True)
                st.rerun()
                return
            if p["paused"]:
                st.warning("Game paused.")
                if st.button("▶ Resume", key="resume"):
                    p["deadline"] = time.time() + p["remaining"]
                    p["paused"] = False
                    st.rerun()
                return
            q = p["questions"][p["index"]]
            if q.get("study") and not p.get("study_hidden"):
                st.markdown(
                    f'<div class="glass"><p class="option-note">MEMORY CHALLENGE · STUDY THE DISPLAY</p>'
                    f'<h2>{html.escape(q["study"])}</h2>'
                    f'<p>Take a moment to remember the details. The display will disappear before you answer.</p></div>',
                    unsafe_allow_html=True,
                )
                if st.session_state.get("voice_enabled") and st.session_state.get("auto_read") and not p.get("spoken_study"):
                    p["spoken_study"] = True
                    speak(q["study"], f"study_{p['index']}")
                if st.button("Hide display — ask me the question", key=f"hide_study_{p['index']}", use_container_width=True):
                    p["study_hidden"] = True
                    st.rerun()
                return
            st.markdown(f'<div class="glass"><p class="option-note">{p["game"]} · {p["difficulty"]}</p><h2>{html.escape(q["q"])}</h2></div>', unsafe_allow_html=True)
            if st.session_state.get("voice_enabled"):
                a, b = st.columns(2)
                with a:
                    if st.button("🔊 Read question", key=f"read_{p['index']}"):
                        speak(
                            q["q"] + " Option A. " + q["options"][0] + ". Option B. " + q["options"][1]
                            + ". Option C. " + q["options"][2] + ". Option D. " + q["options"][3],
                            p["index"],
                        )
                with b:
                    browser_speech_widget(f"q_{p['index']}")
                    recording = st.audio_input("🎙️ Record spoken answer", key=f"audio_{p['index']}")
                    if recording:
                        transcript, err = transcribe_audio(recording)
                        if err:
                            st.info(err)
                        elif transcript:
                            st.caption("Heard: " + transcript)
                            matched_ix = _match_spoken_option(transcript, q["options"])
                            if matched_ix is not None:
                                p["selected"] = matched_ix
                                st.success(f"Heard: {transcript} · selected option {chr(65 + p['selected'])}.")
                            else:
                                st.info(f"Heard: {transcript}. Please say A, B, C, D, or the full answer.")
            if not p["answered"]:
                labels = [f"{chr(65 + i)}. {v}" for i, v in enumerate(q["options"])]
                current = p["selected"]
                choice = st.radio(
                    "Choose one answer",
                    range(4),
                    index=current,
                    format_func=lambda i: labels[i],
                    key=f"choice_{p['index']}",
                )
                p["selected"] = choice
                if st.button("Submit answer", key=f"submit_{p['index']}", use_container_width=True):
                    p["answered"] = True
                    p["was_correct"] = choice == q["answer"]
                    if p["was_correct"]:
                        p["score"] += 1
                    st.rerun()
            else:
                if p["was_correct"]:
                    st.success("✓ Correct answer!")
                else:
                    st.error(f"Not quite. Correct answer: {chr(65 + q['answer'])}. {q['options'][q['answer']]}")
                st.info(q["explain"])
                if st.session_state.get("voice_enabled"):
                    speak(
                        ("Correct. " if p["was_correct"] else "Incorrect. The correct answer is " + q["options"][q["answer"]] + ". ")
                        + q["explain"],
                        "feedback",
                    )
                if st.button("Next question →", key=f"next_{p['index']}", use_container_width=True):
                    if p["index"] + 1 >= len(p["questions"]):
                        finish_game()
                    else:
                        p["index"] += 1
                        p["answered"] = False
                        p["selected"] = None
                        p["study_hidden"] = False
                        p["spoken_study"] = False
                    st.rerun()
            c1, c2 = st.columns(2)
            with c1:
                if st.button("⏸ Pause", key=f"pause_{p['index']}"):
                    p["remaining"] = remaining
                    p["paused"] = True
                    st.rerun()
            with c2:
                if st.button("↻ Restart round", key="restart_round"):
                    begin_game(p["game"], p["difficulty"])
                    st.rerun()

        live_game()
        if st.session_state.play and st.session_state.play.get("finished"):
            st.rerun()
    if st.session_state.play and st.session_state.play.get("finished"):
        p = st.session_state.play
        hero("🏁 Round results", "Your results have been saved to your player history.")
        st.metric("Final score", f"{p['final_score']}%")
        st.write(f"Correct answers: **{p['score']} / {len(p['questions'])}**")
        st.write(f"Time used: **{p['elapsed']} seconds**")
        if p.get("timed_out"):
            st.warning("Time ran out. Your completed answers have been recorded.")
        if st.button("Play again", use_container_width=True):
            st.session_state.play = None
            st.rerun()

# ---------- Progress ----------
elif page == "My Progress":
    hero("📈 My Progress", "Your personal activity history and practice trends.")
    if not records:
        st.info("No completed games yet. Start a game to build your history.")
    else:
        scores = [int(r.get("score", 0)) for r in records]
        a, b, c, d = st.columns(4)
        a.metric("Games played", len(records))
        b.metric("Average score", f"{sum(scores) / len(scores):.1f}%")
        c.metric("Best score", f"{max(scores)}%")
        c4_val = sum(int(r.get("correct", 0)) for r in records)
        d.metric("Correct answers", c4_val)

        tab_trend, tab_games, tab_badges, tab_history = st.tabs(["📈 Trend", "🎮 By game", "🏆 Badges", "🗂 History"])
        with tab_trend:
            trend = pd.DataFrame({"Score (%)": scores[-30:]}, index=range(1, min(len(scores), 30) + 1))
            st.line_chart(trend)
        with tab_games:
            df_g = pd.DataFrame({"Game": [r.get("game", "Other") for r in records], "Score": scores})
            left, right = st.columns(2)
            with left:
                st.markdown("**Times played**")
                st.bar_chart(df_g["Game"].value_counts())
            with right:
                st.markdown("**Average score (%)**")
                st.bar_chart(df_g.groupby("Game")["Score"].mean().round(0))
        with tab_badges:
            badges = earned_badges(records)
            st.markdown(
                '<div class="badge-grid">'
                + "".join(
                    f'<div class="badge-card {"earned" if got else "locked"}">'
                    f'<div style="font-size:1.6rem">{em}</div>'
                    f'<div><strong>{html.escape(title)}</strong></div>'
                    f'<div class="option-note">{html.escape(desc)}</div></div>'
                    for em, title, desc, got in badges
                )
                + "</div>",
                unsafe_allow_html=True,
            )
            st.caption(f"{sum(1 for b in badges if b[3])} of {len(badges)} badges earned.")
        with tab_history:
            st.subheader("Recent game history")
            st.dataframe(pd.DataFrame(records[::-1]), hide_index=True, use_container_width=True)

# ---------- Caregiver ----------
elif page == "Caregiver Dashboard":
    hero("🤝 Caregiver Dashboard", "A simple overview of recorded game activity.")
    rows = []
    for u in load_users():
        for r in load_records(u["id"]):
            rows.append({"Player": u["name"], **r})
    if rows:
        df = pd.DataFrame(rows)
        a, b, c = st.columns(3)
        a.metric("Games recorded", len(df))
        b.metric("Players", df.Player.nunique())
        c.metric("Average score", f"{df.score.mean():.1f}%")
        st.dataframe(df.sort_values("date", ascending=False), hide_index=True, use_container_width=True)
        st.download_button("Download activity CSV", df.to_csv(index=False), "mindmitra_activity.csv", "text/csv")
    else:
        st.info("No activity has been recorded yet.")
    st.caption("Game scores are for engagement only. They are not a medical assessment or diagnosis.")

# ---------- Accessibility ----------
elif page == "Accessibility":
    hero("♿ Accessibility", "Adjust how MindMitra presents questions and feedback.")
    st.toggle(
        "Voice assistance",
        value=st.session_state["voice_enabled"],
        key="a11y_voice_toggle",
        on_change=_sync_flag,
        args=("voice_enabled", "a11y_voice_toggle"),
    )
    st.toggle(
        "Automatically read memory displays aloud",
        value=st.session_state["auto_read"],
        key="a11y_auto_read_toggle",
        disabled=not st.session_state["voice_enabled"],
        on_change=_sync_flag,
        args=("auto_read", "a11y_auto_read_toggle"),
    )
    st.toggle(
        "Larger text",
        value=st.session_state["large_text"],
        key="a11y_large_text_toggle",
        on_change=_sync_flag,
        args=("large_text", "a11y_large_text_toggle"),
    )
    st.toggle(
        "High-contrast display",
        value=st.session_state["high_contrast"],
        key="a11y_high_contrast_toggle",
        on_change=_sync_flag,
        args=("high_contrast", "a11y_high_contrast_toggle"),
    )
    if st.session_state["voice_enabled"] and st.button("🔊 Test speaker output", key="test_tts_btn"):
        speak("Voice assistance is active in MindMitra.", "test_tts")
    st.write("Questions and answer feedback can be read aloud using your browser's speech synthesis.")
    st.write("For voice answers, use Browser Voice Dictation or record a short response and say “option A”, “option B”, “option C” or “option D”.")
    st.info("Speech transcription requires the optional SpeechRecognition package, an internet connection for online recognition, and microphone permission in your browser.")

# ---------- About ----------
elif page == "About":
    hero("About MindMitra", "A friendly cognitive engagement platform.")
    st.markdown("""
    <div class="glass">
    <h3>Included activities</h3>
    <p>Sequence Safari · Focus Finder · Number Navigator · Word Connections · Daily Life Planner</p>
    <p>These activities practise memory, attention, numerical reasoning, language and everyday planning.</p>
    <h3>How rounds work</h3>
    <p>Choose a difficulty, answer multiple-choice questions before the timer ends, review feedback and see your score.</p>
    <h3>Privacy and wellbeing</h3>
    <p>Player history is stored locally in the app's data folder. This application is an educational engagement tool, not a medical device.</p>
    </div>
    """, unsafe_allow_html=True)