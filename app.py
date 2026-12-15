"""
MindMitra — Cognitive Games
Run: streamlit run mindmitra.py
Core dependencies: streamlit>=1.37, pandas
Voice input: SpeechRecognition (Streamlit browser audio input; PyAudio is not required).
"""
import json, random, re, time, uuid, hashlib, hmac, secrets, tempfile, os, html
from pathlib import Path
from datetime import datetime, date, timedelta
from difflib import SequenceMatcher
from collections import Counter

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
@media(prefers-reduced-motion:no-preference) {
 .glass,.hero {animation:rise .45s ease both;}
 @keyframes rise {from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
}

/* Premium MindMitra refresh */
.block-container{max-width:1440px;padding-top:1.6rem;padding-bottom:3rem}
.stApp{background:radial-gradient(ellipse at 8% 2%,rgba(86,92,220,.28),transparent 34%),radial-gradient(ellipse at 92% 12%,rgba(0,194,210,.16),transparent 32%),linear-gradient(145deg,#0b1222 0%,#111d33 48%,#080e1a 100%)}
.hero{position:relative;overflow:hidden;background:linear-gradient(115deg,rgba(91,76,210,.48),rgba(0,190,220,.22) 58%,rgba(35,68,120,.25));border:1px solid rgba(174,197,255,.30);border-radius:30px;padding:34px 36px;margin:8px 0 26px;box-shadow:0 24px 70px rgba(0,0,0,.30),inset 0 1px rgba(255,255,255,.13)}
.hero:after{content:"";position:absolute;width:260px;height:260px;right:-65px;top:-125px;border-radius:50%;border:1px solid rgba(255,255,255,.12);box-shadow:0 0 0 28px rgba(255,255,255,.025),0 0 0 58px rgba(255,255,255,.018)}
.hero h1{font-size:clamp(2rem,4vw,3rem);line-height:1.12}
.glass{min-height:238px;position:relative;overflow:hidden;background:linear-gradient(145deg,rgba(40,57,88,.78),rgba(18,29,49,.82));border:1px solid rgba(183,204,255,.22);border-radius:26px;padding:25px;box-shadow:0 18px 42px rgba(0,0,0,.24),inset 0 1px rgba(255,255,255,.09);transition:transform .22s ease,border-color .22s ease,box-shadow .22s ease}
.glass:before{content:"";position:absolute;inset:0 0 auto;height:3px;background:linear-gradient(90deg,#8b7cff,#4bd9e8,transparent);opacity:.85}
div.stButton>button,div.stFormSubmitButton>button{border-radius:15px;min-height:49px;border:1px solid rgba(190,205,255,.25);background:linear-gradient(105deg,#6556dc 0%,#397ed0 55%,#159ab5 100%);color:white;font-weight:750;letter-spacing:.01em;box-shadow:0 8px 22px rgba(45,93,190,.18);transition:all .2s ease}
div.stButton>button:hover,div.stFormSubmitButton>button:hover{transform:translateY(-2px);box-shadow:0 13px 28px rgba(58,124,220,.30);border-color:rgba(220,235,255,.55);color:white}
[data-testid="stMetric"]{background:linear-gradient(145deg,rgba(255,255,255,.09),rgba(255,255,255,.035));border:1px solid rgba(190,205,255,.18);padding:17px 18px;border-radius:20px;box-shadow:0 12px 28px rgba(0,0,0,.12)}
[data-testid="stMetricValue"]{font-weight:800;letter-spacing:-.04em}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#151f39 0%,#0b1222 100%)}
[data-testid="stProgressBar"]>div>div{background:linear-gradient(90deg,#7668f0,#27c6d6)}
.timer{font-size:2.35rem;font-weight:850;letter-spacing:-.05em;color:#8af0ff;padding:16px 20px;border-radius:19px;text-align:center;background:linear-gradient(110deg,rgba(39,190,220,.14),rgba(100,95,225,.13));border:1px solid rgba(90,220,245,.30);box-shadow:0 10px 30px rgba(0,0,0,.16)}
[data-testid="stDataFrame"]{border:1px solid rgba(190,205,255,.18);border-radius:16px;overflow:hidden}
@media(max-width:800px){.block-container{padding-left:1rem;padding-right:1rem}.hero{padding:25px 22px}.glass{min-height:210px;padding:20px}}

</style>
""", unsafe_allow_html=True)

# ---------- Persistence ----------
def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return default

def atomic_write(path, obj):
    fd, tmp = tempfile.mkstemp(dir=DATA, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(obj, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except OSError:
        Path(tmp).unlink(missing_ok=True)
        return False

def progress_file(uid): return DATA / ("progress_" + re.sub(r"[^A-Za-z0-9_-]", "", uid) + ".json")
def load_users():
    # Preserve the original single-player installation during upgrade.
    if not USERS.exists():
        legacy = DATA / "progress.json"
        if legacy.exists():
            migrated = [{"id":"main","name":"Player 1","avatar":"🙂","salt":"","pin_hash":""}]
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
    if not uid: return
    rows = load_records(uid)
    rows.append({"date":datetime.now().strftime("%Y-%m-%d %H:%M"),"game":game,
                 "score":int(score),"correct":int(correct),"total":int(total),
                 "difficulty":difficulty,"duration":int(duration)})
    atomic_write(progress_file(uid), rows)

def add_profile(name, avatar, pin):
    name = " ".join(name.split())
    users = load_users()
    if not name: return "Please enter a name."
    if any(x["name"].casefold()==name.casefold() for x in users): return "That profile name already exists."
    if pin and (not pin.isdigit() or len(pin)!=4): return "PIN must contain exactly four digits."
    salt = secrets.token_hex(8) if pin else ""
    digest = hashlib.pbkdf2_hmac("sha256",pin.encode(),salt.encode(),100000).hex() if pin else ""
    users.append({"id":uuid.uuid4().hex[:10],"name":name[:20],"avatar":avatar,"salt":salt,"pin_hash":digest})
    atomic_write(USERS,users)
    return ""

def verify_pin(user, pin):
    if not user.get("pin_hash"): return True
    candidate=hashlib.pbkdf2_hmac("sha256",pin.encode(),user["salt"].encode(),100000).hex()
    return hmac.compare_digest(candidate,user["pin_hash"])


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
   "After removing blue, the fourth colour is green.")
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
DIFFICULTY = {"Easy":(3,120),"Medium":(3,120),"Hard":(3,120)}
GAMES = list(BANK)

def make_questions(game, difficulty):
    count, seconds = DIFFICULTY[difficulty]
    source = BANK[game]
    chosen = random.sample(source, min(count,len(source)))
    # Reuse with shuffled options only when a game has fewer questions than requested.
    while len(chosen)<count: chosen += random.sample(source, min(count-len(chosen),len(source)))
    out=[]
    for item in chosen:
        if len(item) == 5:
            study, q, opts, answer, explain = item
        else:
            q, opts, answer, explain = item
            study = None
        pairs=list(enumerate(opts)); random.shuffle(pairs)
        newopts=[p[1] for p in pairs]
        newanswer=next(i for i,p in enumerate(pairs) if p[0]==answer)
        out.append({"study":study,"q":q,"options":newopts,"answer":newanswer,"explain":explain})
    return out, seconds

def begin_game(game, difficulty):
    qs, seconds=make_questions(game,difficulty)
    st.session_state.play={"game":game,"difficulty":difficulty,"questions":qs,"index":0,
       "score":0,"answered":False,"selected":None,"started":time.time(),
       "deadline":time.time()+seconds,"round_seconds":seconds,
       "paused":False,"remaining":seconds,"finished":False,"saved":False,
       "study_hidden":False}

def finish_game(timed_out=False):
    p=st.session_state.play
    if p.get("finished"): return
    p["finished"]=True
    total=len(p["questions"]); score=round(p["score"]/total*100) if total else 0
    p["final_score"]=score
    p["timed_out"]=timed_out
    p["elapsed"]=int(time.time()-p["started"])
    if not p.get("saved"):
        save_result(p["game"],score,p["score"],total,p["difficulty"],p["elapsed"])
        p["saved"]=True

def speech_locale():
    return {"English":"en-IN", "ಕನ್ನಡ":"kn-IN", "हिन्दी":"hi-IN"}.get(
        st.session_state.get("language", "English"), "en-IN"
    )

def speak(text, key, rate=None):
    safe = json.dumps(str(text), ensure_ascii=False)
    locale = json.dumps(speech_locale())
    voice_rate = max(0.65, min(1.25, float(rate if rate is not None else st.session_state.get("voice_rate", 0.9))))
    st.components.v1.html(f"""<script>
    try {{
      const synth = window.speechSynthesis; synth.cancel();
      const utterance = new SpeechSynthesisUtterance({safe});
      const lang = {locale}; utterance.lang = lang;
      utterance.rate = {voice_rate}; utterance.volume = 1;
      const voices = synth.getVoices();
      const preferred = voices.find(v => v.lang && v.lang.toLowerCase().startsWith(lang.toLowerCase()));
      if (preferred) utterance.voice = preferred;
      synth.speak(utterance);
    }} catch(e) {{ console.log("MindMitra speech output:", e); }}
    </script>""", height=0)

def transcribe_audio(audio):
    if audio is None: return None, "Record an answer first."
    try:
        import io
        import speech_recognition as sr
        audio_bytes = audio.getvalue() if hasattr(audio, "getvalue") else audio.read()
        if not audio_bytes: return None, "The recording was empty. Please record again."
        recognizer = sr.Recognizer()
        recognizer.dynamic_energy_threshold = True
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            clip = recognizer.record(source)
        try:
            return recognizer.recognize_google(clip, language=speech_locale()), ""
        except sr.UnknownValueError:
            return None, "I couldn't understand that recording. Please speak clearly and try again."
        except sr.RequestError as exc:
            return None, f"Speech service unavailable. Check your internet connection. ({exc})"
    except ImportError:
        return None, "Voice input needs SpeechRecognition. Install it with: python -m pip install SpeechRecognition"
    except Exception as exc:
        return None, f"Voice input error: {exc}"

def spoken_answer_index(transcript, options):
    spoken = str(transcript).strip().casefold()
    commands = {
        "repeat": ("repeat", "say again", "read again", "फिर से", "दोहराओ", "ಮತ್ತೆ ಓದು", "ಮತ್ತೊಮ್ಮೆ"),
        "pause": ("pause", "रुको", "ವಿರಾಮ", "ನಿಲ್ಲಿಸು"),
        "next": ("next", "अगला", "ಮುಂದಿನ", "ಮುಂದೆ"),
        "submit": ("submit", "जमा", "ಉತ್ತರ ಸಲ್ಲಿಸು"),
    }
    for command, phrases in commands.items():
        if any(phrase in spoken for phrase in phrases):
            return None, command
    match = re.search(r"\b(?:option\s*)?(a|ay|b|bee|c|see|sea|d|dee)\b", spoken)
    letters = {"a":0, "ay":0, "b":1, "bee":1, "c":2, "see":2, "sea":2, "d":3, "dee":3}
    if match: return letters[match.group(1)], None
    for index, option in enumerate(options):
        candidate = str(option).casefold().strip()
        if candidate and (candidate in spoken or spoken in candidate):
            return index, None
    return None, None


TRANSLATIONS = {'ಕನ್ನಡ': {'Home': 'ಮುಖಪುಟ', 'Play Games': 'ಆಟಗಳನ್ನು ಆಡಿ', 'My Progress': 'ನನ್ನ ಪ್ರಗತಿ', 'Caregiver Dashboard': 'ಪಾಲಕರ ಡ್ಯಾಶ್\u200cಬೋರ್ಡ್', 'About': 'ನಮ್ಮ ಬಗ್ಗೆ', 'Navigate': 'ನ್ಯಾವಿಗೇಶನ್', "Today's practice": 'ಇಂದಿನ ಅಭ್ಯಾಸ', 'Switch player': 'ಆಟಗಾರರನ್ನು ಬದಲಿಸಿ', 'Delete player': 'ಆಟಗಾರರನ್ನು ಅಳಿಸಿ', 'Choose a player': 'ಆಟಗಾರರನ್ನು ಆಯ್ಕೆಮಾಡಿ', 'Play': 'ಆಡಿ', 'Create a player profile': 'ಆಟಗಾರರ ಪ್ರೊಫೈಲ್ ರಚಿಸಿ', 'Name': 'ಹೆಸರು', 'Avatar': 'ಅವತಾರ', 'Create profile': 'ಪ್ರೊಫೈಲ್ ರಚಿಸಿ', 'Pick up where you like': 'ನಿಮಗೆ ಇಷ್ಟವಾದ ಆಟವನ್ನು ಆಯ್ಕೆಮಾಡಿ', 'Play this game': 'ಈ ಆಟವನ್ನು ಆಡಿ', 'Game Library': 'ಆಟಗಳ ಸಂಗ್ರಹ', 'Difficulty': 'ಕಠಿಣತೆಯ ಮಟ್ಟ', 'Easy': 'ಸುಲಭ', 'Medium': 'ಮಧ್ಯಮ', 'Hard': 'ಕಠಿಣ', 'Start game': 'ಆಟ ಪ್ರಾರಂಭಿಸಿ', 'Read question': 'ಪ್ರಶ್ನೆಯನ್ನು ಓದಿ', 'Record spoken answer': 'ಮಾತಿನ ಉತ್ತರ ದಾಖಲಿಸಿ', 'Choose one answer': 'ಒಂದು ಉತ್ತರ ಆಯ್ಕೆಮಾಡಿ', 'Submit answer': 'ಉತ್ತರ ಸಲ್ಲಿಸಿ', 'Next question': 'ಮುಂದಿನ ಪ್ರಶ್ನೆ', 'Pause': 'ವಿರಾಮ', 'Resume': 'ಮುಂದುವರಿಸಿ', 'Restart round': 'ಸುತ್ತನ್ನು ಮರುಪ್ರಾರಂಭಿಸಿ', 'Correct answer!': 'ಸರಿಯಾದ ಉತ್ತರ!', 'Game paused.': 'ಆಟ ವಿರಾಮದಲ್ಲಿದೆ.', 'Round results': 'ಸುತ್ತಿನ ಫಲಿತಾಂಶ', 'Final score': 'ಅಂತಿಮ ಅಂಕ', 'Play again': 'ಮತ್ತೆ ಆಡಿ', 'Games played': 'ಆಡಿದ ಆಟಗಳು', 'Average score': 'ಸರಾಸರಿ ಅಂಕ', 'Best score': 'ಅತ್ಯುತ್ತಮ ಅಂಕ', 'Game types': 'ಆಟಗಳ ವಿಧಗಳು', 'Recent activity': 'ಇತ್ತೀಚಿನ ಚಟುವಟಿಕೆ', 'Welcome': 'ಸ್ವಾಗತ', 'Language': 'ಭಾಷೆ'}, 'हिन्दी': {'Home': 'होम', 'Play Games': 'खेल खेलें', 'My Progress': 'मेरी प्रगति', 'Caregiver Dashboard': 'देखभालकर्ता डैशबोर्ड', 'About': 'जानकारी', 'Navigate': 'नेविगेशन', "Today's practice": 'आज का अभ्यास', 'Switch player': 'खिलाड़ी बदलें', 'Delete player': 'खिलाड़ी हटाएँ', 'Choose a player': 'खिलाड़ी चुनें', 'Play': 'खेलें', 'Create a player profile': 'खिलाड़ी प्रोफ़ाइल बनाएँ', 'Name': 'नाम', 'Avatar': 'अवतार', 'Create profile': 'प्रोफ़ाइल बनाएँ', 'Pick up where you like': 'अपनी पसंद का खेल चुनें', 'Play this game': 'यह खेल खेलें', 'Game Library': 'खेल संग्रह', 'Difficulty': 'कठिनाई', 'Easy': 'आसान', 'Medium': 'मध्यम', 'Hard': 'कठिन', 'Start game': 'खेल शुरू करें', 'Read question': 'प्रश्न पढ़ें', 'Record spoken answer': 'बोला गया उत्तर रिकॉर्ड करें', 'Choose one answer': 'एक उत्तर चुनें', 'Submit answer': 'उत्तर जमा करें', 'Next question': 'अगला प्रश्न', 'Pause': 'रोकें', 'Resume': 'फिर शुरू करें', 'Restart round': 'राउंड फिर शुरू करें', 'Correct answer!': 'सही उत्तर!', 'Game paused.': 'खेल रुका हुआ है।', 'Round results': 'राउंड के परिणाम', 'Final score': 'अंतिम अंक', 'Play again': 'फिर खेलें', 'Games played': 'खेले गए खेल', 'Average score': 'औसत अंक', 'Best score': 'सबसे अच्छा अंक', 'Game types': 'खेलों के प्रकार', 'Recent activity': 'हाल की गतिविधि', 'Welcome': 'स्वागत है', 'Language': 'भाषा'}}
def tr(text):
    lang = st.session_state.get("language", "English")
    return TRANSLATIONS.get(lang, {}).get(str(text), str(text))

# ---------- Session and profile ----------
if "language" not in st.session_state: st.session_state.language="English"
if "uid" not in st.session_state: st.session_state.uid=None
if "page" not in st.session_state: st.session_state.page="Home"
if "play" not in st.session_state: st.session_state.play=None

with st.sidebar:
    st.selectbox("Language / ಭಾಷೆ / भाषा", ["English", "ಕನ್ನಡ", "हिन्दी"], key="language")

users=load_users()
if st.session_state.uid and not any(u["id"]==st.session_state.uid for u in users):
    st.session_state.uid=None

if not users or not st.session_state.uid:
    st.markdown('<div class="hero"><h1>🧠 MindMitra</h1><p>A calm, welcoming space for brain games and cognitive practice.</p></div>',unsafe_allow_html=True)
    if users and not st.session_state.uid:
        st.subheader(tr("Choose a player"))
        cols=st.columns(min(4,len(users)))
        for col,u in zip(cols,users):
            with col:
                st.markdown(f'<div class="glass"><h3>{u["avatar"]} {html.escape(u["name"])}</h3></div>',unsafe_allow_html=True)
                if st.button(tr("Play"),key="login_"+u["id"],use_container_width=True):
                    if u.get("pin_hash"): st.session_state.pending=u["id"]
                    else: st.session_state.uid=u["id"]; st.rerun()
        if st.session_state.get("pending"):
            u=next(x for x in users if x["id"]==st.session_state.pending)
            pin=st.text_input("Enter your 4-digit PIN",type="password",max_chars=4)
            if st.button("Unlock profile"):
                if verify_pin(u,pin): st.session_state.uid=u["id"]; st.session_state.pop("pending",None); st.rerun()
                else: st.error("Incorrect PIN.")
    with st.expander(tr("Create a player profile"),expanded=not users):
        with st.form("create_profile"):
            name=st.text_input(tr("Name"),max_chars=20)
            avatar=st.selectbox(tr("Avatar"),["🙂","👵","👴","👩","👨","🧑","🌸","🌻","⭐"])
            pin=st.text_input("Optional 4-digit PIN",type="password",max_chars=4)
            create=st.form_submit_button(tr("Create profile"))
        if create:
            err=add_profile(name,avatar,pin)
            if err: st.error(err)
            else:
                st.session_state.uid=next(u["id"] for u in load_users() if u["name"]==" ".join(name.split()))
                st.rerun()
    st.stop()

user=next(u for u in users if u["id"]==st.session_state.uid)
records=load_records(user["id"])
with st.sidebar:
    st.markdown("# 🧠 MindMitra")
    st.markdown(f"### {user['avatar']} {user['name']}")
    st.caption("COGNITIVE GAME STUDIO")
    with st.expander("🎙️ Voice assistant settings"):
        st.caption("Speech input follows your selected language. Internet is required for transcription.")
        st.slider("Speaking speed", 0.65, 1.25, 0.9, 0.05, key="voice_rate")
        st.checkbox("Read feedback aloud", value=True, key="voice_feedback")
    # Navigation uses one canonical page variable, never a widget key.
    page_options = ["Home", "Play Games", "My Progress", "Caregiver Dashboard", "About"]
    saved_page = st.session_state.get("page", "Home")
    if saved_page not in page_options:
        saved_page = "Home"
    page = st.radio(
        tr("Navigate"),
        page_options,
        index=page_options.index(saved_page),
        format_func=tr
    )
    st.session_state.page = page
    st.divider()
    st.markdown("**Today's practice**")
    today=sum(1 for r in records if r.get("date","").startswith(date.today().isoformat()))
    st.progress(min(today/3,1),text=f"{today} of 3 activities")
    if st.button(tr("Switch player"),use_container_width=True):
        st.session_state.uid=None; st.session_state.play=None; st.rerun()

    with st.expander("⚠️ "+tr("Delete player")):
        st.warning(
            f"Permanently delete {user['name']}'s profile and all saved game history? "
            "This cannot be undone."
        )
        confirm_delete = st.checkbox(
            "I understand. Delete this player and their history.",
            key="confirm_delete_player"
        )
        pin_is_valid = True
        if user.get("pin_hash"):
            entered_pin = st.text_input(
                "Enter the player's PIN to confirm",
                type="password",
                max_chars=4,
                key="delete_player_pin"
            )
            pin_is_valid = bool(entered_pin) and verify_pin(user, entered_pin)

        if st.button(
            "Delete player permanently",
            disabled=not (confirm_delete and pin_is_valid),
            use_container_width=True,
            key="delete_player_permanently"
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

def go_to_game(game):
    # Home cards set page state before Streamlit reruns the script.
    st.session_state.selected_game = game
    st.session_state.page = "Play Games"

def hero(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>',unsafe_allow_html=True)

# ---------- Home ----------
if page=="Home":
    hero(f"✨ Welcome, {user['name']}!", "A brighter space to keep your mind curious. Choose a game, enjoy the challenge and celebrate every step.")
    total=len(records); avg=round(sum(r.get("score",0) for r in records)/total,1) if total else 0
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Games played",total); c2.metric("Average score",f"{avg}%")
    c3.metric("Best score",f"{max([r.get('score',0) for r in records],default=0)}%")
    c4.metric("Game types",len({r.get("game") for r in records}))
    st.markdown("<div style='font-size:.78rem;font-weight:800;letter-spacing:.16em;color:#8ee8f2;margin:12px 0 8px'>YOUR COGNITIVE PLAYGROUND</div>",unsafe_allow_html=True)
    st.subheader(tr("Pick up where you like"))
    st.markdown("<p style='color:#b9c7e4;font-size:1.02rem;margin-top:-8px'>Five thoughtfully designed activities. Pick one and make today count.</p>",unsafe_allow_html=True)
    cols=st.columns(3)
    for i,g in enumerate(GAMES):
        with cols[i%3]:
            icon,domain,description=GAME_INFO[g]
            st.markdown(f'<div class="glass"><div style="font-size:2rem">{icon}</div><p style="color:#8ee8f2;font-weight:700;margin:6px 0">{domain.upper()}</p><h3>{g}</h3><p class="option-note">{description}</p></div>',unsafe_allow_html=True)
            st.button(
                tr("Play this game"),
                key="home_"+g,
                use_container_width=True,
                on_click=go_to_game,
                args=(g,)
            )
    if records:
        st.subheader("Recent activity")
        st.dataframe(pd.DataFrame(records[-5:][::-1]),hide_index=True,use_container_width=True)

# ---------- Game screen and live countdown ----------
elif page=="Play Games":
    hero("🎮 The Game Lounge", "Choose your favourite activity. Every round is a focused 2-minute challenge.")
    if st.session_state.play is None or st.session_state.play.get("finished"):
        saved_game=st.session_state.get("selected_game",GAMES[0])
        selected=st.selectbox("Choose a game",GAMES,index=GAMES.index(saved_game) if saved_game in GAMES else 0)
        difficulty=st.radio(tr("Difficulty"),list(DIFFICULTY),horizontal=True,format_func=tr)
        n,secs=DIFFICULTY[difficulty]
        icon,domain,description=GAME_INFO[selected]
        st.markdown(f'<div class="glass"><div style="font-size:2.2rem">{icon}</div><p style="color:#8ee8f2;font-weight:700">{domain.upper()}</p><h3>{selected}</h3><p>{description}</p><p class="option-note">{n} questions · {secs // 60} minutes for the entire round · instant feedback after each answer.</p></div>',unsafe_allow_html=True)
        if st.button("▶ "+tr("Start game"),use_container_width=True):
            begin_game(selected,difficulty); st.rerun()
        if st.session_state.play and st.session_state.play.get("finished"):
            p=st.session_state.play
            st.success(f"Round complete — score {p['final_score']}%.")
            if st.button("Play another game"): st.session_state.play=None; st.rerun()
    else:
        p=st.session_state.play
        @st.fragment(run_every="1s")
        def live_game():
            p=st.session_state.play
            if not p or p.get("finished"): return
            remaining=max(0,int(p["deadline"]-time.time())) if not p["paused"] else int(p["remaining"])
            total_time=p["round_seconds"]
            mins,secs=divmod(remaining,60)
            st.markdown(f'<div class="timer">⏳ {mins:02d}:{secs:02d} remaining</div>',unsafe_allow_html=True)
            st.progress(remaining/max(total_time,1),text=f"Question {p['index']+1} of {len(p['questions'])}")
            if remaining<=0:
                finish_game(timed_out=True); st.rerun(); return
            if p["paused"]:
                st.warning("Game paused.")
                if st.button("▶ "+tr("Resume"),key="resume"): p["deadline"]=time.time()+p["remaining"]; p["paused"]=False; st.rerun()
                return
            q=p["questions"][p["index"]]
            if q.get("study") and not p.get("study_hidden"):
                st.markdown(
                    f'<div class="glass"><p class="option-note">MEMORY CHALLENGE · STUDY THE DISPLAY</p>'
                    f'<h2>{html.escape(q["study"])}</h2>'
                    f'<p>Take a moment to remember the details. The display will disappear before you answer.</p></div>',
                    unsafe_allow_html=True)
                if st.button("Hide display — ask me the question", key=f"hide_study_{p['index']}", use_container_width=True):
                    p["study_hidden"] = True
                    st.rerun()
                return
            st.markdown(f'<div class="glass"><p class="option-note">{p["game"]} · {p["difficulty"]}</p><h2>{html.escape(q["q"])}</h2></div>',unsafe_allow_html=True)
            if True:
                a,b=st.columns(2)
                with a:
                    if st.button("🔊 "+tr("Read question"),key='read_'+str(p["index"])):
                        speak(q["q"] + ". " + ". ".join(
                            f"Option {chr(65+i)}: {opt}" for i,opt in enumerate(q["options"])
                        ), p["index"])
                with b:
                    recording=st.audio_input("🎙️ "+tr("Record spoken answer"),key=f"audio_{p['index']}")
                    if recording:
                        transcript,err=transcribe_audio(recording)
                        if err:
                            st.info(err)
                        elif transcript:
                            st.caption("🗣️ Heard: "+transcript)
                            answer_index, command = spoken_answer_index(transcript, q["options"])
                            if answer_index is not None:
                                p["selected"] = answer_index
                                st.success(f"Selected option {chr(65+answer_index)}. Press Submit answer to confirm.")
                            elif command == "repeat":
                                speak(q["q"] + ". " + ". ".join(
                                    f"Option {chr(65+i)}: {opt}" for i,opt in enumerate(q["options"])
                                ), "voice_repeat")
                                st.info("Repeating the question and answer choices.")
                            elif command == "pause":
                                p["remaining"] = remaining
                                p["paused"] = True
                                st.rerun()
                            elif command == "next" and p.get("answered"):
                                if p["index"] + 1 >= len(p["questions"]):
                                    finish_game()
                                else:
                                    p["index"] += 1
                                    p["answered"] = False
                                    p["selected"] = None
                                    p["study_hidden"] = False
                                st.rerun()
                            elif command == "submit" and p.get("selected") is not None:
                                p["answered"] = True
                                p["was_correct"] = (p["selected"] == q["answer"])
                                if p["was_correct"]: p["score"] += 1
                                st.rerun()
                            else:
                                st.info("Say A, B, C, D, the answer itself, or 'repeat' / 'pause'.")

            if not p["answered"]:
                labels=[f"{chr(65+i)}. {v}" for i,v in enumerate(q["options"])]
                current=p["selected"]
                choice=st.radio(tr("Choose one answer"),range(4),index=current,
                    format_func=lambda i:labels[i],key=f"choice_{p['index']}")
                p["selected"]=choice
                if st.button(tr("Submit answer"),key=f"submit_{p['index']}",use_container_width=True):
                    p["answered"]=True
                    p["was_correct"]=(choice==q["answer"])
                    if p["was_correct"]: p["score"]+=1
                    st.rerun()
            else:
                if p["was_correct"]: st.success("✓ Correct answer!")
                else: st.error(f"Not quite. Correct answer: {chr(65+q['answer'])}. {q['options'][q['answer']]}")
                st.info(q["explain"])
                if st.session_state.get("voice_feedback", True):
                    speak(("Correct. " if p["was_correct"] else "The correct answer is "+q["options"][q["answer"]]+". ")+q["explain"],"feedback")
                if st.button(tr("Next question")+" →",key=f"next_{p['index']}",use_container_width=True):
                    if p["index"]+1>=len(p["questions"]): finish_game()
                    else:
                        p["index"]+=1; p["answered"]=False; p["selected"]=None; p["study_hidden"]=False
                    st.rerun()
            c1,c2=st.columns(2)
            with c1:
                if st.button("⏸ "+tr("Pause"),key=f"pause_{p['index']}"):
                    p["remaining"]=remaining; p["paused"]=True; st.rerun()
            with c2:
                if st.button("↻ "+tr("Restart round"),key="restart_round"):
                    begin_game(p["game"],p["difficulty"]); st.rerun()
        live_game()
        if st.session_state.play and st.session_state.play.get("finished"):
            st.rerun()
    if st.session_state.play and st.session_state.play.get("finished"):
        p=st.session_state.play
        hero("🏁 Round results", "Your results have been saved to your player history.")
        st.metric("Final score",f"{p['final_score']}%")
        st.write(f"Correct answers: **{p['score']} / {len(p['questions'])}**")
        st.write(f"Time used: **{p['elapsed']} seconds**")
        if p.get("timed_out"): st.warning("Time ran out. Your completed answers have been recorded.")
        if st.button("Play again",use_container_width=True): st.session_state.play=None; st.rerun()

# ---------- Progress ----------
elif page=="My Progress":
    hero("📈 Your Cognitive Insights", "A clear, encouraging picture of your practice journey — one session at a time.")
    if not records:
        st.info("Your dashboard will come alive after your first completed game.")
    else:
        df = pd.DataFrame(records).copy()
        for col in ["score", "correct", "total", "duration"]:
            if col not in df:
                df[col] = 0
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        if "date" not in df:
            df["date"] = ""
        df["date_dt"] = pd.to_datetime(df["date"], errors="coerce")
        accuracy = df["correct"].sum() / max(df["total"].sum(), 1) * 100
        k1,k2,k3,k4 = st.columns(4)
        k1.metric("Sessions completed", len(df))
        k2.metric("Average score", f"{df['score'].mean():.1f}%")
        k3.metric("Answer accuracy", f"{accuracy:.1f}%")
        k4.metric("Practice time", f"{int(df['duration'].sum()//60)} min")
        st.markdown("### ✨ Your practice at a glance")
        left,right = st.columns([1.25,1])
        with left:
            st.markdown('<div class="glass"><h3>Score journey</h3><p class="option-note">Your latest sessions, in the order you played them.</p></div>', unsafe_allow_html=True)
            chart = df.tail(20).copy()
            chart["Session"] = range(1, len(chart)+1)
            st.line_chart(chart.set_index("Session")[["score"]], height=260)
        with right:
            st.markdown('<div class="glass"><h3>Activity mix</h3><p class="option-note">Sessions completed in each activity.</p></div>', unsafe_allow_html=True)
            st.bar_chart(df.groupby("game").size().sort_values(ascending=False), height=260)
        st.markdown("### 🧩 Skill-by-skill snapshot")
        skill = df.groupby("game").agg(
            Sessions=("game","count"),
            **{"Average score (%)":("score","mean")},
            **{"Correct answers":("correct","sum")},
            **{"Questions attempted":("total","sum")},
            **{"Practice time (min)":("duration",lambda x:round(x.sum()/60,1))}
        ).reset_index().rename(columns={"game":"Activity"})
        skill["Average score (%)"] = skill["Average score (%)"].round(1)
        skill["Accuracy (%)"] = (skill["Correct answers"] / skill["Questions attempted"].clip(lower=1) * 100).round(1)
        st.dataframe(skill, hide_index=True, use_container_width=True)
        strongest = skill.sort_values("Average score (%)", ascending=False).iloc[0]
        st.success(f"🌟 Your highest average so far is in **{strongest['Activity']}** ({strongest['Average score (%)']:.1f}%). Keep exploring all five activities.")
        st.caption("These figures describe game practice only. They are not clinical measurements and cannot diagnose or track dementia.")
        st.markdown("### 🗓️ Recent sessions")
        display = df.sort_values("date_dt", ascending=False).drop(columns=["date_dt"], errors="ignore")
        st.dataframe(display.head(15), hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download my progress report (CSV)",
            df.drop(columns=["date_dt"], errors="ignore").to_csv(index=False),
            "mindmitra_progress_report.csv", "text/csv", use_container_width=True)

# ---------- Caregiver ----------
elif page=="Caregiver Dashboard":
    hero("🤝 Caregiver Insights", "A supportive overview of practice activity across player profiles.")
    rows=[]
    for u in load_users():
        for r in load_records(u["id"]):
            rows.append({"Player":u["name"], **r})
    if rows:
        df = pd.DataFrame(rows)
        for col in ["score","correct","total","duration"]:
            if col not in df:
                df[col] = 0
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
        if "date" not in df:
            df["date"] = ""
        a,b,c,d = st.columns(4)
        a.metric("Sessions recorded", len(df))
        b.metric("Player profiles", df.Player.nunique())
        c.metric("Average score", f"{df.score.mean():.1f}%")
        d.metric("Practice time", f"{int(df.duration.sum()//60)} min")
        left,right = st.columns(2)
        with left:
            st.markdown("### Activity mix")
            st.bar_chart(df.groupby("game").size().sort_values(ascending=False))
        with right:
            st.markdown("### Average score by activity")
            st.bar_chart(df.groupby("game")["score"].mean().sort_values(ascending=False))
        st.markdown("### Player overview")
        overview = df.groupby("Player").agg(
            Sessions=("game","count"),
            **{"Average score (%)":("score","mean")},
            **{"Correct answers":("correct","sum")},
            **{"Practice time (min)":("duration",lambda x:round(x.sum()/60,1))}
        ).reset_index()
        overview["Average score (%)"] = overview["Average score (%)"].round(1)
        st.dataframe(overview, hide_index=True, use_container_width=True)
        st.markdown("### Session records")
        st.dataframe(df.sort_values("date",ascending=False), hide_index=True, use_container_width=True)
        st.download_button("⬇️ Download caregiver report (CSV)", df.to_csv(index=False),
            "mindmitra_caregiver_report.csv", "text/csv")
    else:
        st.info("No activity has been recorded yet. Completed sessions will appear here.")
    st.caption("These summaries describe engagement and recorded practice only. They are not medical assessments or diagnoses.")

# ---------- About ----------
elif page=="About":
    hero("About MindMitra","A friendly cognitive engagement platform.")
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
    """,unsafe_allow_html=True)
