
import traceback
import uuid
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# --------------------------------------------------
# ENVIRONMENT
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# IMPORTS
# --------------------------------------------------

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from utils.audio_processor import process_input
from core.transcriber import transcribe_all

from core.summarizer import summarize, generate_title

from core.extractor import (
    extract_action_items,
    extract_key_decisions,
    extract_questions
)

from core.vector_store import (
    build_vector_store,
    load_vector_store,
    get_retriever
)

from core.rag_engine import create_rag_chain


# --------------------------------------------------
# FASTAPI APP
# --------------------------------------------------

app = FastAPI(
    title="WAVY API",
    description="Audio transcription and meeting intelligence backend",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# --------------------------------------------------
# STORAGE
# --------------------------------------------------

DOWNLOAD_DIR = BASE_DIR / "downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

TRANSCRIPT_DIR = BASE_DIR / "meeting_transcripts"
TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)

# In-memory cache of active RAG chains
chat_chains = {}


def get_transcript_path(meeting_id: str) -> Path:

    try:
        valid_id = str(uuid.UUID(meeting_id))
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid meeting ID."
        )

    return TRANSCRIPT_DIR / f"{valid_id}.txt"


# --------------------------------------------------
# CHAT REQUEST MODEL
# --------------------------------------------------

class ChatRequest(BaseModel):

    meeting_id: str

    question: str = Field(min_length=1)

    history: list[dict] = Field(default_factory=list)


# --------------------------------------------------
# HOME
# --------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "WAVY API is running!",
        "status": "success"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy",
        "service": "WAVY Backend"
    }


# --------------------------------------------------
# TRANSCRIPTION + MEETING INTELLIGENCE
# --------------------------------------------------

@app.post("/transcribe")
def transcribe(
    file: Optional[UploadFile] = File(default=None),
    url: Optional[str] = Form(default=None),
    language: str = Form(default="english")
):

    uploaded_path = None

    try:

        # Validate input
        if file is None and not url:

            raise HTTPException(
                status_code=400,
                detail="Upload an audio file or provide a URL."
            )

        if file is not None and url:

            raise HTTPException(
                status_code=400,
                detail="Provide either a file or a URL, not both."
            )

        if language not in ["english", "hinglish"]:

            raise HTTPException(
                status_code=400,
                detail="Language must be english or hinglish."
            )

        # Handle uploaded file
        if file is not None:

            extension = Path(file.filename or "").suffix.lower()

            allowed_extensions = [
                ".mp3", ".wav", ".m4a", ".mp4",
                ".mpeg", ".mpga", ".webm", ".ogg"
            ]

            if extension not in allowed_extensions:

                raise HTTPException(
                    status_code=400,
                    detail="Unsupported audio or video format."
                )

            uploaded_path = DOWNLOAD_DIR / f"{uuid.uuid4()}{extension}"

            with uploaded_path.open("wb") as buffer:

                while chunk := file.file.read(1024 * 1024):
                    buffer.write(chunk)

            if uploaded_path.stat().st_size == 0:

                raise HTTPException(
                    status_code=400,
                    detail="Uploaded file is empty."
                )

            source = str(uploaded_path)

        else:

            if not url.startswith(("https://", "http://")):

                raise HTTPException(
                    status_code=400,
                    detail="Please provide a valid URL."
                )

            source = url

        # Process audio
        print("\n========== WAVY TRANSCRIPTION ==========")
        print(f"Source: {source}")
        print(f"Language: {language}")

        chunks = process_input(source)

        if not chunks:
            raise RuntimeError("No audio chunks were generated.")

        print(f"Generated chunks: {len(chunks)}")

        # Transcription
        transcript = transcribe_all(
            chunks,
            language=language
        )

        if not transcript or not transcript.strip():
            raise RuntimeError("Transcription returned empty.")

        print("Transcription completed.")

        # Generate meeting information
        title = generate_title(transcript)

        summary = summarize(transcript)

        action_items = extract_action_items(transcript)

        decisions = extract_key_decisions(transcript)

        questions = extract_questions(transcript)

        # Create unique meeting ID
        meeting_id = str(uuid.uuid4())

        # Save full transcript for future chat sessions
        transcript_path = get_transcript_path(meeting_id)

        transcript_path.write_text(
            transcript,
            encoding="utf-8"
        )

        print("Full transcript saved.")

        # Build vector store
        vector_store = build_vector_store(
            transcript,
            meeting_id=meeting_id
        )

        # Improved retrieval: 8 chunks using MMR
        retriever = get_retriever(
            vector_store,
            k=8
        )

        # IMPORTANT: Pass full transcript to RAG chain
        rag_chain = create_rag_chain(
            retriever,
            transcript=transcript
        )

        # Cache chain
        chat_chains[meeting_id] = rag_chain

        print("Meeting intelligence completed.")
        print("RAG chain created with full transcript.")
        print("========================================\n")

        return {
            "status": "success",
            "meeting_id": meeting_id,
            "language": language,
            "title": title,
            "transcript": transcript,
            "summary": summary,
            "action_items": action_items,
            "key_decisions": decisions,
            "open_questions": questions
        }

    except HTTPException:
        raise

    except Exception as e:

        print("\n========== WAVY ERROR ==========")
        traceback.print_exc()
        print("================================\n")

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:

        if uploaded_path and uploaded_path.exists():
            uploaded_path.unlink(missing_ok=True)

        if file:
            file.file.close()


# --------------------------------------------------
# CHAT WITH MEETING
# --------------------------------------------------

@app.post("/chat")
def chat(request: ChatRequest):

    try:

        meeting_id = request.meeting_id
        question = request.question.strip()

        if not question:

            raise HTTPException(
                status_code=400,
                detail="Question cannot be empty."
            )

        # Get saved transcript
        transcript_path = get_transcript_path(meeting_id)

        transcript = None

        if transcript_path.exists():

            transcript = transcript_path.read_text(
                encoding="utf-8"
            )

        # Get existing RAG chain
        rag_chain = chat_chains.get(meeting_id)

        # Rebuild chain if server restarted
        if rag_chain is None:

            vector_store = load_vector_store(
                meeting_id=meeting_id
            )

            retriever = get_retriever(
                vector_store,
                k=8
            )

            rag_chain = create_rag_chain(
                retriever,
                transcript=transcript
            )

            chat_chains[meeting_id] = rag_chain

        # Include previous messages for follow-up questions
        history_text = ""

        for message in request.history[-6:]:

            role = message.get("role", "user")
            content = message.get("content", "")

            if content:

                history_text += f"{role}: {content}\n"

        contextual_question = question

        if history_text:

            contextual_question = (
                f"Previous conversation:\n"
                f"{history_text}\n\n"
                f"Current question: {question}"
            )

        # Ask WAVY AI agent
        answer = rag_chain.invoke(contextual_question)

        return {
            "status": "success",
            "meeting_id": meeting_id,
            "question": question,
            "answer": answer
        }

    except HTTPException:
        raise

    except Exception as e:

        print("\n========== WAVY CHAT ERROR ==========")
        traceback.print_exc()
        print("=====================================\n")

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
