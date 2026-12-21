# Ingest

## Purpose

Download the source data for the Vocabulary dataset and, in later modules, clean it and load it into Postgres.

## Ownership

- `sprogdansk.py` — downloads sprogdansk.dk data: the word list, all word pages, all topic pages, all recordings
- `sprogdansk_parser.py` — reads the saved files into `Word`, `Example` and `Topic` objects; does not write anything
- `sprogdansk_loader.py` — saves the parsed data to the database; adds only new words and topics, never changes saved ones. Run it only after the recordings are downloaded
- `mp3_converter.py` — converts downloaded recordings from WAV to real mp3 (48 kbps), under the same names; skips files that are already mp3
- `christel.py` — generates audio with the voice `da-DK-ChristelNeural` (`edge-tts`) for words and examples with empty `audio`, 16 requests at once. First makes the files, then writes their names into the rows, so a stopped run loses nothing. Refused requests are retried by `edge-tts` itself (`max_retries`, `retry_delay`), waiting 1, 2, 4, 8, 16 min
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
- `data/audio/christel/<md5 of the text>.mp3` — generated audio; the same text always gets the same file, so it survives a database rebuild
- Order after a download: `mp3_converter`, `sprogdansk_loader`, `christel`. The loader leaves out recordings that are not on disk, and never fills them in later
- Join the pieces of embedded page data (`DATA_BREAK`) before searching it; the cuts fall in the middle of links
- Example labels vary (`Eksempel 1`, `Ental bestemt`, `Grundform (en)`); find examples by the `examples-heading` section, not by label

## Work Guidance

- `edge-tts` is an unofficial free service; on 2026-12-20 Danish voices failed for hours (`ConnectionClosedBeforeAudio`) while English worked. Later runs worked for 45 min (night) and 5 min (morning) before most requests were refused, so Microsoft seems to limit by IP over a long time. User: stay with `edge-tts`, no paid TTS

## Verification

- After a complete `uv run python -m src.ingest.sprogdansk`, a second run must finish in seconds without warnings other than "does not exist"

## Child DOX Index

None.
