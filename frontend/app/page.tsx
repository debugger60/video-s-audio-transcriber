
"use client";

import { useState } from "react";

const API_URL = "http://127.0.0.1:8000";

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

type MeetingResult = {
  meeting_id: string;
  title: string;
  transcript: string;
  summary: string;
  action_items: string;
  key_decisions: string;
  open_questions: string;
};

export default function Home() {
  const [mode, setMode] = useState<"upload" | "youtube">("upload");
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [language, setLanguage] = useState("english");

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  const [meeting, setMeeting] = useState<MeetingResult | null>(null);

  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [chatError, setChatError] = useState("");

  function resetSession() {
    setMeeting(null);
    setChatMessages([]);
    setChatInput("");
    setChatError("");
    setMessage("");
  }

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    setMessage("");
    setChatError("");

    if (mode === "upload" && !file) {
      setMessage("Please select an audio file first.");
      return;
    }

    if (mode === "youtube" && !url.trim()) {
      setMessage("Please enter a YouTube URL.");
      return;
    }

    if (
      mode === "youtube" &&
      !/^https?:\/\/(www\.)?(youtube\.com|youtu\.be)\//i.test(url)
    ) {
      setMessage("Please enter a valid YouTube link.");
      return;
    }

    const formData = new FormData();
    formData.append("language", language);

    if (mode === "upload" && file) {
      formData.append("file", file);
    } else {
      formData.append("url", url.trim());
    }

    try {
      setLoading(true);
      resetSession();
      setMessage("WAVY is processing your audio. Please wait...");

      const response = await fetch(`${API_URL}/transcribe`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Transcription failed.");
      }

      setMeeting({
        meeting_id: data.meeting_id,
        title: data.title || "Untitled session",
        transcript: data.transcript || "",
        summary: data.summary || "No summary available.",
        action_items: data.action_items || "No action items found.",
        key_decisions: data.key_decisions || "No key decisions found.",
        open_questions: data.open_questions || "No open questions found.",
      });

      setMessage("Transcription completed successfully!");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Something went wrong. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleChat(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();

    if (!meeting?.meeting_id) {
      setChatError("Please prepare a transcription first.");
      return;
    }

    const question = chatInput.trim();

    if (!question || chatLoading) return;

    const updatedMessages: ChatMessage[] = [
      ...chatMessages,
      { role: "user", content: question },
    ];

    setChatMessages(updatedMessages);
    setChatInput("");
    setChatError("");
    setChatLoading(true);

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          meeting_id: meeting.meeting_id,
          question: question,
          history: chatMessages.map((item) => ({
            role: item.role,
            content: item.content,
          })),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "The AI assistant could not answer."
        );
      }

      setChatMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.answer || "I couldn't generate an answer.",
        },
      ]);
    } catch (error) {
      setChatError(
        error instanceof Error
          ? error.message
          : "Unable to connect to WAVY AI."
      );

      // Keep the question visible so the user can retry.
      setChatMessages((previous) => previous.slice(0, -1));
      setChatInput(question);
    } finally {
      setChatLoading(false);
    }
  }

  function copyText(text: string) {
    navigator.clipboard.writeText(text);
    setMessage("Copied to clipboard!");
  }

  return (
    <main className="min-h-screen overflow-hidden bg-[#F7F9F4] text-[#14292D]">
      <style jsx global>{`
        @import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Bricolage+Grotesque:wght@400;500;600;700;800&display=swap');

        * {
          box-sizing: border-box;
        }

        body {
          margin: 0;
          font-family: 'Atkinson Hyperlegible', sans-serif;
        }

        .heading-font {
          font-family: 'Bricolage Grotesque', sans-serif;
        }

        .wave {
          position: absolute;
          width: 500px;
          height: 500px;
          border: 1px solid rgba(143, 208, 184, .18);
          border-radius: 50%;
          animation: wave 12s linear infinite;
        }

        .wave:nth-child(2) {
          animation-delay: -4s;
        }

        .wave:nth-child(3) {
          animation-delay: -8s;
        }

        @keyframes wave {
          0% {
            transform: scale(.65);
            opacity: .8;
          }
          100% {
            transform: scale(1.5);
            opacity: 0;
          }
        }

        @keyframes float {
          0%, 100% { transform: translateY(0); }
          50% { transform: translateY(-10px); }
        }

        @keyframes equalize {
          0%, 100% { height: 12px; }
          50% { height: 35px; }
        }

        .equalizer span {
          display: block;
          width: 5px;
          border-radius: 10px;
          background: #F2B134;
          animation: equalize 1s ease-in-out infinite;
        }

        .equalizer span:nth-child(2) { animation-delay: .2s; }
        .equalizer span:nth-child(3) { animation-delay: .4s; }
        .equalizer span:nth-child(4) { animation-delay: .1s; }
        .equalizer span:nth-child(5) { animation-delay: .3s; }

        .float-animation {
          animation: float 4s ease-in-out infinite;
        }

        .main-card {
          box-shadow: 12px 12px 0px #DCE7DD;
        }

        .mode-button,
        .action-button {
          transition: all .25s ease;
        }

        .mode-button:hover,
        .action-button:hover {
          transform: translateY(-3px);
        }

        .action-button:disabled {
          opacity: .6;
          cursor: not-allowed;
          transform: none;
        }

        .result-card {
          box-shadow: 0 8px 30px rgba(18,69,75,.05);
        }
      `}</style>

      {/* Background */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -right-32 -top-32 h-96 w-96 rounded-full bg-[#8FD0B8]/20 blur-3xl" />
        <div className="absolute -bottom-32 -left-32 h-96 w-96 rounded-full bg-[#F2B134]/10 blur-3xl" />

        <div className="absolute right-[-100px] top-32">
          <div className="wave" />
          <div className="wave" />
          <div className="wave" />
        </div>
      </div>

      {/* Navbar */}
      <header className="relative z-10 mx-auto flex max-w-7xl items-center justify-between px-6 py-7">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#12454B] text-2xl text-[#F2B134] shadow-lg">
            ≋
          </div>

          <div>
            <h1 className="heading-font text-2xl font-extrabold tracking-tight">
              WAVY<span className="text-[#D94F4A]">.</span>
            </h1>
            <p className="text-[10px] font-bold uppercase tracking-[3px] text-[#648080]">
              Audio intelligence
            </p>
          </div>
        </div>

        <div className="hidden items-center gap-8 text-sm font-bold text-[#587174] md:flex">
          <a href="#home" className="hover:text-[#D94F4A]">Home</a>
          <a href="#transcribe" className="hover:text-[#D94F4A]">Transcribe</a>
          <a href="#results" className="hover:text-[#D94F4A]">Workspace</a>
          <span className="rounded-full border border-[#D7E2D9] px-4 py-2">
            Your workspace
          </span>
        </div>
      </header>

      {/* Hero */}
      <section
        id="home"
        className="relative z-10 mx-auto grid max-w-7xl items-center gap-12 px-6 pb-16 pt-10 md:grid-cols-2 md:pt-20"
      >
        <div>
          <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-[#BBD9CB] bg-white/70 px-4 py-2 text-xs font-bold uppercase tracking-widest text-[#12454B]">
            <span className="h-2 w-2 animate-pulse rounded-full bg-[#55A985]" />
            Your audio. Made useful.
          </div>

          <h2 className="heading-font max-w-xl text-5xl font-extrabold leading-[1.08] tracking-tight md:text-7xl">
            Listen less.
            <br />
            <span className="text-[#D94F4A]">Understand</span>
            <br />
            more.
          </h2>

          <p className="mt-7 max-w-md text-lg leading-8 text-[#607577]">
            Turn your recordings into searchable transcripts, meaningful
            summaries and clear action points. Your conversations deserve
            more than just a replay.
          </p>

          <div className="mt-9 flex items-center gap-4">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#12454B] shadow-xl">
              <div className="equalizer flex items-center gap-1">
                <span />
                <span />
                <span />
                <span />
                <span />
              </div>
            </div>

            <div>
              <p className="heading-font font-bold">Your conversations, organized.</p>
              <p className="text-sm text-[#81918D]">One recording at a time.</p>
            </div>
          </div>

          <div className="mt-12 flex flex-wrap gap-3">
            {["Transcription", "Smart summaries", "AI chat"].map((item) => (
              <span
                key={item}
                className="rounded-lg border border-[#D8E2D9] bg-white/70 px-4 py-2 text-xs font-bold text-[#587174]"
              >
                ✓ {item}
              </span>
            ))}
          </div>
        </div>

        {/* Main form */}
        <div
          id="transcribe"
          className="main-card relative rounded-[28px] border border-[#D9E4DB] bg-white p-6 md:p-9"
        >
          <div className="mb-8 flex items-center justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-[3px] text-[#D94F4A]">
                Workspace / 01
              </p>
              <h3 className="heading-font mt-2 text-3xl font-extrabold">
                Start a session
              </h3>
              <p className="mt-2 text-sm text-[#81918D]">
                Choose your audio source.
              </p>
            </div>

            <div className="float-animation flex h-14 w-14 items-center justify-center rounded-2xl bg-[#F8EFCF] text-3xl">
              ♬
            </div>
          </div>

          {/* Source selector */}
          <div className="mb-6 grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => {
                setMode("upload");
                setMessage("");
              }}
              className={`mode-button rounded-xl border p-4 text-left ${
                mode === "upload"
                  ? "border-[#12454B] bg-[#12454B] text-white"
                  : "border-[#DFE7DF] bg-[#F8FAF6] text-[#587174]"
              }`}
            >
              <span className="block text-xl">↑</span>
              <span className="mt-2 block font-bold">Upload audio</span>
              <span className="mt-1 block text-xs opacity-70">Choose a file</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setMode("youtube");
                setMessage("");
              }}
              className={`mode-button rounded-xl border p-4 text-left ${
                mode === "youtube"
                  ? "border-[#12454B] bg-[#12454B] text-white"
                  : "border-[#DFE7DF] bg-[#F8FAF6] text-[#587174]"
              }`}
            >
              <span className="block text-xl">▶</span>
              <span className="mt-2 block font-bold">YouTube link</span>
              <span className="mt-1 block text-xs opacity-70">Paste a URL</span>
            </button>
          </div>

          <form onSubmit={handleSubmit}>
            {mode === "upload" ? (
              <label className="flex min-h-48 cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-[#BBD2C4] bg-[#F7FAF5] p-6 text-center transition hover:border-[#12454B] hover:bg-[#EFF6F0]">
                <span className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#E2EFE5] text-3xl">
                  ♫
                </span>

                <span className="font-bold">
                  {file ? file.name : "Drop your audio here"}
                </span>

                <span className="mt-2 text-xs text-[#81918D]">
                  {file
                    ? `${(file.size / (1024 * 1024)).toFixed(2)} MB`
                    : "Or click to browse your files"}
                </span>

                <input
                  type="file"
                  accept="audio/*,video/*,.mp3,.wav,.m4a,.mp4,.mpeg,.mpga,.webm"
                  className="hidden"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] || null);
                    setMessage("");
                  }}
                />
              </label>
            ) : (
              <div className="min-h-48 rounded-2xl border border-[#DFE7DF] bg-[#F7FAF5] p-5">
                <label className="mb-3 block text-sm font-bold">
                  YouTube URL
                </label>

                <input
                  type="url"
                  value={url}
                  onChange={(e) => {
                    setUrl(e.target.value);
                    setMessage("");
                  }}
                  placeholder="https://www.youtube.com/watch?v=..."
                  className="w-full rounded-xl border border-[#D8E2D9] bg-white px-4 py-4 text-sm outline-none transition focus:border-[#12454B]"
                />

                <p className="mt-4 text-xs text-[#81918D]">
                  Paste the link to the video you want to transcribe.
                </p>
              </div>
            )}

            <div className="mt-6">
              <label className="mb-3 block text-sm font-bold">
                Transcription language
              </label>

              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full rounded-xl border border-[#D8E2D9] bg-[#F7FAF5] px-4 py-4 text-sm font-bold outline-none focus:border-[#12454B]"
              >
                <option value="english">English</option>
                <option value="hinglish">Hinglish</option>
              </select>
            </div>

            {message && (
              <div className="mt-5 rounded-xl bg-[#F8EFCF] p-4 text-sm font-bold text-[#745A20]">
                {message}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="action-button mt-7 flex w-full items-center justify-center gap-3 rounded-xl bg-[#12454B] px-6 py-5 font-bold text-white shadow-lg"
            >
              {loading ? "Processing..." : "Prepare transcription"}
              <span className="text-xl text-[#F2B134]">
                {loading ? "⏳" : "→"}
              </span>
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-[#9AA9A0]">
            WAVY · Your personal audio workspace
          </p>
        </div>
      </section>

      {/* Results */}
      {meeting && (
        <section
          id="results"
          className="relative z-10 mx-auto max-w-7xl space-y-8 px-6 pb-20"
        >
          {/* Session heading */}
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-[3px] text-[#D94F4A]">
                Workspace / 02
              </p>
              <h2 className="heading-font mt-2 text-3xl font-extrabold md:text-4xl">
                {meeting.title}
              </h2>
              <p className="mt-2 text-sm text-[#81918D]">
                Your recording has been processed successfully.
              </p>
            </div>

            <span className="rounded-full border border-[#BBD9CB] bg-white px-4 py-2 text-xs font-bold text-[#32815D]">
              ● Session ready
            </span>
          </div>

          {/* Summary */}
          <div className="result-card rounded-[24px] border border-[#D9E4DB] bg-white p-6 md:p-9">
            <div className="mb-5 flex items-center justify-between">
              <h3 className="heading-font text-2xl font-extrabold">
                AI Summary
              </h3>
              <span className="rounded-lg bg-[#F8EFCF] px-3 py-2 text-xs font-bold text-[#745A20]">
                ✦ Gemini
              </span>
            </div>

            <p className="whitespace-pre-wrap text-sm leading-8 text-[#52696A]">
              {meeting.summary}
            </p>
          </div>

          {/* Extracted insights */}
          <div className="grid gap-5 md:grid-cols-3">
            <div className="result-card rounded-[22px] border border-[#D9E4DB] bg-white p-6">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#E4F2E9] text-xl">
                ✓
              </div>
              <h3 className="heading-font mb-4 text-xl font-extrabold">
                Action items
              </h3>
              <p className="whitespace-pre-wrap text-sm leading-7 text-[#607577]">
                {meeting.action_items}
              </p>
            </div>

            <div className="result-card rounded-[22px] border border-[#D9E4DB] bg-white p-6">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#F8EFCF] text-xl">
                ◈
              </div>
              <h3 className="heading-font mb-4 text-xl font-extrabold">
                Key decisions
              </h3>
              <p className="whitespace-pre-wrap text-sm leading-7 text-[#607577]">
                {meeting.key_decisions}
              </p>
            </div>

            <div className="result-card rounded-[22px] border border-[#D9E4DB] bg-white p-6">
              <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-[#FBE8E5] text-xl">
                ?
              </div>
              <h3 className="heading-font mb-4 text-xl font-extrabold">
                Open questions
              </h3>
              <p className="whitespace-pre-wrap text-sm leading-7 text-[#607577]">
                {meeting.open_questions}
              </p>
            </div>
          </div>

          {/* Transcript */}
          <div className="result-card rounded-[24px] border border-[#D9E4DB] bg-white p-6 md:p-9">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <h3 className="heading-font text-2xl font-extrabold">
                Your transcript
              </h3>

              <button
                type="button"
                onClick={() => copyText(meeting.transcript)}
                className="rounded-xl bg-[#12454B] px-5 py-3 text-sm font-bold text-white hover:bg-[#1B5960]"
              >
                Copy transcript
              </button>
            </div>

            <pre className="max-h-[600px] overflow-auto whitespace-pre-wrap break-words rounded-xl bg-[#F7FAF5] p-5 text-sm leading-7 text-[#40575A]">
              {meeting.transcript}
            </pre>
          </div>

          {/* AI CHAT AGENT */}
          <div
            id="chat"
            className="overflow-hidden rounded-[28px] border border-[#D9E4DB] bg-white shadow-xl"
          >
            <div className="bg-[#12454B] p-6 text-white md:p-8">
              <div className="flex items-center gap-4">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#F2B134] text-3xl text-[#12454B]">
                  ✦
                </div>

                <div>
                  <p className="text-xs font-bold uppercase tracking-[3px] text-[#A9D5C5]">
                    WAVY intelligence
                  </p>
                  <h3 className="heading-font mt-1 text-2xl font-extrabold md:text-3xl">
                    Chat with your AI agent
                  </h3>
                  <p className="mt-1 text-sm text-[#D0E3DC]">
                    Ask anything about this recording.
                  </p>
                </div>
              </div>

              <div className="mt-5 flex flex-wrap gap-2 text-xs font-bold text-[#E5F1EB]">
                <span className="rounded-full border border-white/20 px-3 py-2">
                  Gemini AI
                </span>
                <span className="rounded-full border border-white/20 px-3 py-2">
                  RAG powered
                </span>
                <span className="rounded-full border border-white/20 px-3 py-2">
                  Transcript aware
                </span>
              </div>
            </div>

            {/* Chat messages */}
            <div className="min-h-[260px] max-h-[520px] space-y-5 overflow-y-auto bg-[#F7FAF5] p-5 md:p-8">
              {chatMessages.length === 0 && (
                <div className="mx-auto max-w-lg py-8 text-center">
                  <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-[#E4F2E9] text-3xl">
                    ✦
                  </div>

                  <h4 className="heading-font text-xl font-extrabold">
                    Your AI assistant is ready.
                  </h4>

                  <p className="mt-2 text-sm leading-6 text-[#81918D]">
                    Ask questions about the transcript. WAVY will search your
                    recording and generate answers using its AI agent.
                  </p>

                  <div className="mt-6 flex flex-wrap justify-center gap-2">
                    {[
                      "Summarize this recording",
                      "What are the key points?",
                      "What is discussed in this recording?",
                    ].map((suggestion) => (
                      <button
                        key={suggestion}
                        type="button"
                        onClick={() => setChatInput(suggestion)}
                        className="rounded-full border border-[#C9DCD0] bg-white px-4 py-2 text-xs font-bold text-[#426264] transition hover:border-[#12454B] hover:text-[#12454B]"
                      >
                        {suggestion}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {chatMessages.map((item, index) => (
                <div
                  key={index}
                  className={`flex ${
                    item.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl p-4 md:max-w-[75%] ${
                      item.role === "user"
                        ? "rounded-br-sm bg-[#12454B] text-white"
                        : "rounded-bl-sm border border-[#D9E4DB] bg-white text-[#40575A]"
                    }`}
                  >
                    <p className="mb-2 text-[10px] font-bold uppercase tracking-widest opacity-60">
                      {item.role === "user" ? "You" : "WAVY AI"}
                    </p>

                    <p className="whitespace-pre-wrap text-sm leading-7">
                      {item.content}
                    </p>
                  </div>
                </div>
              ))}

              {chatLoading && (
                <div className="flex justify-start">
                  <div className="rounded-2xl rounded-bl-sm border border-[#D9E4DB] bg-white p-4">
                    <p className="text-xs font-bold text-[#81918D]">
                      WAVY is thinking...
                    </p>
                    <div className="mt-3 flex gap-1">
                      <span className="h-2 w-2 animate-bounce rounded-full bg-[#55A985]" />
                      <span className="h-2 w-2 animate-bounce rounded-full bg-[#55A985] [animation-delay:150ms]" />
                      <span className="h-2 w-2 animate-bounce rounded-full bg-[#55A985] [animation-delay:300ms]" />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Chat error */}
            {chatError && (
              <div className="mx-5 mt-4 rounded-xl bg-[#FBE8E5] p-4 text-sm font-bold text-[#A63F38] md:mx-8">
                {chatError}
              </div>
            )}

            {/* Chat input */}
            <form
              onSubmit={handleChat}
              className="border-t border-[#E1E9E1] bg-white p-4 md:p-6"
            >
              <div className="flex items-center gap-3 rounded-2xl border border-[#D8E2D9] bg-[#F7FAF5] p-2 focus-within:border-[#12454B]">
                <input
                  type="text"
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  placeholder="Ask WAVY anything about your recording..."
                  disabled={chatLoading}
                  className="min-w-0 flex-1 bg-transparent px-3 py-3 text-sm outline-none placeholder:text-[#9AA9A0] disabled:opacity-50"
                />

                <button
                  type="submit"
                  disabled={chatLoading || !chatInput.trim()}
                  className="action-button flex shrink-0 items-center gap-2 rounded-xl bg-[#12454B] px-5 py-3 font-bold text-white disabled:opacity-50"
                >
                  <span>{chatLoading ? "..." : "Send"}</span>
                  <span className="text-[#F2B134]">➜</span>
                </button>
              </div>

              <p className="mt-3 text-center text-[11px] text-[#9AA9A0]">
                WAVY answers using the current recording's transcript.
              </p>
            </form>
          </div>
        </section>
      )}

      {/* Footer */}
      <footer className="relative z-10 border-t border-[#DFE7DF] px-6 py-7">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-3 text-xs text-[#81918D] md:flex-row">
          <p>© 2026 WAVY. Built for better conversations.</p>
          <p className="font-bold tracking-widest">
            LISTEN · UNDERSTAND · ORGANIZE
          </p>
        </div>
      </footer>
    </main>
  );
}
