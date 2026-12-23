
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda

from core.vector_store import (
    build_vector_store,
    load_vector_store,
    get_retriever
)


# ==================================================
# LLM CONFIGURATION
# ==================================================

def get_llm():

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY not found. Check your .env file."
        )

    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=api_key,
    )


# ==================================================
# DOCUMENT FORMATTING
# ==================================================

def format_docs(docs):

    return "\n\n".join(
        [doc.page_content for doc in docs]
    )


# ==================================================
# QUESTION CLASSIFICATION
# ==================================================

def is_general_question(question: str) -> bool:

    question = question.lower().strip()

    general_keywords = [
        "mainly about",
        "main topic",
        "overall topic",
        "overall summary",
        "general overview",
        "give me an overview",
        "what is this recording",
        "what is this video",
        "what is this audio",
        "what is this meeting",
        "summarize this recording",
        "summarize the recording",
        "summarize this video",
        "summarize the video",
        "what are the main topics",
        "what is being discussed",
        "what is discussed",
        "explain the recording",
        "describe this recording",
        "tell me about this recording",
    ]

    return any(
        keyword in question
        for keyword in general_keywords
    )


# ==================================================
# CONTEXT RETRIEVAL
# ==================================================

def get_context(question, retriever, transcript=None):

    if isinstance(question, dict):
        question = question.get("question", "")

    print("\n========== RAG RETRIEVAL ==========")
    print(f"Question: {question}")

    # General questions use the complete transcript.
    if transcript and is_general_question(question):

        print("Context mode: FULL TRANSCRIPT")

        return (
            "FULL MEETING TRANSCRIPT:\n\n"
            + transcript
        )

    # Specific questions use relevant retrieved chunks.
    print("Context mode: RELEVANT CHUNKS")

    docs = retriever.invoke(question)

    if not docs:
        return ""

    print(f"Retrieved chunks: {len(docs)}")
    print("===================================\n")

    return format_docs(docs)


# ==================================================
# CREATE RAG CHAIN
# ==================================================

def create_rag_chain(retriever, transcript=None):

    llm = get_llm()

    prompt = ChatPromptTemplate.from_messages([
        (
            "system",
            """You are WAVY, an intelligent audio and video
recording assistant.

Your job is to understand recordings and answer questions
accurately using the provided transcript context.

IMPORTANT RULES:

1. Use ONLY information supported by the transcript.
2. Never invent events, facts, names, speakers, or statements.
3. For general questions, identify the central subject and
   explain the main topics discussed.
4. Combine information from different parts of the transcript
   when necessary.
5. Distinguish the main subject from secondary topics.
6. If the recording contains multiple unrelated topics,
   mention that clearly.
7. If the transcript is unclear or incomplete, acknowledge it.
8. If the requested information is genuinely absent, say:
   "I could not find this information in the meeting transcript."
9. Do not automatically use that response for broad questions
   if the transcript contains enough information to form
   a reasonable overview.
10. Keep answers clear, natural, and useful.

Previous conversation can help understand follow-up questions,
but it must NEVER be treated as factual evidence.

TRANSCRIPT CONTEXT:
{context}"""
        ),
        (
            "human",
            "{question}"
        )
    ])

    rag_chain = (
        {
            "context": RunnableLambda(
                lambda question: get_context(
                    question,
                    retriever,
                    transcript
                )
            ),
            "question": RunnablePassthrough(),
        }
        | prompt
        | llm
        | StrOutputParser()
    )

    return rag_chain


# ==================================================
# BUILD RAG CHAIN
# ==================================================

def build_rag_chain(transcript: str, meeting_id=None):

    vector_store = build_vector_store(
        transcript,
        meeting_id=meeting_id
    )

    retriever = get_retriever(
        vector_store,
        k=8
    )

    return create_rag_chain(
        retriever,
        transcript=transcript
    )


# ==================================================
# LOAD RAG CHAIN
# ==================================================

def load_rag_chain(meeting_id=None):

    vector_store = load_vector_store(
        meeting_id=meeting_id
    )

    retriever = get_retriever(
        vector_store,
        k=8
    )

    return create_rag_chain(retriever)


# ==================================================
# ASK QUESTION
# ==================================================

def ask_question(rag_chain, question: str) -> str:

    print(f"\nQuestion: {question}")

    answer = rag_chain.invoke(question)

    print(f"\nWAVY Assistant: {answer}\n")

    return answer
