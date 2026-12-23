
import os
import shutil
import uuid
import logging
import subprocess
from pathlib import Path

import yt_dlp
from yt_dlp.utils import DownloadError
from pydub import AudioSegment


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_MINUTES = 10
SAMPLE_RATE = 16000
CHANNELS = 1

logger = logging.getLogger(__name__)


# --------------------------------------------------
# INSTALL AND CONFIGURE DENO
# --------------------------------------------------

def ensure_deno():

    deno_path = shutil.which("deno")

    # Deno is already installed.
    if deno_path:
        logger.info("Deno found: %s", deno_path)
        return deno_path

    # Install Deno automatically on Linux cloud servers.
    if os.name != "nt":

        deno_dir = Path.home() / ".deno"
        deno_bin = deno_dir / "bin" / "deno"

        if not deno_bin.exists():

            logger.info("Deno not found. Installing Deno...")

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

            except Exception as e:
                raise RuntimeError(
                    f"Could not install Deno automatically: {e}"
                ) from e

        # Make Deno available to yt-dlp.
        os.environ["PATH"] = (
            str(deno_bin.parent)
            + os.pathsep
            + os.environ.get("PATH", "")
        )

        if deno_bin.exists():
            logger.info("Deno installed successfully.")
            return str(deno_bin)

    raise RuntimeError(
        "Deno is not installed. Please install Deno and restart WAVY."
    )


# --------------------------------------------------
# CHECK SYSTEM DEPENDENCIES
# --------------------------------------------------

def check_dependencies():

    if shutil.which("ffmpeg") is None:
        raise RuntimeError(
            "FFmpeg is not installed or is not available in PATH."
        )

    return ensure_deno()


# --------------------------------------------------
# YOUTUBE AUDIO DOWNLOAD
# --------------------------------------------------

def download_youtube_audio(url: str) -> str:

    if not url or not url.startswith(("http://", "https://")):
        raise ValueError("Please provide a valid YouTube URL.")

    deno_path = check_dependencies()

    unique_id = uuid.uuid4().hex

    output_template = str(
        DOWNLOAD_DIR / f"{unique_id}.%(ext)s"
    )

    ydl_opts = {
        "format": "bestaudio/best",

        "outtmpl": output_template,

        "noplaylist": True,

        "quiet": False,
        "no_warnings": False,
        "verbose": True,

        "retries": 5,
        "fragment_retries": 5,
        "extractor_retries": 3,

        "socket_timeout": 30,

        "cachedir": False,

        "overwrites": True,

        # JavaScript runtime for YouTube challenges.
        "js_runtimes": {
            "deno": {
                "path": deno_path
            }
        },

        # Retrieve yt-dlp EJS challenge components.
        "remote_components": ["ejs:github"],

        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],

        "postprocessor_args": {
            "ffmpeg": [
                "-ac", "1",
                "-ar", str(SAMPLE_RATE),
            ]
        },
    }

    try:
        logger.info("Starting YouTube extraction.")

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:

            info = ydl.extract_info(url, download=True)

            if not info:
                raise RuntimeError(
                    "yt-dlp did not return video information."
                )

            wav_path = DOWNLOAD_DIR / f"{unique_id}.wav"

            if not wav_path.exists():
                raise FileNotFoundError(
                    "Audio download completed, but the WAV file "
                    "could not be found after FFmpeg conversion."
                )

            logger.info("YouTube audio downloaded successfully.")

            return str(wav_path)

    except DownloadError as e:

        error = str(e)

        logger.exception("YouTube download failed.")

        if "403" in error:
            raise RuntimeError(
                "YouTube returned HTTP 403 Forbidden. "
                "The cloud server may be blocked by YouTube. "
                "Try uploading the recording instead."
            ) from e

        raise RuntimeError(
            f"YouTube extraction failed: {error}"
        ) from e

    except Exception:
        logger.exception("Unexpected YouTube download error.")
        raise


# --------------------------------------------------
# AUDIO CONVERSION
# --------------------------------------------------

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

        audio = AudioSegment.from_file(str(input_file))

        audio = (
            audio
            .set_channels(CHANNELS)
            .set_frame_rate(SAMPLE_RATE)
            .set_sample_width(2)
        )

        audio.export(str(output_path), format="wav")

        return str(output_path)

    except Exception as e:
        raise RuntimeError(
            f"Audio conversion failed: {e}"
        ) from e


# --------------------------------------------------
# AUDIO CHUNKING
# --------------------------------------------------

def chunk_audio(
    wav_path: str,
    chunk_minutes: int = CHUNK_MINUTES
) -> list:

    if chunk_minutes <= 0:
        raise ValueError("Chunk duration must be positive.")

    if not Path(wav_path).exists():
        raise FileNotFoundError(
            f"WAV file not found: {wav_path}"
        )

    try:

        audio = AudioSegment.from_wav(wav_path)

        if len(audio) == 0:
            raise ValueError("The audio file is empty.")

        chunk_ms = chunk_minutes * 60 * 1000

        chunks = []

        for index, start in enumerate(
            range(0, len(audio), chunk_ms)
        ):

            chunk = audio[start:start + chunk_ms]

            chunk_path = (
                f"{wav_path}_chunk_{index}.wav"
            )

            chunk.export(
                chunk_path,
                format="wav"
            )

            chunks.append(chunk_path)

        return chunks

    except Exception as e:
        raise RuntimeError(
            f"Audio chunking failed: {e}"
        ) from e


# --------------------------------------------------
# MAIN INPUT PROCESSOR
# --------------------------------------------------

def process_input(source: str) -> list:

    if not source:
        raise ValueError("No audio source provided.")

    print("\n========== WAVY AUDIO PROCESSOR ==========")

    if source.startswith(("http://", "https://")):

        print("Source detected: YouTube URL")

        downloaded_path = download_youtube_audio(source)

        print("Converting downloaded audio...")

        wav_path = convert_to_wav(downloaded_path)

    else:

        print("Source detected: Uploaded audio/video")

        wav_path = convert_to_wav(source)

    print("Creating audio chunks...")

    chunks = chunk_audio(wav_path)

    print(f"Audio processing completed: {len(chunks)} chunks")

    print("==========================================\n")

    return chunks
