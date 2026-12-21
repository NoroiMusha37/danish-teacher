"""Link each phrase to the words it is made of, e.g. at tage toget -> at tage, et tog

Run src.ingest.sources first. Every run builds all links again.

    uv run python -m src.ingest.phrase_linker
"""

import asyncio
import logging
import re
from collections import defaultdict

from sqlalchemy import delete, select

from src.database.models import PhraseWord, Word
from src.database.session import AsyncSessionLocal, engine
from src.ingest.frequency_loader import ARTICLE, Cor
from src.logger import setup_logging

logger = logging.getLogger(__name__)

PUNCTUATION = re.compile(r"[.,!?;:()«»\"]")
SEPARATORS = re.compile(r"[\s/]+")


class PhraseSplitter:
    """Finds the words of our list that a phrase is made of."""

    def __init__(self, words: list[Word], cor: Cor) -> None:
        self.by_base_word: dict[str, list[Word]] = defaultdict(list)
        self.by_lowercase_base_word: dict[str, list[Word]] = defaultdict(list)
        self.by_form: dict[str, list[Word]] = defaultdict(list)
        for word in words:
            article = ARTICLE.match(word.word)
            base_word = ARTICLE.sub("", word.word)
            if " " in base_word:
                continue
            self.by_base_word[base_word].append(word)
            self.by_lowercase_base_word[base_word.lower()].append(word)
            ids = cor.find(base_word, word.part_of_speech, article[1] if article else "")
            for form in set().union(*(cor.forms[cor_id] for cor_id in ids)) or {base_word}:
                self.by_form[form.lower()].append(word)

    def split(self, phrase: str) -> set[int]:
        """Return the ids of the words in the phrase, unclear parts are left out."""
        parts = [part for part in SEPARATORS.split(PUNCTUATION.sub("", phrase)) if part]
        # The article in front belongs to the phrase itself: en rød peberfrugt, at tage toget
        start = 1 if parts[0] in ("en", "et", "at") and len(parts) > 1 else 0
        found = set()
        for position in range(start, len(parts)):
            previous = parts[position - 1].lower() if position else ""
            word = self._find(parts[position], previous)
            if word:
                found.add(word.id)
        return found

    def _find(self, part: str, previous: str) -> Word | None:
        # A word whose base form is the part wins over words that only have it as a form
        candidates = (
            self.by_base_word.get(part)
            or self.by_lowercase_base_word.get(part.lower())
            or self.by_form.get(part.lower(), [])
        )
        # Several words with the same spelling: after "at" comes a verb, after "en"/"et" a noun
        if len(candidates) > 1 and previous == "at":
            candidates = [word for word in candidates if word.part_of_speech == "udsagnsord"]
        elif len(candidates) > 1 and previous in ("en", "et"):
            candidates = [word for word in candidates if word.word.startswith(f"{previous} ")]
        return candidates[0] if len(candidates) == 1 else None


async def link(cor: Cor) -> None:
    async with AsyncSessionLocal.begin() as session:
        words = (await session.execute(select(Word))).scalars().all()
        splitter = PhraseSplitter(words, cor)
        phrases = [word for word in words if " " in ARTICLE.sub("", word.word)]
        await session.execute(delete(PhraseWord))
        links = [
            PhraseWord(phrase_id=phrase.id, word_id=word_id)
            for phrase in phrases
            for word_id in splitter.split(phrase.word)
        ]
        session.add_all(links)
        linked = len({link.phrase_id for link in links})
        logger.info(
            "%d links, %d of %d phrases have at least one", len(links), linked, len(phrases)
        )
    await engine.dispose()


def main() -> None:
    setup_logging("phrase_linker")
    logger.info("Started")
    asyncio.run(link(Cor()))
    logger.info("Finished")


if __name__ == "__main__":
    main()
