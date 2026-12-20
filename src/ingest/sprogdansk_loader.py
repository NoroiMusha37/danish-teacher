"""Save parsed words, examples and topics to the database. What is already there is not changed

Run it only after sprogdansk.py has finished: recordings that are not downloaded yet are left out.

    uv run python -m src.ingest.sprogdansk_loader
"""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Example, Topic, Word, WordTopic
from src.database.session import AsyncSessionLocal, engine
from src.ingest import schemas
from src.ingest.sprogdansk import AUDIO_DIR
from src.ingest.sprogdansk_parser import SprogdanskParser
from src.logger import setup_logging

logger = logging.getLogger(__name__)


class SprogdanskLoader:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        # Compared as text, because Windows ignores letter case when looking for a file
        self.recordings = {path.name for path in AUDIO_DIR.iterdir()}

    async def load_words(self, words: list[schemas.Word]) -> None:
        result = await self.session.execute(select(Word.slug))
        saved_slugs = set(result.scalars())
        rows = [
            Word(
                slug=word.slug,
                word=word.word,
                part_of_speech=word.part_of_speech,
                ipa=word.ipa,
                ukrainian=word.ukrainian,
                audio=self._existing_recording(word.audio),
                examples=[
                    Example(
                        danish=example.danish,
                        ukrainian=example.ukrainian,
                        audio=self._existing_recording(example.audio),
                    )
                    for example in word.examples
                ],
            )
            for word in words
            if word.slug not in saved_slugs
        ]
        self.session.add_all(rows)
        await self.session.flush()
        logger.info(
            "new words: %d, new examples: %d", len(rows), sum(len(row.examples) for row in rows)
        )

    async def load_topics(self, topics: list[schemas.Topic]) -> None:
        new_topics = await self.session.execute(
            insert(Topic).on_conflict_do_nothing().returning(Topic.id),
            [{"slug": t.slug, "name": t.name, "section": t.section} for t in topics],
        )

        word_ids = await self._ids_by_slug(Word)
        topic_ids = await self._ids_by_slug(Topic)
        new_links = await self.session.execute(
            insert(WordTopic).on_conflict_do_nothing().returning(WordTopic.word_id),
            [
                {"word_id": word_ids[slug], "topic_id": topic_ids[topic.slug]}
                for topic in topics
                for slug in topic.word_slugs
            ],
        )
        logger.info(
            "new topics: %d, new topic links: %d", len(new_topics.all()), len(new_links.all())
        )

    async def _ids_by_slug(self, model: type[Word] | type[Topic]) -> dict[str, int]:
        rows = await self.session.execute(select(model.slug, model.id))
        return {slug: row_id for slug, row_id in rows}

    def _existing_recording(self, name: str | None) -> str | None:
        """Some links on the site are dead, so keep only recordings that were downloaded."""
        if name is None or name in self.recordings:
            return name
        logger.warning("%s: not downloaded, left out", name)
        return None


async def load(words: list[schemas.Word], topics: list[schemas.Topic]) -> None:
    async with AsyncSessionLocal.begin() as session:
        loader = SprogdanskLoader(session)
        await loader.load_words(words)
        await loader.load_topics(topics)
    await engine.dispose()


def main() -> None:
    setup_logging("sprogdansk_loader")
    logger.info("Started")
    parser = SprogdanskParser()
    topics = parser.parse_topics()
    words = parser.parse_words()
    asyncio.run(load(words, topics))
    logger.info("Finished")


if __name__ == "__main__":
    main()
