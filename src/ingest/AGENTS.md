# Ingest

## Purpose

Download the source data for the Vocabulary dataset and, in later modules, clean it and load it into Postgres.

## Ownership

- `sprogdansk.py` — downloads sprogdansk.dk data: the word list, all word pages, all topic pages, all recordings
- `sprogdansk_parser.py` — reads the saved files into `Word`, `Example` and `Topic` objects; does not write anything
- `sprogdansk_loader.py` — saves the parsed data to the database; adds only new words and topics, never changes saved ones. Run it only after the recordings are downloaded
- `mp3_converter.py` — converts downloaded recordings from WAV to real mp3 (48 kbps), under the same names; skips files that are already mp3
- `christel.py` — generates audio with the voice `da-DK-ChristelNeural` (`edge-tts`) for words and examples with empty `audio`, 16 requests at once. First makes the files, then writes their names into the rows, so a stopped run loses nothing. Refused requests are retried by `edge-tts` itself (`max_retries`, `retry_delay`), waiting 1, 2, 4, 8, 16 min
- `sources.py` — downloads COR, COR.EXT, the DSL frequency list, the full OpenSubtitles list, DanNet and the DSL word vectors (2.8 GB) into `data/raw/`; skips saved files, saves in pieces and renames a file only when it is complete. wordfreq needs no download, its data comes with the library
- `frequency_loader.py` — fills `words.cor_id`, the three `*_zipf` columns and `word_forms` (every COR form with its tag); rebuilds them on every run. Frequencies add up all forms. A word whose spelling has several entries (bog = book and beech) gets no id and no saved forms, but its frequencies use the forms of all entries
- `phrase_linker.py` — fills `phrase_words`: each phrase linked to the words it is made of; rebuilds all links on every run. A word whose base form is the part wins over words that only have it as a form; for shared spellings, after `at` comes the verb, after `en`/`et` the noun; parts that stay unclear get no link (a rule "no en/et before = no noun" was wrong 15 of 30 times)
- `dannet_linker.py` — fills `word_relations` from DanNet: broader word, part, topic area, and same meaning (stored both ways); rebuilds all on every run. Matched by spelling + part of speech; words with several DanNet entries are skipped. A DanNet entry can have several meanings and the links of all of them are kept, so some are from a rare meaning (et lån -> et bogstav, from "loanword"). In samples, topic area was the noisiest of the four; DanNet's agent, similar and used-for relations were too noisy and are not loaded
- `vector_loader.py` — fills `words.vector` from DSL word2vec by the lowercase base word; overwrites the column on every run. Reads the 2.8 GB file in one pass (about 10 s) and keeps only our spellings. Phrases get none; cards with the same spelling share a vector, which mixes meanings (en sky is close to Himlen but also to et team). No index: a full search over all words took 35 ms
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
- Full run order: `sprogdansk`, `mp3_converter`, `sprogdansk_loader`, `christel`, `sources`, then `frequency_loader`, `phrase_linker`, `dannet_linker`, `vector_loader` (step by step in the root README). The loader leaves out recordings that are not on disk, and never fills them in later
- `data/raw/cor/` — `cor1.5.1.0.tsv` (COR: id, base word, homograph note, tag, form, norm) and `corext1.0.tsv` (COR.EXT: same idea, form in column 8). Only 169 base words are in both
- `data/raw/frequency/dsl/` — two variants of the top 30,000 base words, with (`in`) and without (`ex`) names and numbers; same value for a word in both. Match by part of speech + word
- `data/raw/frequency/subtitles/da_full.txt` — `word count`, lowercase, 88.6 million words in total
- `data/raw/dannet/` — DanNet CSV (CC BY-SA 4.0): `words.csv` (id, spelling, part of speech), `senses.csv` (sense, synset = meaning, word id), `relations.csv` (synset, relation URL, synset). No COR ids in these files
- `data/raw/vectors/` — DSL word2vec, word2vec C binary format: 1,389,669 lowercase written forms, 500 numbers each, most frequent first; no part of speech
- Join the pieces of embedded page data (`DATA_BREAK`) before searching it; the cuts fall in the middle of links
- Example labels vary (`Eksempel 1`, `Ental bestemt`, `Grundform (en)`); find examples by the `examples-heading` section, not by label

## Work Guidance

- `edge-tts` is an unofficial free service; on 2026-12-20 Danish voices failed for hours (`ConnectionClosedBeforeAudio`) while English worked. Later runs worked for 45 min (night) and 5 min (morning) before most requests were refused, so Microsoft seems to limit by IP over a long time. User: stay with `edge-tts`, no paid TTS

## Verification

- After a complete `uv run python -m src.ingest.sprogdansk`, a second run must finish in seconds without warnings other than "does not exist"

## Child DOX Index

None.
