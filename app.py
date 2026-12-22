import html
import json
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from utils.audio_processor import process_input
from core.transcriber import transcribe_all
from core.summarizer import summarize, generate_title
from core.extractor import extract_action_items, extract_key_decisions, extract_questions
from core.rag_engine import build_rag_chain, ask_question

try:
    from fpdf import FPDF
except ImportError:
    FPDF = None

st._config.set_option("theme.base", "light")
st._config.set_option("theme.primaryColor", "#D94F4A")
st.set_page_config(page_title="Meeting Deck", page_icon="🎙️", layout="wide")

HISTORY_FILE = Path("history/meetings.json")
UPLOAD_DIR = Path("downloads")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;800&family=Atkinson+Hyperlegible:wght@400;700&display=swap');

.stApp { background: #12454B; font-family: 'Atkinson Hyperlegible', sans-serif; }
header[data-testid="stHeader"] { background: transparent; }

.wave { position: fixed; left: 0; right: 0; bottom: 0; height: 240px; pointer-events: none;
  background-repeat: repeat-x; background-size: 1200px 100%; animation: drift linear infinite; }
.w1 { opacity: .35; animation-duration: 26s;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1200' height='200' preserveAspectRatio='none'%3E%3Cpath d='M0 100Q150 30 300 100T600 100T900 100T1200 100V200H0Z' fill='%238FD0B8'/%3E%3C/svg%3E"); }
.w2 { opacity: .45; height: 180px; animation-duration: 17s; animation-direction: reverse;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1200' height='200' preserveAspectRatio='none'%3E%3Cpath d='M0 100Q150 40 300 100T600 100T900 100T1200 100V200H0Z' fill='%23F2B134'/%3E%3C/svg%3E"); }
.w3 { opacity: .6; height: 120px; animation-duration: 11s;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1200' height='200' preserveAspectRatio='none'%3E%3Cpath d='M0 100Q150 20 300 100T600 100T900 100T1200 100V200H0Z' fill='%23EF6F6C'/%3E%3C/svg%3E"); }
@keyframes drift { to { background-position-x: 1200px; } }

.block-container { position: relative; z-index: 1; background: #F7F9F4; color: #14292D;
  max-width: 1050px; margin-top: 3.5rem; margin-bottom: 9rem; padding: 2.2rem 2.5rem;
  border-radius: 6px 28px 6px 28px; box-shadow: 10px 10px 0 #0B2F34; }

h1, h2, h3, .big { font-family: 'Bricolage Grotesque', sans-serif !important; color: #14292D; }

section[data-testid="stSidebar"] { background: #FFF4D6; border-right: 5px solid #F2B134; }

.hero { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap;
  gap: 1rem; border-bottom: 3px solid #14292D; padding-bottom: 1rem; margin-bottom: 1.4rem; }
.hero .big { font-size: clamp(2rem, 5vw, 3.4rem); font-weight: 800; line-height: 1.05; }
.eq { display: flex; align-items: flex-end; gap: 5px; height: 56px; }
.eq i { width: 8px; height: 100%; background: #D94F4A; border-radius: 4px; transform-origin: bottom;
  animation: bounce 1.1s ease-in-out infinite alternate; }
.eq i:nth-child(2n) { background: #F2B134; animation-duration: .7s; }
.eq i:nth-child(3n) { background: #12454B; animation-duration: .9s; }
@keyframes bounce { from { transform: scaleY(.18); } to { transform: scaleY(1); } }

.tape { display: flex; justify-content: center; align-items: center; gap: 70px; background: #14292D;
  border-radius: 18px; padding: 28px; margin: 1rem 0; border-bottom: 10px solid #F2B134; }
.reel { width: 84px; height: 84px; border-radius: 50%; border: 12px dashed #F7F9F4;
  animation: spin 2.4s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.stat { padding: .9rem 1.1rem; border: 2px solid #14292D; border-radius: 14px; box-shadow: 4px 4px 0 #14292D; }
.stat .big { display: block; font-size: 2rem; font-weight: 800; }

.stButton button, .stDownloadButton button { border: 2px solid #14292D; border-radius: 12px;
  font-weight: 700; box-shadow: 3px 3px 0 #14292D; transition: transform .15s, box-shadow .15s; }
.stButton button:hover, .stDownloadButton button:hover { transform: translate(-2px,-2px); box-shadow: 6px 6px 0 #14292D; }
.stButton button:active, .stDownloadButton button:active { transform: translate(3px,3px); box-shadow: 0 0 0 #14292D; }

@media (max-width: 700px) { .block-container { padding: 1.2rem; } }
@media (prefers-reduced-motion: reduce) { .wave, .eq i, .reel { animation: none; } }
</style>
<div class="wave w1"></div><div class="wave w2"></div><div class="wave w3"></div>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------- helpers ----------
def load_history():
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def save_history(items):
    HISTORY_FILE.parent.mkdir(exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def to_text(value):
    if isinstance(value, (list, tuple)):
        return "\n".join(f"- {v}" for v in value)
    return str(getattr(value, "content", value))


def report(m):
    return (f"{m['title']}\n{m['date']}\n\nSUMMARY\n{m['summary']}\n\nACTION ITEMS\n{m['actions']}"
            f"\n\nKEY DECISIONS\n{m['decisions']}\n\nOPEN QUESTIONS\n{m['questions']}"
            f"\n\nTRANSCRIPT\n{m['transcript']}\n")


def make_pdf(text):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    safe = text.replace("**", "").encode("latin-1", "replace").decode("latin-1")
    pdf.multi_cell(0, 6, safe, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def go(page, meeting_id=None):
    st.session_state.page = page
    if meeting_id:
        st.session_state.current = meeting_id


def delete(meeting_id):
    save_history([m for m in load_history() if m["id"] != meeting_id])
    st.session_state.chains.pop(meeting_id, None)
    st.session_state.chats.pop(meeting_id, None)


def tape(message):
    return (f'<div class="tape"><div class="reel"></div><div class="reel"></div></div>'
            f'<p style="text-align:center"><b>{message}</b></p>')


def process(source, language):
    screen = st.empty()
    bar = st.progress(0)

    def step(pct, message):
        screen.markdown(tape(message), unsafe_allow_html=True)
        bar.progress(pct)

    try:
        step(5, "Preparing your audio")
        chunks = process_input(source)
        step(20, "Listening and writing the transcript. Long recordings take a while.")
        transcript = to_text(transcribe_all(chunks, language))
        if not transcript.strip():
            raise ValueError("No speech was found in this recording.")
        step(55, "Writing the title and summary")
        title = to_text(generate_title(transcript)).strip().strip('"*# ')
        summary = to_text(summarize(transcript))
        step(70, "Picking out tasks, decisions and questions")
        actions = to_text(extract_action_items(transcript))
        decisions = to_text(extract_key_decisions(transcript))
        questions = to_text(extract_questions(transcript))
        step(90, "Getting the chat ready")
        chain = build_rag_chain(transcript)
    except Exception as e:
        screen.empty()
        bar.empty()
        st.error(f"Processing stopped: {e}. Check the link or file, your internet and your API key, then try again.")
        return

    meeting = {"id": uuid.uuid4().hex, "title": title, "date": datetime.now().strftime("%d %b %Y, %I:%M %p"),
               "transcript": transcript, "summary": summary, "actions": actions,
               "decisions": decisions, "questions": questions}
    save_history([meeting] + load_history())
    st.session_state.chains[meeting["id"]] = chain
    st.session_state.current = meeting["id"]
    st.session_state.done = True
    st.rerun()


# ---------- state and navigation ----------
st.session_state.setdefault("page", "Home")
st.session_state.setdefault("current", None)
st.session_state.setdefault("chains", {})
st.session_state.setdefault("chats", {})

history = load_history()

with st.sidebar:
    st.title("🎙️ Meeting Deck")
    st.radio("Go to", ["Home", "New meeting", "Results", "History"], key="page")
    if history:
        st.subheader("Recent")
        for m in history[:5]:
            st.button(m["title"][:40], key="side" + m["id"], on_click=go,
                      args=("Results", m["id"]), width="stretch")

page = st.session_state.page
st.markdown('<div class="hero"><div class="big">Your meetings,<br>ready to read.</div>'
            '<div class="eq">' + "<i></i>" * 14 + "</div></div>", unsafe_allow_html=True)

# ---------- pages ----------
if page == "Home":
    words = sum(len(m["transcript"].split()) for m in history)
    latest = history[0]["date"].split(",")[0] if history else "None yet"
    for col, label, value in zip(st.columns(3), ["Meetings saved", "Words transcribed", "Last meeting"],
                                 [len(history), f"{words:,}", latest]):
        col.markdown(f'<div class="stat">{label}<span class="big">{value}</span></div>', unsafe_allow_html=True)
    st.write("")
    st.button("➕ Add a new meeting", type="primary", on_click=go, args=("New meeting",))
    st.subheader("Recent tasks")
    if not history:
        st.info("Add your first recording and its tasks will show up here.")
    for m in history[:3]:
        with st.expander(f"{m['title']} ({m['date']})", expanded=m is history[0]):
            st.markdown(m["actions"])
            st.button("Open meeting", key="home" + m["id"], on_click=go, args=("Results", m["id"]))

elif page == "New meeting":
    st.subheader("Add your recording")
    mode = st.radio("Source", ["YouTube link", "Upload a file"], horizontal=True)
    if mode == "YouTube link":
        link = st.text_input("Paste the YouTube link", placeholder="https://www.youtube.com/watch?v=...")
        upload = None
    else:
        upload = st.file_uploader("Choose an audio or video file",
                                  type=["mp3", "wav", "m4a", "mp4", "mkv", "webm", "ogg", "flac"])
        link = ""
    language = st.selectbox("Spoken language", ["English", "Hinglish"]).lower()
    if st.button("▶ Start transcribing", type="primary"):
        if upload:
            UPLOAD_DIR.mkdir(exist_ok=True)
            path = UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{Path(upload.name).name}"
            path.write_bytes(upload.getbuffer())
            process(str(path), language)
        elif link.strip().startswith("http"):
            process(link.strip(), language)
        else:
            st.warning("Paste a full link or upload a file first.")

elif page == "Results":
    m = next((x for x in history if x["id"] == st.session_state.current), history[0] if history else None)
    if not m:
        st.info("No results yet.")
        st.button("Add a meeting", on_click=go, args=("New meeting",))
        st.stop()
    if st.session_state.pop("done", False):
        st.balloons()
        st.toast("Your meeting is ready")

    st.header(m["title"])
    st.caption(m["date"])
    left, right, _ = st.columns([1, 1, 2])
    left.download_button("⬇ Download TXT", report(m), "meeting.txt", key="txt", width="stretch")
    if FPDF:
        right.download_button("⬇ Download PDF", make_pdf(report(m)), "meeting.pdf",
                              "application/pdf", key="pdf", width="stretch")
    else:
        right.caption("For PDF: pip install fpdf2")

    tabs = st.tabs(["Summary", "Action items", "Decisions", "Open questions", "Transcript", "Chat"])
    for tab, field in zip(tabs[:4], ["summary", "actions", "decisions", "questions"]):
        tab.markdown(m[field])
    tabs[4].text_area("Full transcript", m["transcript"], height=380)

    with tabs[5]:
        chat = st.session_state.chats.setdefault(m["id"], [])
        picked = None
        ideas = ["What were the main points?", "Who has to do what?", "What is still undecided?"]
        for col, idea in zip(st.columns(3), ideas):
            if col.button(idea, width="stretch"):
                picked = idea
        box = st.container(height=340)
        for role, text in chat:
            box.chat_message(role).markdown(text)
        question = st.chat_input("Ask about this meeting") or picked
        if question:
            box.chat_message("user").markdown(question)
            try:
                with st.spinner("Searching the transcript"):
                    if m["id"] not in st.session_state.chains:
                        st.session_state.chains[m["id"]] = build_rag_chain(m["transcript"])
                    answer = to_text(ask_question(st.session_state.chains[m["id"]], question))
                box.chat_message("assistant").markdown(answer)
                chat += [("user", question), ("assistant", answer)]
            except Exception as e:
                st.error(f"Could not answer: {e}")

else:
    st.subheader("Meeting history")
    search = st.text_input("Search by title or words spoken").lower()
    found = [m for m in history if search in (m["title"] + m["transcript"]).lower()]
    if not found:
        st.info("No meetings found.")
    for m in found:
        with st.container(border=True):
            info, open_col, del_col = st.columns([5, 1, 1])
            info.markdown(f"<b>{html.escape(m['title'])}</b><br>{m['date']}", unsafe_allow_html=True)
            open_col.button("Open", key="o" + m["id"], on_click=go, args=("Results", m["id"]), width="stretch")
            with del_col.popover("Delete"):
                st.button("Yes, delete", key="d" + m["id"], on_click=delete, args=(m["id"],))