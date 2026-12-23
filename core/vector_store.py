
import os
import re

from langchain_chroma import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

CHROMA_DIR = os.path.join(BASE_DIR, "vector_db")

COLLECTION_NAME = "meeting_transcript"

EMBEDDING_MODEL = "all-MiniLM-L6-v2"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150

RETRIEVAL_K = 8
FETCH_K = 20


# ==================================================
# EMBEDDINGS
# ==================================================

def get_embeddings():

    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"}
    )


# ==================================================
# COLLECTION NAME
# ==================================================

def get_collection_name(meeting_id: str = None) -> str:

    if not meeting_id:
        return COLLECTION_NAME

    safe_id = re.sub(
        r"[^a-zA-Z0-9_-]",
        "_",
        str(meeting_id)
    )

    safe_id = safe_id[:50]

    return f"meeting_{safe_id}"


# ==================================================
# BUILD VECTOR STORE
# ==================================================

def build_vector_store(
    transcript: str,
    meeting_id: str = None
) -> Chroma:

    if not transcript or not transcript.strip():
        raise ValueError("Transcript cannot be empty.")

    print("\n========== VECTOR STORE ==========")
    print("Building improved vector store...")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=[
            "\n\n",
            "\n",
            ". ",
            "? ",
            "! ",
            " ",
            ""
        ]
    )

    chunks = splitter.split_text(transcript)

    if not chunks:
        raise ValueError(
            "No transcript chunks were generated."
        )

    collection_name = get_collection_name(meeting_id)

    docs = [
        Document(
            page_content=chunk,
            metadata={
                "chunk_index": i,
                "meeting_id": str(meeting_id or "default")
            }
        )
        for i, chunk in enumerate(chunks)
    ]

    embeddings = get_embeddings()

    # Clear previous collection for this recording.
    try:
        existing_store = Chroma(
            collection_name=collection_name,
            embedding_function=embeddings,
            persist_directory=CHROMA_DIR
        )

        existing_store.delete_collection()

        print("Previous collection cleared.")

    except Exception as exc:
        print(f"No previous collection to clear: {exc}")

    # Create a fresh collection.
    vector_store = Chroma.from_documents(
        documents=docs,
        embedding=embeddings,
        collection_name=collection_name,
        persist_directory=CHROMA_DIR
    )

    print(f"Collection: {collection_name}")
    print(f"Chunks stored: {len(chunks)}")
    print(f"Chunk size: {CHUNK_SIZE}")
    print(f"Chunk overlap: {CHUNK_OVERLAP}")
    print("Vector store created successfully.")
    print("==================================\n")

    return vector_store


# ==================================================
# LOAD VECTOR STORE
# ==================================================

def load_vector_store(
    meeting_id: str = None
) -> Chroma:

    collection_name = get_collection_name(meeting_id)

    embeddings = get_embeddings()

    vector_store = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=CHROMA_DIR
    )

    return vector_store


# ==================================================
# GET RETRIEVER
# ==================================================

def get_retriever(
    vector_store: Chroma,
    k: int = RETRIEVAL_K
):

    return vector_store.as_retriever(
        search_type="mmr",
        search_kwargs={
            "k": k,
            "fetch_k": max(FETCH_K, k),
            "lambda_mult": 0.7
        }
    )
