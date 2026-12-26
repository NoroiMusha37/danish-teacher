"""Find each word in COR or COR.EXT, save its forms and its frequencies on the Zipf scale

Run src.ingest.sources first. Every run computes the four columns and all forms again.

    uv run python -m src.ingest.frequency_loader
"""

import asyncio
import logging
import math
import re
from collections import defaultdict

import wordfreq
from sqlalchemy import delete, insert, select

from src.database.models import Word, WordForm
from src.database.session import AsyncSessionLocal, engine
from src.ingest.sources import RAW_DIR
from src.logger import setup_logging

logger = logging.getLogger(__name__)

ARTICLE = re.compile(r"^(en|et|at) ")
GENDER = {"en": "fk", "et": "itk"}
# Parts of speech in COR for each part of speech on sprogdansk, the usual one first
COR_PARTS_OF_SPEECH = {
    "navneord": ("sb", "prop"),
    "udsagnsord": ("vb",),
    "tillægsord": ("adj",),
    "biord": ("adv", "adj"),
    "stedord": ("pron",),
    "talord": ("talord",),
    "forholdsord": ("præp",),
    "bindeord": ("konj",),
    "udråbsord": ("udråbsord",),
}
# The same for the DSL list, see https://korpus.dsl.dk/resources/details/freq-lemmas.html
DSL_PARTS_OF_SPEECH = {
    "navneord": ("NC", "NP", "NW"),
    "udsagnsord": ("V",),
    "tillægsord": ("A",),
    "biord": ("D", "A"),
    "stedord": ("P",),
    "talord": ("L", "LW"),
    "forholdsord": ("T",),
    "bindeord": ("C", "U"),
    "udråbsord": ("I",),
}


def zipf(share: float) -> float:
    """log10 of occurrences per billion words."""
    return math.log10(share * 1_000_000_000)


class Cor:
    """Base words of COR and COR.EXT with their ids and all their forms."""

    def __init__(self) -> None:
        # base word -> [(id, part of speech, gender of a noun or "")]
        self.entries: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
        # id -> {(tag, form)}
        self.forms: dict[str, set[tuple[str, str]]] = defaultdict(set)
        self._read("cor/cor1.5.1.0.tsv", base_word=1, tag=3, form=4)
        self._read("cor/corext1.0.tsv", base_word=1, tag=6, form=7)

    def _read(self, file: str, base_word: int, tag: int, form: int) -> None:
        for line in (RAW_DIR / file).read_text(encoding="utf-8").splitlines():
            columns = line.split("\t")
            # COR.41457.110.01 -> COR.41457, COR.EXT.138379.120.01 -> COR.EXT.138379
            cor_id = columns[0].rsplit(".", 2)[0]
            if cor_id not in self.forms:
                parts = columns[tag].split(".")
                gender = parts[1] if parts[0] == "sb" else ""
                self.entries[columns[base_word]].append((cor_id, parts[0], gender))
            self.forms[cor_id].add((columns[tag], columns[form]))

    def find(self, base_word: str, part_of_speech: str, article: str) -> list[str]:
        """Return the ids of the entries this word can be; several when the spelling is shared,
        like bog (book) and bog (beech)."""
        entries = self.entries.get(base_word) or self.entries.get(base_word.lower(), [])
        ids = sorted({cor_id for cor_id, _, _ in entries})
        if len(ids) == 1:
            return ids
        for wanted in COR_PARTS_OF_SPEECH[part_of_speech]:
            same = [entry for entry in entries if entry[1] == wanted]
            if article in GENDER:
                same = [entry for entry in same if entry[2] == GENDER[article]]
            if same:
                return sorted({cor_id for cor_id, _, _ in same})
        return []


class FrequencyLists:
    def __init__(self) -> None:
        # (DSL part of speech, base word) -> share of all words, already summed over all forms
        self.dsl: dict[tuple[str, str], float] = {}
        for variant in ("in", "ex"):
            text = (RAW_DIR / f"frequency/dsl/freq-30k-{variant}.txt").read_text(encoding="utf-8")
            for line in text.splitlines():
                part_of_speech, base_word, share = line.split("\t")
                self.dsl[part_of_speech, base_word] = float(share)

        self.subtitles: dict[str, int] = {}
        text = (RAW_DIR / "frequency/subtitles/da_full.txt").read_text(encoding="utf-8")
        for line in text.splitlines():
            form, count = line.split(" ")
            self.subtitles[form] = int(count)
        self.subtitle_total = sum(self.subtitles.values())

        self.wordfreq = wordfreq.get_frequency_dict("da")

    def dsl_zipf(self, base_word: str, part_of_speech: str) -> float | None:
        for dsl_part_of_speech in DSL_PARTS_OF_SPEECH[part_of_speech]:
            share = self.dsl.get((dsl_part_of_speech, base_word))
            if share:
                return zipf(share)
        return None

    def subtitle_zipf(self, forms: set[str]) -> float | None:
        count = sum(self.subtitles.get(form, 0) for form in forms)
        return zipf(count / self.subtitle_total) if count else None

    def wordfreq_zipf(self, forms: set[str]) -> float | None:
        share = sum(self.wordfreq.get(form, 0) for form in forms)
        return zipf(share) if share else None


async def load(cor: Cor, lists: FrequencyLists) -> None:
    async with AsyncSessionLocal.begin() as session:
        await session.execute(delete(WordForm))
        words = (await session.execute(select(Word))).scalars().all()
        rows = []
        for word in words:
            article = ARTICLE.match(word.word)
            base_word = ARTICLE.sub("", word.word)
            if " " in base_word:  # phrases get no id and no frequencies
                continue
            ids = cor.find(base_word, word.part_of_speech, article[1] if article else "")
            # Only a single entry is certain; shared spellings still share their forms
            word.cor_id = ids[0] if len(ids) == 1 else None
            if word.cor_id:
                rows += [
                    {"word_id": word.id, "tag": tag, "form": form}
                    for tag, form in cor.forms[word.cor_id]
                ]
            forms = {form.lower() for cor_id in ids for _, form in cor.forms[cor_id]}
            forms = forms or {base_word.lower()}
            word.dsl_zipf = lists.dsl_zipf(base_word, word.part_of_speech)
            word.subtitle_zipf = lists.subtitle_zipf(forms)
            word.wordfreq_zipf = lists.wordfreq_zipf(forms)
        found = sum(word.cor_id is not None for word in words)
        logger.info("%d of %d words found in COR or COR.EXT", found, len(words))
        await session.execute(insert(WordForm), rows)
        logger.info("%d forms saved", len(rows))
    await engine.dispose()


def main() -> None:
    setup_logging("frequency_loader")
    logger.info("Started")
    asyncio.run(load(Cor(), FrequencyLists()))
    logger.info("Finished")


if __name__ == "__main__":
    main()
