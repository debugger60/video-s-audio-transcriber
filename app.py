
import os
import html
import tempfile
from pathlib import Path

import streamlit as st
import whisper
from dotenv import load_dotenv

# ==========================================================
# WAVY — OBSIDIAN STUDIO
# ==========================================================

load_dotenv()

st.set_page_config(
    page_title="WAVY | Obsidian Studio",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ---------------- SESSION STATE ----------------

DEFAULTS = {
    "logged_in": False,
    "username": "",
    "transcript": "",
    "audio_name": "",
    "summary": "",
    "chat_history": [],
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================================
# ANIMATED DESIGN SYSTEM
# ==========================================================

st.html("""
<style>

@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Space+Grotesk:wght@400;500;600;700&display=swap');

:root {
    --bg: #090d0c;
    --panel: #121a17;
    --panel2: #19231f;
    --mint: #b6f5d9;
    --green: #68cda0;
    --gold: #d6ad76;
    --white: #f1f3ed;
    --muted: #929e96;
    --line: rgba(182,245,217,.13);
}

/* PAGE */

html, body {
    background: var(--bg) !important;
}

.stApp {
    background: #090d0c !important;
    color: var(--white);
    font-family: 'DM Sans', sans-serif;
    overflow-x: hidden;
}

/* LIVE WALLPAPER */

.stApp::before {
    content: "";
    position: fixed;
    inset: -35%;
    z-index: 0;
    pointer-events: none;

    background:
        radial-gradient(
            ellipse at 20% 30%,
            rgba(52,145,105,.22),
            transparent 30%
        ),
        radial-gradient(
            ellipse at 80% 25%,
            rgba(183,132,76,.12),
            transparent 30%
        ),
        radial-gradient(
            ellipse at 65% 80%,
            rgba(44,111,91,.19),
            transparent 34%
        ),
        radial-gradient(
            ellipse at 10% 90%,
            rgba(65,103,79,.14),
            transparent 30%
        );

    animation: aurora 24s ease-in-out infinite alternate;
}

.stApp::after {
    content: "";
    position: fixed;
    inset: 0;
    z-index: 0;
    pointer-events: none;

    opacity: .4;

    background-image:
        radial-gradient(1px 1px at 10% 20%, #d7f7df 50%, transparent 100%),
        radial-gradient(2px 2px at 30% 80%, #b6f5d9 50%, transparent 100%),
        radial-gradient(1px 1px at 75% 30%, #ffffff 50%, transparent 100%),
        radial-gradient(1px 1px at 90% 75%, #d6ad76 50%, transparent 100%);

    background-size: 290px 290px;

    animation: stars 40s linear infinite;
}

@keyframes aurora {
    0% {
        transform: translate(-3%, -2%) scale(1);
    }
    50% {
        transform: translate(3%, 2%) scale(1.08);
    }
    100% {
        transform: translate(-1%, 4%) scale(1.04);
    }
}

@keyframes stars {
    from { background-position: 0 0; }
    to { background-position: 290px 580px; }
}

/* MAIN CONTENT */

.block-container {
    max-width: 1190px;
    padding-top: 2.2rem;
    padding-bottom: 5rem;
    position: relative;
    z-index: 2;
}

/* NAVIGATION */

.navbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 0 25px;
    border-bottom: 1px solid var(--line);
    margin-bottom: 45px;
}

.nav-brand {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 27px;
    font-weight: 700;
    letter-spacing: -2px;
}

.nav-brand span {
    color: var(--green);
}

.nav-caption {
    color: var(--muted);
    font-size: 10px;
    letter-spacing: 2px;
}

/* 3D LOGO */

.logo-stage {
    display: flex;
    justify-content: center;
    perspective: 900px;
    margin-bottom: 18px;
}

.logo-3d {
    width: 78px;
    height: 78px;
    border-radius: 23px;

    display: flex;
    justify-content: center;
    align-items: center;

    font-family: 'Space Grotesk', sans-serif;
    font-size: 43px;
    font-weight: 700;
    color: #09120e;

    background: linear-gradient(
        145deg,
        #d3f5dc,
        #75cfa0 50%,
        #347b58
    );

    box-shadow:
        0 15px 45px rgba(85,190,130,.19),
        inset 0 3px 7px rgba(255,255,255,.65),
        inset 0 -5px 9px rgba(0,0,0,.15);

    transform-style: preserve-3d;
    animation: logoFloat 5s ease-in-out infinite;

    transition: .35s ease;
}

.logo-3d:hover {
    transform: rotateY(28deg) rotateX(-15deg) scale(1.08);
}

@keyframes logoFloat {
    0%, 100% {
        transform: translateY(0) rotateY(-10deg);
    }
    50% {
        transform: translateY(-9px) rotateY(10deg);
    }
}

/* HERO */

.hero {
    text-align: center;
    max-width: 790px;
    margin: 0 auto 42px;
    animation: appear .9s ease both;
}

@keyframes appear {
    from {
        opacity: 0;
        transform: translateY(22px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.eyebrow {
    color: var(--green);
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 3px;
    text-transform: uppercase;
}

.hero-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: clamp(39px, 6vw, 70px);
    font-weight: 700;
    line-height: 1.07;
    letter-spacing: -4px;
    color: var(--white);
    margin: 20px 0;
}

.hero-title span {
    color: var(--mint);
}

.hero-description {
    max-width: 620px;
    margin: auto;
    color: var(--muted);
    font-size: 14px;
    line-height: 1.9;
}

.gold-line {
    width: 50px;
    height: 2px;
    margin: 24px auto;
    background: var(--gold);
}

/* SECTION */

.section-label {
    font-size: 10px;
    color: var(--green);
    letter-spacing: 2px;
    font-weight: 800;
    margin-bottom: 10px;
}

.section-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 25px;
    font-weight: 700;
    color: var(--white);
    letter-spacing: -.7px;
}

.description {
    color: var(--muted);
    font-size: 13px;
    line-height: 1.8;
}

/* GLASS CARDS */

div[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(18,26,23,.83);
    border: 1px solid var(--line);
    border-radius: 19px;

    box-shadow:
        0 20px 65px rgba(0,0,0,.23),
        inset 0 1px rgba(255,255,255,.025);

    backdrop-filter: blur(18px);

    transform-style: preserve-3d;
    transition:
        transform .2s ease,
        border-color .3s ease,
        box-shadow .3s ease;
}

div[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(182,245,217,.34);
    box-shadow: 0 25px 70px rgba(0,0,0,.3);
}

/* INPUTS */

div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {
    background: #0b1210 !important;
    color: var(--white) !important;
    border: 1px solid #34483d !important;
    border-radius: 10px !important;
}

div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
    border-color: var(--green) !important;
    box-shadow: 0 0 0 1px rgba(104,205,160,.3) !important;
}

div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
    background: #0b1210 !important;
    color: var(--white) !important;
    border-color: #34483d !important;
    border-radius: 10px !important;
}

label {
    color: #d1dcd4 !important;
}

/* BUTTONS */

div[data-testid="stButton"] > button,
div[data-testid="stDownloadButton"] > button {
    background: linear-gradient(
        110deg,
        #a9e8c7,
        #69bd91
    ) !important;

    color: #0b1810 !important;
    border: 1px solid rgba(200,255,220,.3) !important;
    border-radius: 11px !important;

    font-weight: 800 !important;
    min-height: 45px;

    box-shadow: 0 6px 24px rgba(104,205,160,.13);

    transition:
        transform .2s ease,
        box-shadow .25s ease,
        filter .2s ease;
}

div[data-testid="stButton"] > button:hover,
div[data-testid="stDownloadButton"] > button:hover {
    transform: translateY(-3px);
    filter: brightness(1.1);
    box-shadow: 0 12px 30px rgba(104,205,160,.27);
}

div[data-testid="stButton"] > button:active {
    transform: scale(.97);
}

/* FILE UPLOADER */

[data-testid="stFileUploader"] {
    background: rgba(8,17,13,.8);
    border: 1px dashed rgba(104,205,160,.5);
    border-radius: 15px;
    padding: 13px;
    transition: .3s ease;
}

[data-testid="stFileUploader"]:hover {
    border-color: var(--mint);
    background: rgba(25,49,36,.7);
}

/* CHAT */

[data-testid="stChatMessage"] {
    background: rgba(21,34,27,.8);
    border: 1px solid var(--line);
    border-radius: 14px;
}

[data-testid="stChatInput"] textarea {
    background: #111a15 !important;
    color: white !important;
}

/* SIDEBAR */

[data-testid="stSidebar"] {
    background: #0b1210;
    border-right: 1px solid var(--line);
}

/* TEXT */

h1, h2, h3 {
    font-family: 'Space Grotesk', sans-serif !important;
    color: var(--white) !important;
}

.stMarkdown, .stCaption {
    color: var(--white);
}

hr {
    border-color: var(--line) !important;
}

footer {
    visibility: hidden;
}

/* MOBILE */

@media(max-width: 700px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }

    .hero-title {
        font-size: 43px;
        letter-spacing: -2px;
    }

    .nav-caption {
        display: none;
    }
}

@media(prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        animation-duration: .01ms !important;
        transition-duration: .01ms !important;
    }
}

</style>

<script>
(function () {

    if (window.wavyEffectsLoaded) return;
    window.wavyEffectsLoaded = true;

    // Track the mouse position across the application.
    document.addEventListener("mousemove", function(event) {

        const x = event.clientX / window.innerWidth;
        const y = event.clientY / window.innerHeight;

        document.documentElement.style.setProperty(
            "--mouse-x", x
        );

        document.documentElement.style.setProperty(
            "--mouse-y", y
        );
    });

    // 3D mouse-follow effect on cards.
    function attachTilt() {

        const cards = document.querySelectorAll(
            'div[data-testid="stVerticalBlockBorderWrapper"]'
        );

        cards.forEach(function(card) {

            if (card.dataset.wavyTilt === "true") return;

            card.dataset.wavyTilt = "true";

            card.addEventListener("mousemove", function(event) {

                const rect = card.getBoundingClientRect();

                const x = (event.clientX - rect.left) / rect.width;
                const y = (event.clientY - rect.top) / rect.height;

                const rotateY = (x - 0.5) * 5;
                const rotateX = (0.5 - y) * 5;

                card.style.transform =
                    "perspective(1000px) rotateX(" +
                    rotateX + "deg) rotateY(" +
                    rotateY + "deg) translateY(-2px)";

            });

            card.addEventListener("mouseleave", function() {

                card.style.transform =
                    "perspective(1000px) rotateX(0deg) rotateY(0deg)";

            });

        });
    }

    attachTilt();

    // Reattach when Streamlit renders new content.
    const observer = new MutationObserver(function() {
        attachTilt();
    });

    observer.observe(document.body, {
        childList: true,
        subtree: true
    });

})();
</script>
""", unsafe_allow_javascript=True)


# ==========================================================
# HTML HELPERS
# ==========================================================

def show(content):
    st.html(content)


def show_brand():

    show("""
    <div class="navbar">
        <div class="nav-brand">WAVY<span>.</span></div>
        <div class="nav-caption">
            PERSONAL AUDIO WORKSPACE &nbsp; / &nbsp; EST. 2026
        </div>
    </div>

    <div class="logo-stage">
        <div class="logo-3d">W</div>
    </div>
    """)


# ==========================================================
# WHISPER BACKEND
# ==========================================================

@st.cache_resource(show_spinner=False)
def load_whisper_model(model_name):
    return whisper.load_model(model_name)


def transcribe_audio(uploaded_file, language, model_name):

    suffix = Path(uploaded_file.name).suffix or ".wav"
    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=suffix
        ) as temp:

            temp.write(uploaded_file.getvalue())
            temp_path = temp.name

        model = load_whisper_model(model_name)

        language_codes = {
            "English": "en",
            "Hindi": "hi"
        }

        language_code = language_codes.get(language)

        result = model.transcribe(
            temp_path,
            language=language_code,
            fp16=False,
            verbose=False
        )

        return result.get("text", "").strip()

    finally:

        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# ==========================================================
# GEMINI BACKEND
# ==========================================================

def get_gemini_response(prompt):

    try:

        from core.summarizer import get_llm

        llm = get_llm()
        response = llm.invoke(prompt)

        if hasattr(response, "content"):
            return str(response.content)

        return str(response)

    except Exception as error:

        return f"Gemini error: {error}"


# ==========================================================
# LOGIN PAGE
# ==========================================================

def login_screen():

    show_brand()

    show("""
    <div class="hero">

        <div class="eyebrow">
            A STUDIO FOR EVERY SOUND
        </div>

        <div class="hero-title">
            Every recording<br>
            has a <span>story.</span>
        </div>

        <div class="gold-line"></div>

        <div class="hero-description">
            Turn spoken words into clear transcripts,
            thoughtful notes and conversations.
            A personal workspace for everything you hear.
        </div>

    </div>
    """)

    left, center, right = st.columns([1, 1.2, 1])

    with center:

        with st.container(border=True):

            show("""
            <div class="section-label">
                YOUR PERSONAL WORKSPACE
            </div>

            <div class="section-title">
                Step inside.
            </div>

            <p class="description">
                Let's get your studio ready.
            </p>
            """)

            name = st.text_input(
                "YOUR NAME",
                placeholder="What should we call you?",
                key="login_name"
            )

            if st.button(
                "Enter WAVY  →",
                type="primary",
                use_container_width=True
            ):

                if name.strip():

                    st.session_state.username = name.strip()
                    st.session_state.logged_in = True

                    st.rerun()

                else:

                    st.warning("Please enter your name.")

    show("""
    <div style="
        text-align:center;
        color:#718078;
        font-size:10px;
        letter-spacing:3px;
        margin-top:35px;
    ">
        LISTEN · UNDERSTAND · CREATE
    </div>
    """)


# ==========================================================
# DASHBOARD
# ==========================================================

def dashboard():

    show_brand()

    # SIDEBAR

    with st.sidebar:

        show("""
        <div class="eyebrow">YOUR STUDIO</div>
        <h2>WAVY.</h2>
        """)

        st.write(
            f"Welcome, {st.session_state.username}"
        )

        st.divider()

        if st.button(
            "＋ New recording",
            use_container_width=True
        ):

            st.session_state.transcript = ""
            st.session_state.summary = ""
            st.session_state.audio_name = ""
            st.session_state.chat_history = []

            st.rerun()

        if st.button(
            "Clear conversation",
            use_container_width=True
        ):

            st.session_state.chat_history = []
            st.rerun()

        st.divider()

        if st.button(
            "Log out",
            use_container_width=True
        ):

            st.session_state.logged_in = False
            st.session_state.username = ""
            st.session_state.transcript = ""
            st.session_state.summary = ""
            st.session_state.audio_name = ""
            st.session_state.chat_history = []

            st.rerun()

        st.caption("OBSIDIAN AUDIO STUDIO")

    # WELCOME

    username = html.escape(st.session_state.username)

    show(f"""
    <div style="margin-bottom:35px;">

        <div class="eyebrow">YOUR PERSONAL STUDIO</div>

        <div class="section-title" style="font-size:34px;">
            Welcome back, <span style="color:#b6f5d9;">{username}</span>.
        </div>

        <p class="description">
            Your audio workspace is ready.
            What would you like to work on today?
        </p>

    </div>
    """)

    # AUDIO UPLOAD

    with st.container(border=True):

        show("""
        <div class="section-label">
            01 / AUDIO INPUT
        </div>

        <div class="section-title">
            Bring in your recording.
        </div>

        <p class="description">
            Upload your audio and let Whisper convert
            your speech into readable text.
        </p>
        """)

        uploaded_file = st.file_uploader(
            "SELECT AUDIO FILE",
            type=[
                "mp3",
                "wav",
                "m4a",
                "flac",
                "ogg",
                "mp4",
                "mpeg",
                "webm"
            ],
            key="audio_upload"
        )

        col1, col2 = st.columns(2)

        with col1:

            language = st.selectbox(
                "LANGUAGE",
                [
                    "Auto Detect",
                    "English",
                    "Hindi"
                ],
                key="audio_language"
            )

        with col2:

            model_name = st.selectbox(
                "WHISPER MODEL",
                [
                    "base",
                    "small",
                    "medium",
                    "large"
                ],
                index=1,
                key="whisper_model"
            )

        if uploaded_file:

            st.success(
                f"Ready: {uploaded_file.name}"
            )

            if st.button(
                "START TRANSCRIPTION  →",
                type="primary",
                use_container_width=True
            ):

                try:

                    with st.status(
                        "Processing your audio...",
                        expanded=True
                    ) as status:

                        st.write("Reading audio...")
                        st.write("Loading Whisper...")
                        st.write("Recognising speech...")

                        transcript = transcribe_audio(
                            uploaded_file,
                            language,
                            model_name
                        )

                        if not transcript:

                            raise ValueError(
                                "No speech detected in the recording."
                            )

                        st.session_state.transcript = transcript
                        st.session_state.audio_name = uploaded_file.name
                        st.session_state.summary = ""
                        st.session_state.chat_history = []

                        status.update(
                            label="Transcription completed",
                            state="complete",
                            expanded=False
                        )

                    st.success("Your transcript is ready.")

                except Exception as error:

                    st.error(
                        f"Transcription failed: {error}"
                    )

    # ======================================================
    # TRANSCRIPT
    # ======================================================

    if st.session_state.transcript:

        st.divider()

        show("""
        <div class="section-label">
            02 / TRANSCRIPTION
        </div>

        <div class="section-title">
            Words, preserved.
        </div>
        """)

        st.caption(st.session_state.audio_name)

        st.text_area(
            "YOUR TRANSCRIPT",
            value=st.session_state.transcript,
            height=300,
            key="transcript_display"
        )

        col1, col2 = st.columns(2)

        with col1:

            st.download_button(
                "DOWNLOAD TRANSCRIPT",
                data=st.session_state.transcript,
                file_name="wavy_transcript.txt",
                mime="text/plain",
                use_container_width=True
            )

        with col2:

            if st.button(
                "CREATE AI NOTES",
                use_container_width=True
            ):

                with st.spinner(
                    "Gemini is analysing your recording..."
                ):

                    prompt = f"""
You are WAVY, an intelligent audio assistant.

Analyse this transcript and create structured notes.

Include:
1. Main topic
2. Important points
3. Key takeaways
4. Action items
5. Important names or dates, if present

Do not invent information.

TRANSCRIPT:

{st.session_state.transcript}
"""

                    st.session_state.summary = (
                        get_gemini_response(prompt)
                    )

        # AI NOTES

        if st.session_state.summary:

            st.divider()

            show("""
            <div class="section-label">
                03 / AI ANALYSIS
            </div>

            <div class="section-title">
                The bigger picture.
            </div>
            """)

            with st.container(border=True):

                st.markdown(
                    st.session_state.summary
                )

        # ==================================================
        # CHAT
        # ==================================================

        st.divider()

        show("""
        <div class="section-label">
            04 / CONVERSATION
        </div>

        <div class="section-title">
            Ask your recording.
        </div>

        <p class="description">
            Have a conversation with your transcript.
            Ask questions and explore its contents.
        </p>
        """)

        for message in st.session_state.chat_history:

            with st.chat_message(message["role"]):

                st.markdown(message["content"])

        question = st.chat_input(
            "Ask WAVY something about your recording..."
        )

        if question:

            st.session_state.chat_history.append({
                "role": "user",
                "content": question
            })

            with st.chat_message("user"):

                st.markdown(question)

            with st.chat_message("assistant"):

                with st.spinner("Thinking..."):

                    previous = (
                        st.session_state.chat_history[:-1][-8:]
                    )

                    history = "\n".join(
                        f"{item['role']}: {item['content']}"
                        for item in previous
                    )

                    prompt = f"""
You are WAVY, an intelligent audio assistant.

Answer the user's questions based on the transcript.

If information is not present, say so honestly.

TRANSCRIPT:

{st.session_state.transcript}

RECENT CONVERSATION:

{history}

QUESTION:

{question}
"""

                    answer = get_gemini_response(prompt)

                    st.markdown(answer)

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": answer
            })


# ==========================================================
# APPLICATION ENTRY
# ==========================================================

if st.session_state.logged_in:
    dashboard()
else:
    login_screen()

