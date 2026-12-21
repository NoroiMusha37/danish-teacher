"""Link words to each other with relations from DanNet, e.g. spaghetti -> pasta (broader word)

Run src.ingest.sources first. Every run builds all relations again.

    uv run python -m src.ingest.dannet_linker
"""

import asyncio
import csv
import logging
from collections import Counter, defaultdict

from sqlalchemy import delete, select

from src.database.models import Word, WordRelation
from src.database.session import AsyncSessionLocal, engine
from src.ingest.frequency_loader import ARTICLE
from src.ingest.sources import RAW_DIR
from src.logger import setup_logging

logger = logging.getLogger(__name__)

DANNET_DIR = RAW_DIR / "dannet"
# DanNet has only nouns, verbs and adjectives
DANNET_PARTS_OF_SPEECH = {"navneord": "noun", "udsagnsord": "verb", "tillægsord": "adjective"}
# DanNet relation -> our relation type; the other relations were too noisy in samples
RELATION_TYPES = {
    "https://globalwordnet.github.io/schemas/wn#hypernym": "broader",
    "https://globalwordnet.github.io/schemas/wn#mero_part": "part",
    "https://globalwordnet.github.io/schemas/wn#domain_topic": "topic",
}


def read(file: str) -> list[list[str]]:
    with (DANNET_DIR / file).open(encoding="utf-8", newline="") as opened:
        return list(csv.reader(opened))


def find_relations(words: list[Word]) -> set[tuple[int, int, str]]:
    """Return (word id, related word id, type) for every relation between words"""
    entries = defaultdict(list)  # (spelling, part of speech) -> DanNet word ids
    for dannet_id, spelling, part_of_speech, *_ in read("words.csv"):
        entries[spelling, part_of_speech].append(dannet_id)
    meanings = defaultdict(set)  # DanNet word id -> its meanings (synsets)
    for _, synset, dannet_id, *_ in read("senses.csv"):
        meanings[dannet_id].add(synset)

    # Meaning -> our words that have it. Words with several DanNet entries are left out,
    # because it is unclear which entry is meant
    words_by_meaning = defaultdict(set)
    for word in words:
        base_word = ARTICLE.sub("", word.word)
        part_of_speech = DANNET_PARTS_OF_SPEECH.get(word.part_of_speech)
        dannet_ids = entries.get((base_word, part_of_speech), [])
        if part_of_speech and " " not in base_word and len(dannet_ids) == 1:
            for synset in meanings[dannet_ids[0]]:
                words_by_meaning[synset].add(word.id)

    relations = set()
    for word_ids in words_by_meaning.values():
        for word_id in word_ids:
            for related_id in word_ids - {word_id}:
                relations.add((word_id, related_id, "same_meaning"))
    for synset, dannet_relation, related_synset in read("relations.csv"):
        relation_type = RELATION_TYPES.get(dannet_relation)
        if not relation_type:
            continue
        for word_id in words_by_meaning.get(synset, ()):
            for related_id in words_by_meaning.get(related_synset, ()):
                if word_id != related_id:
                    relations.add((word_id, related_id, relation_type))
    return relations


async def link() -> None:
    async with AsyncSessionLocal.begin() as session:
        words = (await session.execute(select(Word))).scalars().all()
        relations = find_relations(words)
        await session.execute(delete(WordRelation))
        session.add_all(
            WordRelation(word_id=word_id, related_id=related_id, type=relation_type)
            for word_id, related_id, relation_type in relations
        )
        counts = Counter(relation_type for _, _, relation_type in relations)
        logger.info("Relations: %s", dict(counts))
    await engine.dispose()


def main() -> None:
    setup_logging("dannet_linker")
    logger.info("Started")
    asyncio.run(link())
    logger.info("Finished")


if __name__ == "__main__":
    main()
