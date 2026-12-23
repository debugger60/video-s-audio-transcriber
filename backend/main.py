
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
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://your-vercel-domain.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# DIRECTORIES
# --------------------------------------------------

DOWNLOAD_DIR = BASE_DIR / "downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# CHAT MEMORY
# --------------------------------------------------

# Keeps active RAG chains available during the current
# backend process. ChromaDB also stores each meeting.
chat_chains = {}


# --------------------------------------------------
# CHAT REQUEST MODEL
# --------------------------------------------------

class ChatRequest(BaseModel):
    meeting_id: str
    question: str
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


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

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

        # ------------------------------------------
        # VALIDATION
        # ------------------------------------------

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

        # ------------------------------------------
        # FILE UPLOAD
        # ------------------------------------------

        if file is not None:

            extension = Path(file.filename or "").suffix.lower()

            allowed_extensions = [
                ".mp3",
                ".wav",
                ".m4a",
                ".mp4",
                ".mpeg",
                ".mpga",
                ".webm",
                ".ogg"
            ]

            if extension not in allowed_extensions:
                raise HTTPException(
                    status_code=400,
                    detail="Unsupported audio or video format."
                )

            uploaded_path = DOWNLOAD_DIR / (
                f"{uuid.uuid4()}{extension}"
            )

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

        # ------------------------------------------
        # STEP 1: AUDIO PROCESSING
        # ------------------------------------------

        print("\n========== WAVY PIPELINE ==========")
        print(f"Source: {source}")
        print(f"Language: {language}")

        chunks = process_input(source)

        if not chunks:
            raise RuntimeError(
                "No audio chunks were generated."
            )

        print(f"Audio chunks generated: {len(chunks)}")

        # ------------------------------------------
        # STEP 2: TRANSCRIPTION
        # ------------------------------------------

        print("\nStarting transcription...")

        transcript = transcribe_all(
            chunks,
            language=language
        )

        if not transcript or not transcript.strip():
            raise RuntimeError(
                "Transcription returned an empty result."
            )

        print("Transcription completed.")

        # ------------------------------------------
        # STEP 3: GENERATE MEETING ID
        # ------------------------------------------

        meeting_id = str(uuid.uuid4())

        print(f"Meeting ID: {meeting_id}")

        # ------------------------------------------
        # STEP 4: GENERATE TITLE
        # ------------------------------------------

        print("\nGenerating meeting title...")

        title = generate_title(transcript)

        # ------------------------------------------
        # STEP 5: GENERATE SUMMARY
        # ------------------------------------------

        print("\nGenerating meeting summary...")

        meeting_summary = summarize(transcript)

        # ------------------------------------------
        # STEP 6: EXTRACT MEETING INFORMATION
        # ------------------------------------------

        print("\nExtracting action items...")

        action_items = extract_action_items(transcript)

        print("Extracting key decisions...")

        key_decisions = extract_key_decisions(transcript)

        print("Extracting open questions...")

        open_questions = extract_questions(transcript)

        # ------------------------------------------
        # STEP 7: BUILD VECTOR STORE
        # ------------------------------------------

        print("\nBuilding meeting vector store...")

        vector_store = build_vector_store(
            transcript,
            meeting_id=meeting_id
        )

        retriever = get_retriever(
            vector_store,
            k=4
        )

        # ------------------------------------------
        # STEP 8: BUILD EXISTING RAG AGENT
        # ------------------------------------------

        print("\nBuilding WAVY chat agent...")

        rag_chain = create_rag_chain(retriever)

        chat_chains[meeting_id] = rag_chain

        print("\nWAVY pipeline completed successfully.")
        print("====================================\n")

        # ------------------------------------------
        # RESPONSE TO FRONTEND
        # ------------------------------------------

        return {
            "status": "success",
            "meeting_id": meeting_id,
            "language": language,
            "title": title,
            "transcript": transcript,
            "summary": meeting_summary,
            "action_items": action_items,
            "key_decisions": key_decisions,
            "open_questions": open_questions
        }

    except HTTPException:
        raise

    except Exception as e:

        print("\n========== WAVY ERROR TRACEBACK ==========")
        traceback.print_exc()
        print("==========================================\n")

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

        meeting_id = request.meeting_id.strip()
        question = request.question.strip()

        # ------------------------------------------
        # VALIDATION
        # ------------------------------------------

        if not meeting_id or not question:
            raise HTTPException(
                status_code=400,
                detail="Meeting ID and question are required."
            )

        try:
            uuid.UUID(meeting_id)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Invalid meeting ID."
            )

        # ------------------------------------------
        # GET EXISTING RAG CHAIN
        # ------------------------------------------

        rag_chain = chat_chains.get(meeting_id)

        # If backend restarted, try loading the
        # persisted meeting collection from ChromaDB.

        if rag_chain is None:

            try:

                vector_store = load_vector_store(
                    meeting_id=meeting_id
                )

                retriever = get_retriever(
                    vector_store,
                    k=4
                )

                rag_chain = create_rag_chain(retriever)

                chat_chains[meeting_id] = rag_chain

            except Exception:
                raise HTTPException(
                    status_code=404,
                    detail="Meeting not found. Please transcribe it again."
                )

        # ------------------------------------------
        # INCLUDE RECENT CHAT HISTORY
        # ------------------------------------------

        history_text = ""

        for message in request.history[-6:]:

            role = str(message.get("role", "")).lower()
            content = str(message.get("content", "")).strip()

            if role in ["user", "assistant"] and content:

                history_text += (
                    f"\n{role.capitalize()}: {content}"
                )

        if history_text:

            final_question = (
                "Previous conversation:\n"
                f"{history_text}\n\n"
                "Current question:\n"
                f"{question}"
            )

        else:
            final_question = question

        # ------------------------------------------
        # ASK EXISTING RAG AGENT
        # ------------------------------------------

        print("\n========== WAVY CHAT ==========")
        print(f"Meeting ID: {meeting_id}")
        print(f"Question: {question}")

        answer = rag_chain.invoke(final_question)

        print(f"Answer: {answer}")
        print("===============================\n")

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

