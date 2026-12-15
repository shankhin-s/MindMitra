"""
MindMitra — Cognitive Games
Run: streamlit run mindmitra.py
Core dependencies: streamlit>=1.37, pandas
Optional voice transcription: SpeechRecognition + PyAudio (or a supported audio backend).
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
  background: radial-gradient(ellipse at 12% 0%, #182443 0%, #0b1020 42%, #070a12 100%);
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
 border:1px solid rgba(190,205,255,.19); border-radius:22px;
 padding:22px; box-shadow:0 18px 50px rgba(0,0,0,.25),inset 0 1px rgba(255,255,255,.10);
 backdrop-filter:blur(18px); -webkit-backdrop-filter:blur(18px);
}
.hero {
 background:linear-gradient(115deg,rgba(91,76,210,.34),rgba(0,190,220,.16));
 border:1px solid rgba(165,180,255,.22); border-radius:26px;
 padding:28px 30px; margin:5px 0 22px;
 box-shadow:0 18px 55px rgba(0,0,0,.22);
}
.hero h1 {margin:0 0 8px;font-size:2.25rem;}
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
 font-size:2rem;font-weight:800;letter-spacing:-.04em;color:#7ce7ff;
 padding:12px 18px;border-radius:16px;text-align:center;
 background:rgba(37,190,220,.10);border:1px solid rgba(70,210,245,.28);
}
.option-note {color:#b8c2dc;font-size:.92rem;}
@media(prefers-reduced-motion:no-preference) {
 .glass,.hero {animation:rise .45s ease both;}
 @keyframes rise {from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
}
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

# ---------- Question bank ----------
BANK = {
"Memory Match": [
 ("Which item is commonly used to unlock a door?",["Key","Spoon","Book","Leaf"],0,"A key is used to unlock many doors."),
 ("Which of these is a fruit?",["Apple","Bell","Clock","Chair"],0,"An apple is a fruit."),
 ("Which object tells the time?",["Clock","Cup","Ball","Brush"],0,"A clock displays the time."),
 ("Which one is a flower?",["Rose","Plate","Shoe","Cloud"],0,"A rose is a flower."),
 ("Which item is used when it rains?",["Umbrella","Pillow","Fork","Notebook"],0,"An umbrella helps keep rain off you."),
 ("Which animal lives in water?",["Fish","Cat","Horse","Hen"],0,"Fish live in water.")
],
"Number Recall": [
 ("What number comes next? 2, 4, 6, 8, …",["9","10","11","12"],1,"The sequence increases by 2."),
 ("What number comes next? 5, 10, 15, …",["18","19","20","25"],2,"The sequence increases by 5."),
 ("Which number is the largest?",["14","41","24","34"],1,"41 is greater than the other choices."),
 ("What is 7 + 6?",["11","12","13","14"],2,"7 plus 6 equals 13."),
 ("What number comes before 30?",["28","29","31","32"],1,"29 comes immediately before 30.")
],
"Word Recall": [
 ("Which word is related to a garden?",["Flower","Engine","Wallet","Keyboard"],0,"Flowers commonly grow in gardens."),
 ("Which word means the opposite of 'hot'?",["Cold","Warm","Bright","Fast"],0,"Cold is the opposite of hot."),
 ("Which is a type of fruit?",["Mango","Carpet","Window","Bottle"],0,"Mango is a fruit."),
 ("Which word completes the phrase: 'A cup of…'?",["Tea","Stone","Shoe","Paper"],0,"Tea is commonly served in a cup."),
 ("Which word is a place to borrow books?",["Library","Bakery","Garage","Airport"],0,"Libraries lend books.")
],
"Pattern Match": [
 ("Choose the next shape: circle, square, circle, square, …",["Circle","Triangle","Star","Rectangle"],0,"The pattern alternates circle and square."),
 ("Choose the next letter: A, C, E, G, …",["H","I","J","K"],1,"The sequence skips one letter each time."),
 ("Choose the next number: 1, 2, 4, 8, …",["10","12","14","16"],3,"Each number is doubled."),
 ("Which pattern repeats? red, blue, red, blue, …",["Red","Green","Yellow","Purple"],0,"The two-colour pattern repeats.")
],
"Everyday Knowledge": [
 ("Which room is usually used for cooking?",["Kitchen","Bedroom","Garage","Bathroom"],0,"Cooking is usually done in a kitchen."),
 ("What should you do before crossing a road?",["Look both ways","Close your eyes","Run without looking","Use a phone"],0,"Check traffic in both directions before crossing."),
 ("Which item helps you brush your teeth?",["Toothbrush","Comb","Spoon","Towel"],0,"A toothbrush is used to clean teeth."),
 ("Which season is often the coldest?",["Winter","Summer","Spring","Monsoon"],0,"Winter is generally the coldest season.")
],
"Word Meaning": [
 ("What does 'tiny' mean?",["Very small","Very loud","Very old","Very fast"],0,"Tiny means very small."),
 ("What does 'begin' mean?",["Start","Finish","Forget","Sleep"],0,"Begin means to start."),
 ("Which word is closest in meaning to 'happy'?",["Joyful","Angry","Tired","Worried"],0,"Joyful is similar to happy."),
 ("What is the opposite of 'early'?",["Late","Soon","Quick","First"],0,"Late is the opposite of early.")
]
}
DIFFICULTY = {"Easy":(3,60),"Medium":(5,50),"Hard":(7,40)}
GAMES = list(BANK)

def make_questions(game, difficulty):
    count, seconds = DIFFICULTY[difficulty]
    source = BANK[game]
    chosen = random.sample(source, min(count,len(source)))
    # Reuse with shuffled options only when a game has fewer questions than requested.
    while len(chosen)<count: chosen += random.sample(source, min(count-len(chosen),len(source)))
    out=[]
    for q,opts,answer,explain in chosen:
        pairs=list(enumerate(opts)); random.shuffle(pairs)
        newopts=[p[1] for p in pairs]
        newanswer=next(i for i,p in enumerate(pairs) if p[0]==answer)
        out.append({"q":q,"options":newopts,"answer":newanswer,"explain":explain})
    return out, seconds

def begin_game(game, difficulty):
    qs, seconds=make_questions(game,difficulty)
    st.session_state.play={"game":game,"difficulty":difficulty,"questions":qs,"index":0,
       "score":0,"answered":False,"selected":None,"started":time.time(),
       "deadline":time.time()+seconds*len(qs),"seconds_per_question":seconds,
       "paused":False,"remaining":seconds*len(qs),"finished":False,"saved":False}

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

def speak(text, key):
    # Browser-native speech synthesis; no external TTS service required.
    safe=json.dumps(str(text))
    st.components.v1.html(f"""<script>
    try {{ const u=new SpeechSynthesisUtterance({safe}); u.rate=1; u.volume=1;
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u); }} catch(e) {{}}
    </script>""",height=0)

def transcribe_audio(audio):
    if audio is None: return None, "Record an answer first."
    try:
        import speech_recognition as sr
        recognizer=sr.Recognizer()
        with sr.AudioFile(audio) as source: clip=recognizer.record(source)
        return recognizer.recognize_google(clip), ""
    except ImportError:
        return None, "Voice transcription needs the optional SpeechRecognition package and a supported audio backend."
    except Exception as e:
        return None, f"Could not recognise speech: {e}"
# ---------- Session and profile ----------
if "uid" not in st.session_state: st.session_state.uid=None
if "page" not in st.session_state: st.session_state.page="Home"
if "play" not in st.session_state: st.session_state.play=None

users=load_users()
if st.session_state.uid and not any(u["id"]==st.session_state.uid for u in users):
    st.session_state.uid=None

if not users or not st.session_state.uid:
    st.markdown('<div class="hero"><h1>🧠 MindMitra</h1><p>A calm, welcoming space for brain games and cognitive practice.</p></div>',unsafe_allow_html=True)
    if users and not st.session_state.uid:
        st.subheader("Choose a player")
        cols=st.columns(min(4,len(users)))
        for col,u in zip(cols,users):
            with col:
                st.markdown(f'<div class="glass"><h3>{u["avatar"]} {html.escape(u["name"])}</h3></div>',unsafe_allow_html=True)
                if st.button("Play",key="login_"+u["id"],use_container_width=True):
                    if u.get("pin_hash"): st.session_state.pending=u["id"]
                    else: st.session_state.uid=u["id"]; st.rerun()
        if st.session_state.get("pending"):
            u=next(x for x in users if x["id"]==st.session_state.pending)
            pin=st.text_input("Enter your 4-digit PIN",type="password",max_chars=4)
            if st.button("Unlock profile"):
                if verify_pin(u,pin): st.session_state.uid=u["id"]; st.session_state.pop("pending",None); st.rerun()
                else: st.error("Incorrect PIN.")
    with st.expander("Create a player profile",expanded=not users):
        with st.form("create_profile"):
            name=st.text_input("Name",max_chars=20)
            avatar=st.selectbox("Avatar",["🙂","👵","👴","👩","👨","🧑","🌸","🌻","⭐"])
            pin=st.text_input("Optional 4-digit PIN",type="password",max_chars=4)
            create=st.form_submit_button("Create profile")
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
    page=st.radio("Navigate",["Home","Play Games","My Progress","Caregiver Dashboard","Accessibility","About"],key="nav")
    st.session_state.page=page
    st.divider()
    st.markdown("**Today's practice**")
    today=sum(1 for r in records if r.get("date","").startswith(date.today().isoformat()))
    st.progress(min(today/3,1),text=f"{today} of 3 activities")
    st.toggle("Voice assistance",key="voice_enabled",value=True)
    st.toggle("Larger text",key="large_text",value=False)
    if st.button("Switch player",use_container_width=True):
        st.session_state.uid=None; st.session_state.play=None; st.rerun()

if st.session_state.get("large_text"):
    st.markdown("<style>.stApp p,.stApp label,.stApp button{font-size:1.12rem!important}</style>",unsafe_allow_html=True)

def hero(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>',unsafe_allow_html=True)

# ---------- Home ----------
if page=="Home":
    hour=datetime.now().hour
    greeting="Good morning" if hour<12 else "Good afternoon" if hour<17 else "Good evening"
    hero(f"{greeting}, {user['name']} 👋","Choose a short activity, enjoy the challenge and track your progress.")
    total=len(records); avg=round(sum(r.get("score",0) for r in records)/total,1) if total else 0
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Games played",total); c2.metric("Average score",f"{avg}%")
    c3.metric("Best score",f"{max([r.get('score',0) for r in records],default=0)}%")
    c4.metric("Game types",len({r.get("game") for r in records}))
    st.subheader("Pick up where you like")
    cols=st.columns(3)
    for i,g in enumerate(GAMES[:3]):
        with cols[i]:
            st.markdown(f'<div class="glass"><h3>{["🧩","🔢","🔤"][i]} {g}</h3><p class="option-note">A short multiple-choice brain activity.</p></div>',unsafe_allow_html=True)
            if st.button("Play now",key="home_"+g,use_container_width=True):
                st.session_state.selected_game=g; st.session_state.page="Play Games"; st.rerun()
    st.subheader("Explore more games")
    st.write("Pattern Match · Everyday Knowledge · Word Meaning")
    if records:
        st.subheader("Recent activity")
        st.dataframe(pd.DataFrame(records[-5:][::-1]),hide_index=True,use_container_width=True)

# ---------- Game screen and live countdown ----------
elif page=="Play Games":
    hero("🎮 Game Library","Choose a game and difficulty. Each round has its own countdown timer.")
    if st.session_state.play is None or st.session_state.play.get("finished"):
        selected=st.selectbox("Choose a game",GAMES,index=GAMES.index(st.session_state.get("selected_game",GAMES[0])))
        difficulty=st.radio("Difficulty",list(DIFFICULTY),horizontal=True)
        n,secs=DIFFICULTY[difficulty]
        st.markdown(f'<div class="glass"><h3>{selected}</h3><p>Answer {n} questions. You have {secs} seconds per question, with a total round timer.</p><p class="option-note">Select an answer, submit it, read the feedback, then continue.</p></div>',unsafe_allow_html=True)
        if st.button("▶ Start game",use_container_width=True):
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
            total_time=p["seconds_per_question"]*len(p["questions"])
            mins,secs=divmod(remaining,60)
            st.markdown(f'<div class="timer">⏳ {mins:02d}:{secs:02d} remaining</div>',unsafe_allow_html=True)
            st.progress(remaining/max(total_time,1),text=f"Question {p['index']+1} of {len(p['questions'])}")
            if remaining<=0:
                finish_game(timed_out=True); st.rerun(); return
            if p["paused"]:
                st.warning("Game paused.")
                if st.button("▶ Resume",key="resume"): p["deadline"]=time.time()+p["remaining"]; p["paused"]=False; st.rerun()
                return
            q=p["questions"][p["index"]]
            st.markdown(f'<div class="glass"><p class="option-note">{p["game"]} · {p["difficulty"]}</p><h2>{html.escape(q["q"])}</h2></div>',unsafe_allow_html=True)
            if st.session_state.get("voice_enabled"):
                a,b=st.columns(2)
                with a:
                    if st.button("🔊 Read question",key=f"read_{p['index']}"): speak(q["q"]+" Option A. "+q["options"][0]+". Option B. "+q["options"][1]+". Option C. "+q["options"][2]+". Option D. "+q["options"][3],p["index"])
                with b:
                    recording=st.audio_input("🎙️ Record spoken answer",key=f"audio_{p['index']}")
                    if recording:
                        transcript,err=transcribe_audio(recording)
                        if err: st.info(err)
                        elif transcript:
                            st.caption("Heard: "+transcript)
                            match=re.search(r"\b(?:option\s*)?([abcd])\b",transcript.lower())
                            if match: p["selected"]=ord(match.group(1))-97
                            else:
                                for ix,opt in enumerate(q["options"]):
                                    if opt.casefold() in transcript.casefold(): p["selected"]=ix; break
                            if p["selected"] is not None: st.success(f"Selected option {chr(65+p['selected'])}.")
            if not p["answered"]:
                labels=[f"{chr(65+i)}. {v}" for i,v in enumerate(q["options"])]
                current=p["selected"]
                choice=st.radio("Choose one answer",range(4),index=current,
                    format_func=lambda i:labels[i],key=f"choice_{p['index']}")
                p["selected"]=choice
                if st.button("Submit answer",key=f"submit_{p['index']}",use_container_width=True):
                    p["answered"]=True
                    p["was_correct"]=(choice==q["answer"])
                    if p["was_correct"]: p["score"]+=1
                    st.rerun()
            else:
                if p["was_correct"]: st.success("✓ Correct answer!")
                else: st.error(f"Not quite. Correct answer: {chr(65+q['answer'])}. {q['options'][q['answer']]}")
                st.info(q["explain"])
                if st.session_state.get("voice_enabled"):
                    speak(("Correct. " if p["was_correct"] else "Incorrect. The correct answer is "+q["options"][q["answer"]]+". ")+q["explain"],"feedback")
                if st.button("Next question →",key=f"next_{p['index']}",use_container_width=True):
                    if p["index"]+1>=len(p["questions"]): finish_game()
                    else:
                        p["index"]+=1; p["answered"]=False; p["selected"]=None
                    st.rerun()
            c1,c2=st.columns(2)
            with c1:
                if st.button("⏸ Pause",key=f"pause_{p['index']}"):
                    p["remaining"]=remaining; p["paused"]=True; st.rerun()
            with c2:
                if st.button("↻ Restart round",key="restart_round"):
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
        if st.button("Play again",use_container_width=True): st.session_state.play=None; st.rerun()# ---------- Progress ----------
elif page=="My Progress":
    hero("📈 My Progress","Your personal activity history and practice trends.")
    if not records: st.info("No completed games yet. Start a game to build your history.")
    else:
        scores=[int(r.get("score",0)) for r in records]
        a,b,c,d=st.columns(4)
        a.metric("Games played",len(records)); b.metric("Average score",f"{sum(scores)/len(scores):.1f}%")
        c.metric("Best score",f"{max(scores)}%"); d.metric("Correct answers",sum(int(r.get("correct",0)) for r in records))
        trend=pd.DataFrame({"Score (%)":scores[-30:]},index=range(1,min(len(scores),30)+1))
        st.line_chart(trend)
        st.subheader("Recent game history")
        st.dataframe(pd.DataFrame(records[::-1]),hide_index=True,use_container_width=True)

# ---------- Caregiver ----------
elif page=="Caregiver Dashboard":
    hero("🤝 Caregiver Dashboard","A simple overview of recorded game activity.")
    rows=[]
    for u in load_users():
        for r in load_records(u["id"]): rows.append({"Player":u["name"],**r})
    if rows:
        df=pd.DataFrame(rows)
        a,b,c=st.columns(3); a.metric("Games recorded",len(df)); b.metric("Players",df.Player.nunique()); c.metric("Average score",f"{df.score.mean():.1f}%")
        st.dataframe(df.sort_values("date",ascending=False),hide_index=True,use_container_width=True)
        st.download_button("Download activity CSV",df.to_csv(index=False),"mindmitra_activity.csv","text/csv")
    else: st.info("No activity has been recorded yet.")
    st.caption("Game scores are for engagement only. They are not a medical assessment or diagnosis.")

# ---------- Accessibility ----------
elif page=="Accessibility":
    hero("♿ Accessibility","Adjust how MindMitra presents questions and feedback.")
    st.toggle("Voice assistance",key="voice_enabled")
    st.toggle("Larger text",key="large_text")
    st.write("Questions and answer feedback can be read aloud using your browser's speech synthesis.")
    st.write("For voice answers, record a short response and say “option A”, “option B”, “option C” or “option D”.")
    st.info("Speech transcription requires the optional SpeechRecognition package and a supported audio backend. Microphone permission must be granted by your browser.")

# ---------- About ----------
elif page=="About":
    hero("About MindMitra","A friendly cognitive engagement platform.")
    st.markdown("""
    <div class="glass">
    <h3>Included activities</h3>
    <p>Memory Match · Number Recall · Word Recall · Pattern Match · Everyday Knowledge · Word Meaning</p>
    <h3>How rounds work</h3>
    <p>Choose a difficulty, answer multiple-choice questions before the timer ends, review feedback and see your score.</p>
    <h3>Privacy and wellbeing</h3>
    <p>Player history is stored locally in the app's data folder. This application is an educational engagement tool, not a medical device.</p>
    </div>
    """,unsafe_allow_html=True)
