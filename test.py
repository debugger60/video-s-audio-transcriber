from utils.audio_processor import process_input
from core.transcriber import transcribe_all

source="https://youtu.be/ulEuqnsUNCY?si=qPTJmZl48GVS6CDH"


chunks = process_input(source)

transcribe_all(chunks)