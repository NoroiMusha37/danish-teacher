# Ingest

## Purpose

Download the source data for the Vocabulary dataset and, in later modules, clean it and load it into Postgres.

## Ownership

- `sprogdansk.py` — downloads sprogdansk.dk data: the word list, all word pages, all topic pages, all recordings
- `sprogdansk_parser.py` — reads the saved files into `Word`, `Example` and `Topic` objects; does not write anything
- `sprogdansk_loader.py` — saves the parsed data to the database; adds only new words and topics, never changes saved ones. Run it only after the recordings are downloaded
- `schemas.py` — pydantic schemas of the parsed data

## Local Contracts

- Download and parsing are separate steps. Raw files are saved exactly as received under `data/raw/<source>/`
- Downloads are resumable: saved files are skipped; run again to get missed pages
- sprogdansk.dk: one request at a time, 2 per second. Parallel downloads got HTTP 429
- On a failure: log it, wait 30 seconds, go on
- To get words added to the site later: delete `words-uk.json`, `topics.html` and `topics/`, then run the downloader and the loader again
- sprogdansk.dk layout in `data/raw/sprogdansk/`:
  - `words-uk.json` — word, slug, part of speech, IPA, Ukrainian, recording link
  - `words/word-<slug>.html` — example sentences. Audio links are not next to the sentence; they are in the page's embedded data, in the same order as the sentences that have a play button
  - `topics.html`, `topics/<topic>_page-<n>.html` — topic list and the words of each topic (100 per page)
- `data/audio/<name>.mp3` — recordings under the site's own names. Some links on the pages are dead (HTTP 404)
- Join the pieces of embedded page data (`DATA_BREAK`) before searching it; the cuts fall in the middle of links
- Example labels vary (`Eksempel 1`, `Ental bestemt`, `Grundform (en)`); find examples by the `examples-heading` section, not by label

## Work Guidance

## Verification

- After a complete `uv run python -m src.ingest.sprogdansk`, a second run must finish in seconds without warnings other than "does not exist"

## Child DOX Index

None.
