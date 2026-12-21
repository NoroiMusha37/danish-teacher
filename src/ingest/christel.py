"""Generate audio for words and examples that have no recording, read by the Danish voice Christel

Run it after sprogdansk_loader.py. Every run continues with the rows that still have no audio.

    uv run python -m src.ingest.christel
"""

import asyncio
import hashlib
import logging

import edge_tts
from aiohttp import ClientError
from edge_tts.exceptions import EdgeTTSException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Example, Word
from src.database.session import AsyncSessionLocal, engine
from src.ingest.sprogdansk import AUDIO_DIR
from src.logger import setup_logging

VOICE = "da-DK-ChristelNeural"
REQUESTS_AT_ONCE = 16
MAX_RETRIES = 5
RETRY_DELAY = 60  # seconds

logger = logging.getLogger(__name__)
limit = asyncio.Semaphore(REQUESTS_AT_ONCE)


def audio_name(text: str) -> str:
    """The same text always gets the same file, so it is generated only once."""
    return f"christel/{hashlib.md5(text.encode()).hexdigest()}.mp3"


async def save_audio(text: str) -> None:
    path = AUDIO_DIR / audio_name(text)
    if path.exists():
        return
    async with limit:
        speech = edge_tts.Communicate(text, VOICE, max_retries=MAX_RETRIES, retry_delay=RETRY_DELAY)
        try:
            chunks = [chunk["data"] async for chunk in speech.stream() if chunk["type"] == "audio"]
        except (EdgeTTSException, ClientError, TimeoutError) as error:
            logger.warning("%s: %r", text, error)
            return
    path.write_bytes(b"".join(chunks))


async def silent_texts(session: AsyncSession) -> list[tuple[Word | Example, str]]:
    words = await session.execute(select(Word).where(Word.audio.is_(None)))
    examples = await session.execute(select(Example).where(Example.audio.is_(None)))
    return [(word, word.word) for word in words.scalars()] + [
        (example, example.danish) for example in examples.scalars()
    ]


async def link_audio() -> int:
    """Write the names of generated files into the rows, return how many rows still have none."""
    async with AsyncSessionLocal() as session:
        silent = await silent_texts(session)
        for row, text in silent:
            if (AUDIO_DIR / audio_name(text)).exists():
                row.audio = audio_name(text)
        await session.commit()
    return sum(row.audio is None for row, _ in silent)


async def fill_missing_audio() -> None:
    (AUDIO_DIR / "christel").mkdir(exist_ok=True)
    # Files from a run that was stopped are linked first
    await link_audio()
    async with AsyncSessionLocal() as session:
        texts = {text for _, text in await silent_texts(session)}
    logger.info("Started: %d texts without audio", len(texts))

    requests = [save_audio(text) for text in texts]
    for number, finished in enumerate(asyncio.as_completed(requests), start=1):
        await finished
        if number % 100 == 0:
            logger.info("%d of %d", number, len(texts))

    logger.info("Finished: %d rows still without audio", await link_audio())
    await engine.dispose()


def main() -> None:
    setup_logging("christel")
    asyncio.run(fill_missing_audio())


if __name__ == "__main__":
    main()
