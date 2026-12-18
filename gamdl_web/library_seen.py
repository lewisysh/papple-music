"""Library songs a whole-library download has already dealt with.

Downloading the whole library again checks every song again, and the ones not
linked to the catalog take seconds each. With "new songs only" on, songs
recorded here are left out, so a run only handles what was added since.

A song is recorded once it was downloaded or skipped. One that failed is tried
again on the next few runs, then left out too: an error that keeps coming back
(the song left the store) would otherwise be paid for on every run. A run with
the setting off still checks everything.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Iterable

import structlog

from .config import DATA_DIR

logger = structlog.get_logger("gamdl_web")

SEEN_PATH = DATA_DIR / "library_seen.json"
# Runs a failing song is tried in before "new songs only" leaves it out.
MAX_FAILED_RUNS = 3
SAVE_EVERY_SECS = 15


class LibrarySeen:
    def __init__(self, path: Path = SEEN_PATH):
        self.path = path
        self._seen: set[str] = set()
        self._failed: dict[str, int] = {}
        self._dirty = False
        self._saved_at = time.monotonic()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self._seen = {str(i) for i in data.get("seen", [])}
            self._failed = {str(k): int(v) for k, v in (data.get("failed") or {}).items()}
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    def __len__(self) -> int:
        return len(self._seen)

    def settled(self, song_id: str) -> bool:
        """Whether "new songs only" leaves this song out."""
        return song_id in self._seen or self._failed.get(song_id, 0) >= MAX_FAILED_RUNS

    def done(self, song_ids: Iterable[str]) -> None:
        for song_id in song_ids:
            if song_id not in self._seen:
                self._seen.add(song_id)
                self._dirty = True
            if self._failed.pop(song_id, None) is not None:
                self._dirty = True
        self._save_now_and_then()

    def failed(self, song_ids: Iterable[str]) -> None:
        for song_id in song_ids:
            if song_id not in self._seen:
                self._failed[song_id] = self._failed.get(song_id, 0) + 1
                self._dirty = True
        self._save_now_and_then()

    def given_up(self, song_ids: Iterable[str]) -> int:
        """How many of these failed often enough to be left out from now on."""
        return sum(self._failed.get(i, 0) >= MAX_FAILED_RUNS for i in song_ids)

    def _save_now_and_then(self) -> None:
        # A run marks thousands of songs: write the file at intervals, and at the end.
        if self._dirty and time.monotonic() - self._saved_at >= SAVE_EVERY_SECS:
            self.save()

    def save(self) -> None:
        if not self._dirty:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps({"seen": sorted(self._seen), "failed": self._failed}), encoding="utf-8"
            )
            tmp.replace(self.path)
            self._dirty = False
            self._saved_at = time.monotonic()
        except OSError as e:
            logger.debug("library_seen_save_failed", error=str(e))
