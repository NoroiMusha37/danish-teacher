"""Save each word's meaning vector from DSL word2vec into words.vector

Run src.ingest.sources first. Every run overwrites the column.

    uv run python -m src.ingest.vector_loader
"""

import asyncio
import logging
from array import array
from collections import defaultdict

from sqlalchemy import select

from src.database.models import Word
from src.database.session import AsyncSessionLocal, engine
from src.ingest.frequency_loader import ARTICLE
from src.ingest.sources import RAW_DIR
from src.logger import setup_logging

logger = logging.getLogger(__name__)

VECTORS_FILE = RAW_DIR / "vectors/dsl_skipgram_2020_m5_f500_epoch2_w5.model.w2v.bin"


def read_vectors(wanted: set[str]) -> dict[str, list[float]]:
    """Return the vectors of the wanted spellings.

    word2vec binary format: a line "<number of words> <numbers per vector>", then for every
    word its spelling, a space and the numbers as 4-byte floats, with nothing in between.
    """
    vectors = {}
    with VECTORS_FILE.open("rb") as file:
        count, size = map(int, file.readline().split())
        for _ in range(count):
            spelling = bytearray()
            while (character := file.read(1)) != b" ":
                spelling += character
            numbers = file.read(size * 4)
            spelling = spelling.decode("utf-8", errors="replace")
            if spelling in wanted:
                vectors[spelling] = array("f", numbers).tolist()
    return vectors


async def load() -> None:
    async with AsyncSessionLocal.begin() as session:
        words = (await session.execute(select(Word))).scalars().all()
        # The file has lowercase spellings only, phrases get no vector
        by_spelling = defaultdict(list)
        for word in words:
            base_word = ARTICLE.sub("", word.word)
            if " " not in base_word:
                by_spelling[base_word.lower()].append(word)
        vectors = read_vectors(set(by_spelling))
        for word in words:
            word.vector = None
        for spelling, vector in vectors.items():
            for word in by_spelling[spelling]:
                word.vector = vector
        found = sum(len(by_spelling[spelling]) for spelling in vectors)
        logger.info("%d of %d words have a vector", found, len(words))
    await engine.dispose()


def main() -> None:
    setup_logging("vector_loader")
    logger.info("Started")
    asyncio.run(load())
    logger.info("Finished")


if __name__ == "__main__":
    main()
