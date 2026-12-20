"""Download pages from sprogdansk.dk into data/raw/sprogdansk/ and recordings into data/audio/

Saved files are skipped, so run it again to continue or to get missed pages.

    uv run python -m src.ingest.sprogdansk  # about 2 hours
"""

import json
import logging
import re
import time
from pathlib import Path

import httpx

from src.config import settings
from src.logger import setup_logging

logger = logging.getLogger(__name__)

BASE_URL = "https://sprogdansk.dk"
RAW_DIR = settings.data_dir / "raw" / "sprogdansk"
AUDIO_DIR = settings.data_dir / "audio"
PAUSE_SECONDS = 0.3  # with the request itself, about 2 pages per second
FAILURE_WAIT_SECONDS = 30
TOPIC_PAGE_SIZE = 100
# Pages carry their data in several pieces; this is what stands between two pieces
DATA_BREAK = re.compile(r'"\]\)</script><script[^>]*>self\.__next_f\.push\(\[1,"')


class SprogdanskDownloader:
    def __init__(self, client: httpx.Client) -> None:
        self.client = client

    def download_topics(self) -> None:
        topics_page = self._load_or_download("/uk/topics/", RAW_DIR / "topics.html")
        if topics_page is None:
            return
        topics = sorted(set(re.findall(r"/uk/topics/([a-z0-9-]+)", topics_page)))
        for count, topic in enumerate(topics, start=1):
            self._download_topic(topic)
            if count % 25 == 0 or count == len(topics):
                logger.info("topics: %d of %d", count, len(topics))

    def download_words(self) -> None:
        words_json = self._load_or_download("/data/words-uk.json", RAW_DIR / "words-uk.json")
        if words_json is None:
            return
        slugs = [word["slug"] for word in json.loads(words_json)]
        for count, slug in enumerate(slugs, start=1):
            self._load_or_download(f"/uk/word/{slug}/", RAW_DIR / "words" / f"word-{slug}.html")
            if count % 100 == 0 or count == len(slugs):
                logger.info("words: %d of %d", count, len(slugs))

    def download_audio(self) -> None:
        links = self._find_audio_links()
        logger.info("audio: %d recordings found", len(links))
        for count, link in enumerate(links, start=1):
            target = AUDIO_DIR / link.removeprefix("/audio/")
            if not target.exists():
                response = self._request(link)
                if response is not None:
                    self._save(target, response.content)
            if count % 100 == 0 or count == len(links):
                logger.info("audio: %d of %d", count, len(links))

    @staticmethod
    def _find_audio_links() -> list[str]:
        """Collect recordings of words and example sentences from the saved files"""
        words = json.loads((RAW_DIR / "words-uk.json").read_text(encoding="utf-8"))
        links = {word["audio"] for word in words if word.get("audio")}
        for page in (RAW_DIR / "words").glob("*.html"):
            # Link can be cut in half
            data = DATA_BREAK.sub("", page.read_text(encoding="utf-8"))
            links.update(re.findall(r'\\"audioUrl\\":\\"([^"\\]+)', data))
        return sorted(links)

    def _download_topic(self, topic: str) -> None:
        path = f"/uk/topics/{topic}/"
        number = 1
        while True:
            page = self._load_or_download(path, RAW_DIR / "topics" / f"{topic}_page-{number}.html")
            if page is None or len(set(re.findall(r'/uk/word/([^/"\\]+)', page))) < TOPIC_PAGE_SIZE:
                break
            number += 1
            path = f"/uk/topics/{topic}/page/{number}/"

    def _load_or_download(self, path: str, target: Path) -> str | None:
        if target.exists():
            return target.read_text(encoding="utf-8")
        response = self._request(path)
        if response is None:
            return None
        self._save(target, response.content)
        return response.text

    def _request(self, path: str) -> httpx.Response | None:
        time.sleep(PAUSE_SECONDS)
        try:
            response = self.client.get(path)
            if response.status_code == 404:
                logger.warning("%s: does not exist", path)
                return None
            response.raise_for_status()
            return response
        except httpx.HTTPError as error:
            logger.warning("%s: %r, waiting %d seconds", path, error, FAILURE_WAIT_SECONDS)
            time.sleep(FAILURE_WAIT_SECONDS)
            return None

    @staticmethod
    def _save(target: Path, content: bytes) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def main() -> None:
    setup_logging("sprogdansk")
    logger.info("Started, saving to %s", RAW_DIR)
    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        downloader = SprogdanskDownloader(client)
        downloader.download_topics()
        downloader.download_words()
        downloader.download_audio()
    logger.info("Finished")


if __name__ == "__main__":
    main()
