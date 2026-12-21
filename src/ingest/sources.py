"""Download the word lists used to enrich the vocabulary into data/raw/, saved files are skipped

    uv run python -m src.ingest.sources
"""

import logging
import zipfile
from pathlib import Path

import httpx

from src.config import settings
from src.logger import setup_logging

logger = logging.getLogger(__name__)

RAW_DIR = settings.data_dir / "raw"
SUBTITLES_URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/da"
SOURCES = {
    # COR: Danish word register, every word with an id and all its forms
    "cor/cor1.5.1.0.tsv": "https://ordregister.dk/files/cor1.5.1.0.tsv",
    # COR.EXT: words from Den Danske Ordbog that COR leaves out, mostly compounds
    "cor/corext1.0.tsv": "https://ordregister.dk/files/corext1.0.tsv",
    # DSL: the 30,000 most frequent base words, with and without names and numbers
    "frequency/dsl/freq-lemma.zip": "https://korpus.dsl.dk/download/freq-lemma.zip",
    # OpenSubtitles 2018: how often each written form occurs
    "frequency/subtitles/da_full.txt": f"{SUBTITLES_URL}/da_full.txt",
}


def download(client: httpx.Client, url: str, target: Path) -> None:
    if target.exists():
        logger.info("%s: already saved", target.name)
        return
    response = client.get(url)
    response.raise_for_status()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(response.content)
    logger.info("%s: saved, %.1f MB", target.name, len(response.content) / 1_000_000)


def main() -> None:
    setup_logging("sources")
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for path, url in SOURCES.items():
            download(client, url, RAW_DIR / path)
    with zipfile.ZipFile(RAW_DIR / "frequency/dsl/freq-lemma.zip") as archive:
        archive.extractall(RAW_DIR / "frequency/dsl")
    logger.info("Finished")


if __name__ == "__main__":
    main()
