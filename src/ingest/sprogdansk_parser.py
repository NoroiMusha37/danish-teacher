import json
import logging
import re

from bs4 import BeautifulSoup, SoupStrainer

from src.ingest.schemas import Example, Topic, Word
from src.ingest.sprogdansk import DATA_BREAK, RAW_DIR

logger = logging.getLogger(__name__)

EXAMPLES_SECTION = SoupStrainer("section", attrs={"aria-labelledby": "examples-heading"})


class SprogdanskParser:
    def parse_words(self) -> list[Word]:
        words = []
        saved_words = json.loads((RAW_DIR / "words-uk.json").read_text(encoding="utf-8"))
        for count, saved in enumerate(saved_words, start=1):
            slug = saved["slug"]
            page = (RAW_DIR / "words" / f"word-{slug}.html").read_text(encoding="utf-8")
            words.append(
                Word(
                    slug=slug,
                    word=saved["word"],
                    part_of_speech=saved["pos"],
                    ipa=(saved.get("ipa") or "").strip("[]/ ") or None,
                    ukrainian=saved["translation"],
                    audio=(saved.get("audio") or "").removeprefix("/audio/") or None,
                    examples=self._parse_examples(slug, page),
                )
            )
            if count % 1000 == 0 or count == len(saved_words):
                logger.info("words: %d of %d", count, len(saved_words))
        return words

    def parse_topics(self) -> list[Topic]:
        topics = []
        for first_page in sorted((RAW_DIR / "topics").glob("*_page-1.html")):
            topic = self._parse_topic(first_page.name.removesuffix("_page-1.html"))
            if topic is not None:
                topics.append(topic)
        logger.info("topics: %d", len(topics))
        return topics

    @staticmethod
    def _parse_examples(slug: str, page: str) -> list[Example]:
        items = BeautifulSoup(page, "html.parser", parse_only=EXAMPLES_SECTION).select("li")
        data = DATA_BREAK.sub("", page)
        recordings = re.findall(
            r'\\"audioUrl\\":\\"/audio/([^"\\]+)\\",\\"sizeClassName\\":\\"w-9', data
        )

        next_recording = iter(recordings)
        examples = []
        for item in items:
            danish, ukrainian = item.select("p")
            examples.append(
                Example(
                    danish=danish.get_text().strip(),
                    # Some translations on the site have visible <b> marks in the text
                    ukrainian=re.sub("</?b>", "", ukrainian.get_text()).strip(),
                    audio=next(next_recording) if item.button else None,
                )
            )
        return examples

    @staticmethod
    def _parse_topic(slug: str) -> Topic | None:
        word_slugs = []
        number = 1
        while (path := RAW_DIR / "topics" / f"{slug}_page-{number}.html").exists():
            soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
            # Home / topics / section / topic
            breadcrumbs = next(
                data["itemListElement"]
                for script in soup.select('script[type="application/ld+json"]')
                if (data := json.loads(script.string))["@type"] == "BreadcrumbList"
            )
            if len(breadcrumbs) < 4:
                return None
            word_slugs += [link["href"].split("/")[3] for link in soup.select('a[href^="/uk/word/"]')]
            number += 1
        return Topic(
            slug=slug,
            name=breadcrumbs[3]["name"],
            section=breadcrumbs[2]["name"],
            word_slugs=list(dict.fromkeys(word_slugs)),
        )
