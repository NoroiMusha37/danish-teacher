# CLAUDE.md

This file provides guidance to agents when working with code in this repository.

## Facts
Every time you get new information about this project, or new way of interaction with 
library/models/services, or specific instructions from user on how to test/implement new feature,
add short description of acquired knowledge here in bulleted list:
- After work is done in worktrees - merge worktree branch into main locally (`git merge`); do NOT push worktree branches to remote; Delete worktree after successful merge;
- If needed DTO model - create pydantic schema in separate schemas.py file related to working module
- Never add anything to `__init__.py`. Use full-path imports.
- Dependencies are managed with `uv` (`uv add <pkg>`); run code with `uv run`.
- Scraped data (sprogdansk.dk etc.) goes to git-ignored `data/`; it is for private use and never committed. Scrape sprogdansk.dk one request at a time, 2 per second (faster gets HTTP 429).
- sprogdansk.dk audio files end in `.mp3` but are WAV (RIFF header); `src/ingest/mp3_converter.py` turns them into real mp3 (48 kbps, no audible difference to the user).
- Word TTS voice: `da-DK-ChristelNeural` via `edge-tts` (fallback: Azure free tier, same voice). TTS only for words sprogdansk has no recording for.
