"""Convert sprogdansk recordings to mp3

Replaces the files under the same names. Run it only after sprogdansk.py has finished.

    uv run python -m src.ingest.mp3_converter
"""

import logging
import wave
from pathlib import Path

import lameenc

from src.ingest.sprogdansk import AUDIO_DIR
from src.logger import setup_logging

BIT_RATE = 48  # kbps, the same as the generated Christel audio

logger = logging.getLogger(__name__)


def is_wav(path: Path) -> bool:
    with path.open("rb") as file:
        return file.read(4) == b"RIFF"


def convert_to_mp3(path: Path) -> None:
    with wave.open(str(path)) as recording:
        encoder = lameenc.Encoder()
        encoder.set_bit_rate(BIT_RATE)
        encoder.set_in_sample_rate(recording.getframerate())
        encoder.set_channels(recording.getnchannels())
        encoder.set_quality(2)
        sound = recording.readframes(recording.getnframes())
    path.write_bytes(encoder.encode(sound) + encoder.flush())


def main() -> None:
    setup_logging("mp3_converter")
    paths = list(AUDIO_DIR.glob("*.mp3"))
    logger.info("Started: %d files", len(paths))
    converted = 0
    for number, path in enumerate(paths, start=1):
        if is_wav(path):
            convert_to_mp3(path)
            converted += 1
        if number % 1000 == 0:
            logger.info("%d of %d", number, len(paths))
    logger.info("Finished: %d converted, %d were already mp3", converted, len(paths) - converted)


if __name__ == "__main__":
    main()
