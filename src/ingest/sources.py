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
DANNET_URL = "https://github.com/kuhumcst/DanNet/releases/download/v2026-10-02"
VECTORS_URL = "https://korpus.dsl.dk/download/word2vec"
SOURCES = {
    # COR: Danish word register, every word with an id and all its forms
    "cor/cor1.5.1.0.tsv": "https://ordregister.dk/files/cor1.5.1.0.tsv",
    # COR.EXT: words from Den Danske Ordbog that COR leaves out, mostly compounds
    "cor/corext1.0.tsv": "https://ordregister.dk/files/corext1.0.tsv",
    # DSL: the 30,000 most frequent base words, with and without names and numbers
    "frequency/dsl/freq-lemma.zip": "https://korpus.dsl.dk/download/freq-lemma.zip",
    # OpenSubtitles 2018: how often each written form occurs
    "frequency/subtitles/da_full.txt": f"{SUBTITLES_URL}/da_full.txt",
    # DanNet: meanings of words and the relations between them
    "dannet/dannet-csv.zip": f"{DANNET_URL}/dannet-csv.zip",
    # DSL word2vec: 500 numbers per written form
    "vectors/dsl_skipgram_2020_m5_f500_epoch2_w5.model.w2v.bin": (
        f"{VECTORS_URL}/dsl_skipgram_2020_m5_f500_epoch2_w5.model.w2v.bin"
    ),
}
ARCHIVES = ["frequency/dsl/freq-lemma.zip", "dannet/dannet-csv.zip"]


def download(client: httpx.Client, url: str, target: Path) -> None:
    if target.exists():
        logger.info("%s: already saved", target.name)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    unfinished = target.with_name(f"{target.name}.part")
    with client.stream("GET", url) as response:
        response.raise_for_status()
        with unfinished.open("wb") as file:
            for piece in response.iter_bytes():
                file.write(piece)
    unfinished.rename(target)
    logger.info("%s: saved, %.1f MB", target.name, target.stat().st_size / 1_000_000)


def main() -> None:
    setup_logging("sources")
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        for path, url in SOURCES.items():
            download(client, url, RAW_DIR / path)
    for path in ARCHIVES:
        with zipfile.ZipFile(RAW_DIR / path) as archive:
            archive.extractall((RAW_DIR / path).parent)
    logger.info("Finished")


if __name__ == "__main__":
    main()
