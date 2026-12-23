
import os
import shutil
import uuid
import logging
import subprocess
from pathlib import Path

import yt_dlp
from yt_dlp.utils import DownloadError
from pydub import AudioSegment


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = BASE_DIR / "downloads"

DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_MINUTES = 10
SAMPLE_RATE = 16000
CHANNELS = 1

logger = logging.getLogger(__name__)


# ==================================================
# DENO SETUP
# ==================================================

def ensure_deno() -> str:
    """Find Deno or install it on Linux cloud servers."""

    deno_path = shutil.which("deno")

    if deno_path:
        logger.info("Deno found: %s", deno_path)
        return deno_path

    if os.name == "nt":
        raise RuntimeError(
            "Deno is missing on Windows. Install Deno "
            "and add it to your system PATH."
        )

    deno_dir = Path.home() / ".deno"
    deno_bin = deno_dir / "bin" / "deno"

    if not deno_bin.exists():
        logger.info("Installing Deno...")

        installer = Path("/tmp/deno_install.sh")

        try:
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "https://deno.land/install.sh",
                    "-o",
                    str(installer),
                ],
                check=True,
                timeout=60,
            )

            env = os.environ.copy()
            env["DENO_INSTALL"] = str(deno_dir)

            subprocess.run(
                ["sh", str(installer)],
                check=True,
                env=env,
                timeout=180,
            )

        except Exception as exc:
            raise RuntimeError(
                f"Deno installation failed: {exc}"
            ) from exc

    os.environ["PATH"] = (
        str(deno_bin.parent)
        + os.pathsep
        + os.environ.get("PATH", "")
    )

    if not deno_bin.exists():
        raise RuntimeError(
            "Deno installation failed: executable not found."
        )

    logger.info("Deno ready: %s", deno_bin)

    return str(deno_bin)


# ==================================================
# DEPENDENCY CHECK
# ==================================================

def check_dependencies() -> str:

    if shutil.which("ffmpeg") is None:
        raise RuntimeError(
            "FFmpeg is not installed or is missing from PATH."
        )

    return ensure_deno()


# ==================================================
# YOUTUBE AUDIO DOWNLOAD
# ==================================================

def download_youtube_audio(url: str) -> str:

    if not url or not url.startswith(
        ("http://", "https://")
    ):
        raise ValueError("Please provide a valid URL.")

    deno_path = check_dependencies()

    unique_id = uuid.uuid4().hex

    output_template = str(
        DOWNLOAD_DIR / f"{unique_id}.%(ext)s"
    )

    ydl_opts = {

        # Audio format
        "format": "bestaudio/best",

        # Output
        "outtmpl": output_template,
        "noplaylist": True,
        "overwrites": True,
        "cachedir": False,

        # Logging
        "quiet": False,
        "no_warnings": False,
        "verbose": True,

        # Retry configuration
        "retries": 5,
        "fragment_retries": 5,
        "extractor_retries": 3,
        "socket_timeout": 30,

        # Prefer IPv4 for network connections
        "source_address": "0.0.0.0",

        # YouTube player configuration
        "extractor_args": {
            "youtube": {
                "player_client": ["web_safari"]
            }
        },

        # JavaScript challenge support
        "js_runtimes": {
            "deno": {
                "path": deno_path
            }
        },

        # EJS challenge components
        "remote_components": ["ejs:github"],

        # Convert downloaded audio to WAV
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],

        # Standardize WAV audio
        "postprocessor_args": {
            "ffmpeg": [
                "-ac", str(CHANNELS),
                "-ar", str(SAMPLE_RATE),
            ]
        },
    }

    try:
        logger.info("Starting YouTube extraction.")

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:

            info = ydl.extract_info(
                url,
                download=True
            )

            if not info:
                raise RuntimeError(
                    "Could not retrieve YouTube video information."
                )

        wav_path = DOWNLOAD_DIR / f"{unique_id}.wav"

        if not wav_path.exists():
            raise FileNotFoundError(
                "The download finished, but the WAV file "
                "was not generated."
            )

        logger.info(
            "YouTube audio downloaded successfully: %s",
            wav_path
        )

        return str(wav_path)

    except DownloadError as exc:

        logger.exception("YouTube download failed.")

        error = str(exc)

        if "403" in error:
            raise RuntimeError(
                "YouTube returned HTTP 403 Forbidden. "
                "The selected audio stream was refused. "
                "This may be caused by YouTube restrictions "
                "on the cloud server or missing PO-token support. "
                "Please try uploading the audio file."
            ) from exc

        raise RuntimeError(
            f"YouTube extraction failed: {error}"
        ) from exc

    except Exception:
        logger.exception(
            "Unexpected error during YouTube download."
        )
        raise


# ==================================================
# AUDIO CONVERSION
# ==================================================

def convert_to_wav(input_path: str) -> str:

    input_file = Path(input_path)

    if not input_file.exists():
        raise FileNotFoundError(
            f"Audio file not found: {input_path}"
        )

    output_path = input_file.parent / (
        input_file.stem + "_converted.wav"
    )

    try:

        audio = AudioSegment.from_file(
            str(input_file)
        )

        audio = (
            audio
            .set_channels(CHANNELS)
            .set_frame_rate(SAMPLE_RATE)
            .set_sample_width(2)
        )

        audio.export(
            str(output_path),
            format="wav"
        )

        logger.info(
            "Audio converted successfully: %s",
            output_path
        )

        return str(output_path)

    except Exception as exc:
        raise RuntimeError(
            f"Audio conversion failed: {exc}"
        ) from exc


# ==================================================
# AUDIO CHUNKING
# ==================================================

def chunk_audio(
    wav_path: str,
    chunk_minutes: int = CHUNK_MINUTES
) -> list:

    if chunk_minutes <= 0:
        raise ValueError(
            "Chunk duration must be greater than zero."
        )

    audio_file = Path(wav_path)

    if not audio_file.exists():
        raise FileNotFoundError(
            f"WAV file not found: {wav_path}"
        )

    try:

        audio = AudioSegment.from_wav(
            str(audio_file)
        )

        if len(audio) == 0:
            raise ValueError("The audio file is empty.")

        chunk_ms = chunk_minutes * 60 * 1000

        chunks = []

        for index, start in enumerate(
            range(0, len(audio), chunk_ms)
        ):

            chunk = audio[start:start + chunk_ms]

            chunk_path = (
                f"{audio_file}_chunk_{index}.wav"
            )

            chunk.export(
                chunk_path,
                format="wav"
            )

            chunks.append(chunk_path)

        logger.info(
            "Created %d audio chunks.",
            len(chunks)
        )

        return chunks

    except Exception as exc:
        raise RuntimeError(
            f"Audio chunking failed: {exc}"
        ) from exc


# ==================================================
# MAIN INPUT PROCESSOR
# ==================================================

def process_input(source: str) -> list:

    if not source:
        raise ValueError(
            "No audio source was provided."
        )

    print("\n========== WAVY AUDIO PROCESSOR ==========")

    if source.startswith(
        ("http://", "https://")
    ):

        print("Source detected: URL")

        downloaded_path = download_youtube_audio(
            source
        )

        # YouTube download is already WAV at 16 kHz mono.
        wav_path = downloaded_path

    else:

        print("Source detected: Uploaded audio/video")

        wav_path = convert_to_wav(source)

    print("Creating audio chunks...")

    chunks = chunk_audio(wav_path)

    print(
        f"Audio processing completed: {len(chunks)} chunks"
    )

    print("==========================================\n")

    return chunks
