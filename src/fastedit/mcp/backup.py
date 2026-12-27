"""Standalone backup and atomic write utilities -- no MCP dependency.

BackupStore and _atomic_write are pure filesystem utilities used by both
the MCP server and the CLI. Extracted here so the CLI can import them
without pulling in the `mcp` package.
"""

from __future__ import annotations

import contextlib
import functools
import hashlib
import logging
import os
import re
import stat
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from pathlib import Path

from ..backup_limits import MAX_BACKUP_AGE_SECS, MAX_BACKUPS_PER_FILE
from ..io_utils import (
    CODING_LINE_BYTES,
    UnsupportedEncodingError,
    check_coding_line,
    write_all,
)

logger = logging.getLogger("fastedit.backup")

# B38: how many backups are kept per file. Every write stores a NEW
# timestamped backup and prunes the oldest beyond this depth, so a second
# edit never destroys the first backup and a corrupted edit can be undone
# step by step.
# Issue 49: the value lives in backup_limits, which the help texts import without this module.
_MAX_BACKUPS_PER_FILE = MAX_BACKUPS_PER_FILE

# Stale-temp cleanup: ``_atomic_write`` and ``BackupStore.__setitem__`` create
# hidden ".tmp" siblings (mkstemp) and unlink them on every exception path --
# but a SIGKILL or power cut skips all of those, leaving residue nobody owns.
# The sweep sites (``_atomic_write`` before it creates its own temp, and
# ``BackupStore.__init__`` for the store dir) may only delete files that are
# BOTH exactly fastedit's own mkstemp shape AND at least _TEMP_MIN_AGE_SECS
# old. The age threshold is deliberately conservative: a LIVE concurrent
# fastedit's in-flight temp is seconds old (mkstemp -> write -> fsync ->
# rename is milliseconds), so nothing under it can ever be swept mid-write;
# site A additionally runs inside the per-file edit lock, so no legitimate
# fastedit can hold an in-flight temp for that target anyway -- the threshold
# is what guards against pathological same-shape collisions from OTHER tools.
_TEMP_MIN_AGE_SECS = 60

# tempfile's random segment is EXACTLY 8 characters drawn from
# "abcdefghijklmnopqrstuvwxyz0123456789_" (tempfile._RandomNameSequence
# .characters -- never uppercase, never another length), verified against the
# CPython 3.x implementation. Both matchers below anchor on that with
# fullmatch, so a name counts as fastedit's own temp only on a FULL match: a
# missing/extra/longer random segment, uppercase letters, a different suffix,
# or a non-hidden spelling never matches, and .bak/.meta/.lock files cannot
# match at all.
_TEMP_RANDOM_SEGMENT = r"[a-z0-9_]{8}"
# Bare form: BackupStore's backup temp, tempfile.mkstemp(dir=..., suffix=
# ".tmp") with no prefix -> "<random8>.tmp" in the backups directory.
_BARE_TEMP_RE = re.compile(rf"{_TEMP_RANDOM_SEGMENT}\.tmp")


class ConcurrentModificationError(RuntimeError):
    """B37: the destination changed on disk between the caller's read and
    this write; the write was refused before the destination was touched.

    RuntimeError rather than ValueError/OSError: the content was never bad
    (not a value problem) and nothing failed at the OS level -- this is
    fastedit's own refusal, and callers catch it EXPLICITLY to turn it into
    a clean "re-read and retry" message. Nothing was written; the file on
    disk is exactly as the external writer left it.
    """


def _stale_temp_files(
    directory: Path, prefix: str | None = None,
) -> Iterator[Path]:
    """Yield fastedit's own STALE temp files in *directory* (no recursion).

    A file is yielded only when BOTH hold:

    * its name FULL-matches the hidden mkstemp shape this module creates --
      prefixed form ``.{prefix}.<random8>.tmp`` when *prefix* is given (the
      ``_atomic_write`` temp for a target named *prefix*), bare form
      ``<random8>.tmp`` otherwise (the ``BackupStore.__setitem__`` backup
      temp in the store dir) -- where ``<random8>`` is tempfile's 8-char
      ``[a-z0-9_]`` segment, and
    * it is at least ``_TEMP_MIN_AGE_SECS`` old, so a LIVE run's in-flight
      temp (seconds old) can never match.

    Everything else is skipped by construction: directories and symlinks
    (lstat semantics -- nothing is ever followed), vanished entries,
    near-miss names (never delete on a partial match), and young temps.
    Never recurses and never yields a path outside *directory*.
    """
    now = time.time()
    if prefix is None:
        matcher: re.Pattern[str] = _BARE_TEMP_RE
    else:
        matcher = re.compile(
            rf"\.{re.escape(prefix)}\.{_TEMP_RANDOM_SEGMENT}\.tmp",
        )
    try:
        with os.scandir(directory) as scan:
            entries = list(scan)
    except OSError as e:
        logger.info("Temp sweep: cannot list %s: %s", directory, e)
        return
    for entry in entries:
        # The name first: one stat per entry on every write made a rollback of
        # 1,000 files in one folder call stat a million times (issue #110).
        if matcher.fullmatch(entry.name) is None:
            continue
        try:
            # lstat semantics: a symlink to a regular file is still a
            # symlink here and is skipped, never followed.
            st = entry.stat(follow_symlinks=False)
        except OSError:
            continue  # vanished mid-sweep: a concurrent fastedit got it
        if not stat.S_ISREG(st.st_mode):
            continue
        if now - st.st_mtime < _TEMP_MIN_AGE_SECS:
            continue  # seconds old: possibly a live run's in-flight temp
        yield Path(entry.path)


def _sweep_stale_temps(directory: Path, prefix: str | None = None) -> None:
    """Remove every stale fastedit temp :func:`_stale_temp_files` yields in
    *directory*, logging the sweep (count + names).

    The summary's level follows the SITE. The prefixed form (``_atomic_write``
    sweeping next to a real target) deletes files in a directory the USER
    owns, so it logs at WARNING -- the first level a CLI run with no logging
    configuration emits (``logging.lastResort``), keeping the deletion visible
    exactly where it matters most. The bare form (``BackupStore.__init__``
    sweeping its own store dir) is internal housekeeping in a fastedit-owned
    directory and stays at INFO.

    Best-effort by contract: an unlink failure (permissions, a concurrent
    removal) is logged and swallowed -- a cleanup sweep must never be the
    thing that fails an otherwise good write.
    """
    # The level is DERIVED from the site, not passed in: prefix is None
    # exactly when the sweep is the store dir's own housekeeping (the bare
    # mkstemp shape only ever occurs there), so the level cannot drift from
    # what is actually being swept.
    level = logging.INFO if prefix is None else logging.WARNING
    removed: list[str] = []
    for path in _stale_temp_files(directory, prefix=prefix):
        try:
            path.unlink()
        except FileNotFoundError:
            continue  # a concurrent fastedit removed it first
        except OSError as e:
            logger.info("Temp sweep: could not remove %s: %s", path, e)
            continue
        removed.append(path.name)
    if removed:
        logger.log(
            level,
            "Swept %d stale temp file(s) left by crashed run(s) in %s: %s",
            len(removed), directory, ", ".join(sorted(removed)),
        )


class BackupStore:
    """Disk-backed N-deep undo store (B38: ``_MAX_BACKUPS_PER_FILE`` per file).

    Survives server restarts and Escape cancels. Backups live in
    ~/.fastedit/backups/ named ``<sha256-16>-<timestamp>.bak``: a hash of the
    original path plus a nanosecond timestamp, so consecutive edits stack
    instead of overwriting each other (the old 1-deep store reused a single
    name per file and a second edit destroyed the first backup). One
    ``<sha256-16>.meta`` file per ORIGINAL path records that path for
    display; one meta per file (not per backup) is enough because the hash
    is stable per original path -- per-backup metas would duplicate the same
    string N times and need extra bookkeeping to stay in sync with pruning.

    Backups store RAW BYTES (B22): there is no decode or encode anywhere in
    the store, so any file's backup -- latin-1, BOM'd, whatever -- round-trips
    byte-exact. On startup, backups older than 24h are pruned; on every
    write, only the newest ``_MAX_BACKUPS_PER_FILE`` per file are kept. The
    number of steps dropped by the cap (issue 33) AND by the expiry, while
    newer backups of the file survive (issue 49), is counted in
    ``<sha256-16>.pruned``, so undo can say the history ran out and diff can
    say its view is incomplete. The record is
    advisory and must never block an edit or an undo: a record that cannot be
    read, parsed or written is logged and counted as 0, and the next time a
    backup is dropped the record is written again.
    """

    _MAX_AGE_SECS = MAX_BACKUP_AGE_SECS  # 24 hours; the value lives in backup_limits (issue 49)

    def __init__(self):
        override = os.environ.get("FASTEDIT_BACKUP_DIR")
        if override:
            path = Path(override).expanduser()
            if not path.is_absolute():
                raise ValueError(
                    "FASTEDIT_BACKUP_DIR must be an absolute path "
                    f"(a leading ~ is expanded); got: {override!r}"
                )
            self._dir = path
        else:
            self._dir = Path.home() / ".fastedit" / "backups"
        self._dir.mkdir(parents=True, exist_ok=True)
        # Sweep site B: crashed __setitem__ temps (bare "<random8>.tmp") have
        # no exception path left to clean them up. The store dir is
        # fastedit-owned and a live backup write from another process takes
        # milliseconds, so anything in the bare shape older than the
        # threshold is SIGKILL residue.
        _sweep_stale_temps(self._dir)
        self._prune_old()

    def _hash(self, file_path: str) -> str:
        """Stable hash prefix from the RESOLVED file path.

        Issue 41: the key is ``os.path.realpath`` of the path, never the
        string a caller typed. Keyed by the raw string, ``fastedit edit
        /abs/a.md`` and ``fastedit diff a.md`` run from that folder named two
        different histories, so diff and undo reported "No backup recorded"
        for a file that had just been edited, and two different files typed
        as the same relative name shared one history, so ``undo`` restored
        the other file's bytes. Every store, lookup, peek, pop, meta and
        prune path derives its key here, so resolving once covers them all.

        The FULL path is resolved, file symlinks included, because edits
        write THROUGH a symlink to its target (issue 42, ``_atomic_write``):
        a link and its target are one file, so they share one history. It is
        the same key ``file_lock.lock_file_for`` uses, so the backup store
        and the edit lock agree on what "the same file" is.

        ``surrogateescape`` mirrors ``file_lock.lock_file_for``: a POSIX
        filename that is not valid UTF-8 arrives as a str carrying
        surrogates, and the old strict ``encode()`` raised
        UnicodeEncodeError mid-write (the backup could never be stored).
        It is identical to the strict encoding for every valid-UTF-8 path.
        """
        resolved = os.path.realpath(os.fspath(file_path))
        return hashlib.sha256(
            resolved.encode("utf-8", "surrogateescape"),
        ).hexdigest()[:16]

    def _key_paths(self, file_path: str) -> list[Path]:
        """All backup files for *file_path*, NEWEST first. Timestamps are
        zero-padded to a fixed width, so lexicographic order is numeric."""
        prefix = self._hash(file_path)
        return sorted(
            self._dir.glob(f"{prefix}-*.bak"),
            key=lambda p: p.name,
            reverse=True,
        )

    def _meta_path(self, file_path: str) -> Path:
        return self._dir / f"{self._hash(file_path)}.meta"

    def _pruned_path(self, file_path: str) -> Path:
        # Issues 33, 49: the count of undo steps the per-file cap or the expiry dropped.
        return self._dir / f"{self._hash(file_path)}.pruned"

    def pruned_steps(self, file_path: str) -> int:
        """Undo steps of *file_path* dropped from its history (issues 33, 49).

        Counts the steps the per-file cap pruned AND the steps that expired
        with the 24 h prune while newer backups survived. 0 when none were,
        when every backup expired (a fresh start), or when the record aged out
        with the 24 h prune: the count is a lower bound once an older record
        aged out.
        Undo reads it to tell "history exhausted at the cap" from "never
        edited", which an empty backup list alone cannot; diff reads it to
        say its view of the history is incomplete. The record describes
        the undo history, not the file, so a later edit does not reset it.
        """
        return self._read_pruned_record(self._pruned_path(file_path))

    def _read_pruned_record(self, record: Path) -> int:
        """The count in the ``<hash>.pruned`` file *record*; 0 when it is absent or damaged."""
        try:
            text = record.read_text(encoding="ascii", errors="replace")
        except FileNotFoundError:
            return 0
        except OSError as e:
            logger.warning("ignoring an unreadable undo-history record %s (%s)", record, e)
            return 0
        # Issue 33: the record only feeds an undo message, so it is advisory: no
        # failure to read or write it may block an edit (_add_pruned reads it
        # on every save past the cap) or an undo (both undo paths read it). A
        # damaged one is logged and read as 0, and the next time a backup is
        # dropped the record is written again with a valid count.
        try:
            count = int(text)
            if count < 0:
                raise ValueError(count)
        except ValueError:
            logger.warning("ignoring a damaged undo-history record %s (%r)", record, text)
            return 0
        return count

    def save_file(self, file_path: str, source_path: str | Path) -> Path:
        """Stream a source file into a durable backup; return its reference."""
        file_path = str(file_path)
        ts = time.time_ns()
        target = self._dir / f"{self._hash(file_path)}-{ts:020d}.bak"
        while target.exists():
            ts += 1
            target = self._dir / f"{self._hash(file_path)}-{ts:020d}.bak"
        fd, tmp = tempfile.mkstemp(dir=self._dir, suffix=".tmp")
        closed = False
        try:
            with open(source_path, "rb") as source:
                while chunk := source.read(65536):
                    write_all(fd, chunk)
            os.fsync(fd)
            closed = True
            os.close(fd)
            os.replace(tmp, target)
            _fsync_directory(self._dir)
        except BaseException:
            if not closed:
                with contextlib.suppress(OSError):
                    os.close(fd)
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise
        _atomic_write(self._meta_path(file_path), file_path.encode("utf-8", "surrogateescape"))
        self._prune_per_file(file_path)
        return target

    def __setitem__(self, file_path: str, data: bytes) -> None:
        """Store *data* as a NEW timestamped backup for *file_path*.

        *data* is RAW BYTES and is stored exactly as given (B22): callers
        pass what they read off disk or hold in memory; the store never
        decodes or encodes. Only the newest ``_MAX_BACKUPS_PER_FILE``
        backups per file are kept (B38).

        Durability (B39, the same contract as ``_atomic_write``): the
        backup content is fsync'd before close, and the store directory is
        fsync'd (best-effort) after the rename. Without it a power cut can
        keep the main file's fsync'd new content while losing the
        just-written backup -- that edit would have no undo step, since
        ``fastedit undo`` restores from backups, not from the main file.
        """
        ts = time.time_ns()
        target = self._dir / f"{self._hash(file_path)}-{ts:020d}.bak"
        while target.exists():
            # Same-nanosecond collision (clock adjustment, two processes):
            # bump the timestamp instead of silently overwriting an existing
            # backup -- that overwrite was the B38 failure mode.
            ts += 1
            target = self._dir / f"{self._hash(file_path)}-{ts:020d}.bak"
        fd, tmp = tempfile.mkstemp(dir=self._dir, suffix=".tmp")
        closed = False
        try:
            write_all(fd, data)
            # B39: fsync the content BEFORE close/replace -- the rename
            # alone does not make the bytes durable.
            os.fsync(fd)
            closed = True
            os.close(fd)
            os.replace(tmp, target)  # atomic on POSIX
            _fsync_directory(self._dir)  # B39: durable rename (best-effort)
        except BaseException:
            if not closed:
                with contextlib.suppress(OSError):
                    os.close(fd)
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise
        # Metadata (original path) so undo/diff can display it. Funneled
        # through _atomic_write (B39) so the meta is fsync'd too: same
        # content as the old ``write_text(file_path, encoding="utf-8")``,
        # plus a temp+replace write so a crash cannot leave a half-written
        # meta. Written as PRE-ENCODED bytes with surrogateescape (the
        # _hash convention): a non-UTF-8 path must not fail the edit AFTER
        # its backup has already been stored.
        _atomic_write(
            self._meta_path(file_path),
            file_path.encode("utf-8", "surrogateescape"),
        )
        self._prune_per_file(file_path)

    def __contains__(self, file_path: str) -> bool:
        return bool(self._key_paths(file_path))

    def peek(self, file_path: str) -> bytes:
        """Return the NEWEST backup for *file_path* WITHOUT removing it.

        Used by the diff commands, which must look at the last backup
        without consuming the undo history. Raises KeyError when no backup
        exists.
        """
        paths = self._key_paths(file_path)
        if not paths:
            raise KeyError(file_path)
        return paths[0].read_bytes()

    def oldest(self, file_path: str) -> bytes:
        """Return the OLDEST backup for *file_path* WITHOUT removing it.

        The diff commands diff against this base (issue #8): peek's
        NEWEST backup is the LAST edit's pre-state, so a line an EARLIER
        edit had dropped was identical on both sides of that base and
        vanished from the rendered diff as soon as any later edit landed
        — `fastedit diff` showed only the newest intended hunk. The
        oldest surviving backup is the pre-state of the whole still-
        undoable change set, so every change in the undo history is
        surfaced (undo pops walk the same chain one step at a time).
        Raises KeyError when no backup exists.
        """
        paths = self._key_paths(file_path)
        if not paths:
            raise KeyError(file_path)
        return paths[-1].read_bytes()

    def pop(self, file_path: str) -> bytes:
        """Return and remove the NEWEST backup for *file_path* (undo
        semantics: one pop = one step back), as the RAW BYTES stored (B22).

        Raises KeyError when no backup exists.
        """
        paths = self._key_paths(file_path)
        if not paths:
            raise KeyError(file_path)
        newest = paths[0]
        data = newest.read_bytes()
        newest.unlink()
        if len(paths) == 1:
            # Last backup consumed: the file has no undo history left, so
            # its meta goes too (matching __contains__ going False). The
            # pruned-steps record stays: it is how undo tells an exhausted
            # history from a file never edited (issue 33).
            self._meta_path(file_path).unlink(missing_ok=True)
        return data

    def _prune_per_file(self, file_path: str) -> None:
        """Keep only the newest _MAX_BACKUPS_PER_FILE backups (B38).

        Issue 33: every backup dropped here is an undo step lost for good, so
        the count is added to ``<hash>.pruned``. Without that trace an undo
        past the cap said "no undo history" -- the message for a file never
        edited -- while the file still held the earlier edits.
        """
        dropped = 0
        for stale in self._key_paths(file_path)[_MAX_BACKUPS_PER_FILE:]:
            with contextlib.suppress(OSError):
                stale.unlink()
                dropped += 1
        if dropped:
            self._add_pruned(self._hash(file_path), dropped)

    def _add_pruned(self, file_hash: str, dropped: int) -> None:
        """Add *dropped* lost undo steps to the file's ``<hash>.pruned`` record.

        Shared by the cap (``_prune_per_file``) and the expiry (``_prune_old``,
        issue 49): one record, one count of every step lost from the history.
        The record is advisory (see pruned_steps): a failed write is logged and
        never raised, so the save or the store start that triggered it succeeds.
        The read-modify-write is unlocked: two stores opening at once can lose
        an increment; acceptable because the record is advisory.
        """
        record = self._dir / f"{file_hash}.pruned"
        try:
            _atomic_write(
                record,
                str(self._read_pruned_record(record) + dropped).encode("ascii"),
            )
        except OSError as e:
            logger.warning("could not record pruned undo steps in %s (%s)", record, e)

    def _prune_old(self) -> None:
        """Delete backups and pruned-steps records older than _MAX_AGE_SECS,
        and each affected file's meta and pruned record once its last backup
        is gone.

        Issue 49: every backup that expires while newer ones of the same file
        survive is an undo step lost for good, so the count is added to the
        file's ``<hash>.pruned`` record, exactly as ``_prune_per_file`` does
        for the cap. Without it a diff against the oldest SURVIVING backup
        silently omitted the expired edits while the help promised a note.
        When NO backup of a file survives, its whole history expired: a fresh
        start, so the record goes with the meta and nothing is recorded.
        """
        now = time.time()
        pruned = 0
        expired_per_hash: dict[str, int] = {}
        for p in self._dir.glob("*.bak"):
            try:
                if now - p.stat().st_mtime > self._MAX_AGE_SECS:
                    p.unlink()
                    # Backup names are "<hash>-<timestamp>.bak": the hash
                    # prefix groups a file's backups for meta cleanup and for
                    # the per-file expiry count.
                    h = p.name.split("-")[0]
                    expired_per_hash[h] = expired_per_hash.get(h, 0) + 1
                    pruned += 1
            except FileNotFoundError:
                # A concurrent fastedit run or parallel test already removed
                # this .bak between our glob() listing and stat()/unlink().
                continue
        # Issue 33: a pruned-steps record ages out like the backups it counts.
        # This runs BEFORE the expiry counts are added below (issue 49): an
        # expired record must not be revived by adding to its stale count.
        for record in self._dir.glob("*.pruned"):
            try:
                if now - record.stat().st_mtime > self._MAX_AGE_SECS:
                    record.unlink()
            except FileNotFoundError:
                continue
            except OSError as e:
                # Advisory record (see pruned_steps): opening the store must not fail.
                logger.warning("could not remove a stale undo-history record %s (%s)", record, e)
        for h, expired in expired_per_hash.items():
            if any(self._dir.glob(f"{h}-*.bak")):
                # Newer backups survive: the expired steps are a hole in the
                # history, so record them.
                self._add_pruned(h, expired)
            else:
                # Nothing survives: the whole history expired, which is a fresh
                # start (a file edited yesterday and once today must not report
                # yesterday's lost edits). The meta AND the pruned record go.
                (self._dir / f"{h}.meta").unlink(missing_ok=True)
                (self._dir / f"{h}.pruned").unlink(missing_ok=True)
        if pruned:
            logger.info("Pruned %d stale backup(s) older than 24h", pruned)


def undo_history_exhausted_message(file_path: str, pruned: int) -> str:
    """The error an undo prints when *file_path* has no backup left (issue 33).

    It names both limits when steps were pruned (the per-file cap and the
    24-hour expiry both feed the count), so a caller undoing in a loop learns
    the file was NOT restored to its original. A file that was never edited,
    or whose record aged out, keeps the plain message.
    """
    if pruned:
        hours = MAX_BACKUP_AGE_SECS // 3600
        return (
            f"Error: undo history for {file_path} is exhausted. fastedit keeps "
            f"the newest {MAX_BACKUPS_PER_FILE} backups of a file, for {hours} "
            f"hours; {pruned} earlier edit(s) are no longer in the undo history "
            f"and can no longer be reverted."
        )
    return f"Error: no undo history for {file_path}. Nothing to revert."


def last_undo_step_warning(file_path: str, pruned: int) -> str:
    """The note after an undo that consumed the last surviving backup (issue 33)."""
    hours = MAX_BACKUP_AGE_SECS // 3600
    return (
        f"Warning: that was the last available undo step for {file_path}; "
        f"{pruned} earlier edit(s) are no longer in the undo history (fastedit "
        f"keeps the newest {MAX_BACKUPS_PER_FILE} backups of a file, for "
        f"{hours} hours) and cannot be reverted."
    )


def diff_history_notice(backups: BackupStore, file_path: str) -> str | None:
    """The note under a ``diff --base all`` that cannot show every edit (issue 49).

    ``--base all`` diffs against the oldest SURVIVING backup, and the store
    keeps only the newest ``MAX_BACKUPS_PER_FILE`` backups of a file for
    ``MAX_BACKUP_AGE_SECS``. Without this note a diff silently omitted the
    edits the cap or the expiry had dropped. None when nothing was dropped.
    """
    pruned = backups.pruned_steps(file_path)
    if not pruned:
        return None
    hours = MAX_BACKUP_AGE_SECS // 3600
    return (
        f"note: {pruned} earlier edit(s) of {file_path} are no longer in the "
        f"undo history (fastedit keeps the newest {MAX_BACKUPS_PER_FILE} "
        f"backups of a file, for {hours} hours), so this diff does not show them."
    )


def diff_without_history_message(backups: BackupStore, file_path: str) -> str | None:
    """The answer of a diff when *file_path* has no backup left but edits were dropped (issue 49).

    Without it the diff said "No prior edit recorded" for a file whose backups
    had aged out, been dropped by the cap, or been consumed by undos. The text
    does not claim why none is left. None when no steps were dropped, so the
    caller keeps its plain "no prior edit" answer.
    """
    pruned = backups.pruned_steps(file_path)
    if not pruned:
        return None
    hours = MAX_BACKUP_AGE_SECS // 3600
    return (
        f"No backup left for {file_path} to diff against; {pruned} earlier "
        f"edit(s) of it are no longer in the undo history (fastedit keeps the "
        f"newest {MAX_BACKUPS_PER_FILE} backups of a file, for {hours} hours)."
    )


def _refuse_if_changed_on_disk(
    path: Path, expected_stat: os.stat_result | None,
) -> None:
    """B37: raise when *path* no longer matches the stat captured at read
    time. Called immediately before ``os.replace`` -- the narrowest window
    available without kernel-level locking. Size or ``st_mtime_ns`` differing
    means something else wrote the file in the read-to-write window; the
    documented residual TOCTOU is a same-size write landing between this
    stat and the rename itself."""
    if expected_stat is None:
        return
    try:
        current = os.stat(path)
    except FileNotFoundError as e:
        raise ConcurrentModificationError(
            f"{path}: file changed on disk since it was read (it no longer "
            f"exists); re-read and retry. Nothing was written."
        ) from e
    if (current.st_size, current.st_mtime_ns) != (
        expected_stat.st_size, expected_stat.st_mtime_ns,
    ):
        raise ConcurrentModificationError(
            f"{path}: file changed on disk since it was read (size or mtime "
            f"differ); re-read and retry. Nothing was written."
        )


def _fsync_directory(directory: Path) -> None:
    """Best-effort directory fsync after ``os.replace`` (B39): makes the
    rename itself durable, not just the file content. Some filesystems
    refuse directory fsync and Windows cannot open one this way, so any
    OSError is swallowed -- the content is already fsync'd; this only
    hardens the rename."""
    try:
        # ubs:ignore -- raw directory fd for fsync, closed in the finally below; no text encoding applies
        dfd = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(dfd)
    except OSError:
        pass
    finally:
        os.close(dfd)


def _resolve_write_target(path: str | Path) -> Path:
    """The file a write to *path* must change: a symlink's target, never the link.

    Issue 42: a temp file renamed over *path* replaces the directory entry
    *path* names, so renaming onto a symlink turned the link into a regular
    file and left its target unedited -- the file was silently forked. Every
    writer that renames over a user path resolves it here first, so the
    backup, the temp, the kept mode, the stat guard and the rename all act on
    the file the link points to. For a path that is not a symlink this is the
    same file under its canonical spelling.

    When *path* itself is a symlink a note goes to stderr, so the user sees
    that a file under another name changed. It is a print, not a log call:
    the CLI configures no logging, so a logger message would never be shown.
    """
    target = Path(os.path.realpath(path))
    if os.path.islink(path):
        print(f"note: {path} is a symlink; writing its target {target}", file=sys.stderr)
    return target


def _first_bytes(path: Path) -> bytes | None:
    """What a coding line can be in. None when there is no such file yet."""
    try:
        with open(path, "rb") as file:
            return file.read(CODING_LINE_BYTES)
    except FileNotFoundError:
        return None


# The files that this command or MCP call wrote as text, because their grammar is not installed. None: nobody asks.
_written_unchecked: ContextVar[list[str] | None] = ContextVar("written_unchecked", default=None)


@contextlib.contextmanager
def noting_unchecked_writes() -> Iterator[Callable[[], str]]:
    """Gives a function for the note about files that were written without a syntax check; "" when there are none (issue #198)."""
    files: list[str] = []

    def note() -> str:
        return (
            f"note: the syntax of {', '.join(dict.fromkeys(files))} was not checked, because the grammar for this type of file is "
            "not installed. It is in the extra `all-grammars` of fastedit, which scripts/install-fork.sh installs."
        ) if files else ""

    token = _written_unchecked.set(files)
    try:
        yield note
    finally:
        _written_unchecked.reset(token)


def says_what_is_unchecked(tool):
    """For an MCP tool that writes: the note about unchecked files stands below its answer."""
    @functools.wraps(tool)
    async def answer(*args, **kwargs) -> str:
        with noting_unchecked_writes() as unchecked:
            said = await tool(*args, **kwargs)
            note = unchecked()
        return f"{said}\n{note}" if note else said

    return answer


def note_if_unchecked(path: Path) -> None:
    """Called for each file that an edit wrote."""
    files = _written_unchecked.get()
    if files is None:
        return
    # Here, because it loads the parser, which not every command needs.
    from ..data_gen.ast_analyzer import lacks_its_grammar

    if lacks_its_grammar(path):
        files.append(str(path))


def encoded_for(path: Path, content: str, encoding: str) -> bytes:
    """The bytes that *content* is written as into *path*. Raises UnsupportedEncodingError when it cannot be written.

    A command that writes several files asks for all of them before it writes the first one (issue #218).
    """
    if encoding.endswith("-sig") and content.startswith("\ufeff"):
        content = content[1:]  # the codec adds the BOM; don't double it
    try:
        data = content.encode(encoding)
    except UnicodeEncodeError as e:
        raise UnsupportedEncodingError(
            f"{path}: content cannot be encoded with {encoding!r} ({e}); "
            f"the file was not modified."
        ) from e
    check_coding_line(path, _first_bytes(path), data, encoding)
    return data


def _atomic_write(
    path: Path,
    content: str | bytes,
    backups=None,
    encoding: str = "utf-8",
    expected_stat: os.stat_result | None = None,
) -> None:
    """Write content to a file atomically via temp file + rename.

    Prevents corrupt files if the process is interrupted mid-write.

    If *backups* is provided and the file already exists, the current file's
    RAW BYTES are stored as a NEW timestamped backup before overwriting
    (B22: no decode anywhere in the backup path, so a latin-1 file's backup
    is byte-exact regardless of codec; B38: consecutive edits stack instead
    of overwriting each other). This enables N-deep undo via ``fast_undo`` /
    ``fastedit undo``. Backups persist to disk (~/.fastedit/backups/).

    *content* may be str (every caller except duplicate/undo) or bytes (used
    by ``fastedit duplicate`` for a byte-for-byte copy that never decodes
    the source, and by undo, which restores the stored raw backup bytes
    verbatim). str content is encoded with *encoding* (B23) -- the SAME
    codec that decoded the file, passed down by every edit verb from its
    ``read_source`` call, so untouched bytes round-trip exactly. The default
    remains "utf-8" for callers that have no read-time codec. bytes content
    is written as-is: no BOM restore, no re-encoding.

    A UTF-8 BOM is a file-level marker, not line content: every write verb
    funnels its final write through here, so restoring a BOM the on-disk
    file already had -- when *content* is str and did not already keep
    it -- is done once, here, rather than in every caller. This matters
    because a merge/replace/delete/move touching the symbol at the very
    top of the file naturally rewrites line 1 as ordinary text and has no
    reason to know a BOM was riding on it; str content is the only case
    this applies to (bytes content is never touched).
    A "-sig" *encoding* supplies its own BOM at encode time; a leading
    U+FEFF still present in the text would encode as a SECOND BOM, so it
    is stripped first (the codec restores the marker).

    *expected_stat* (B37 lost-update guard) is the ``os.stat_result``
    captured from the SAME open the caller read the file through -- see
    ``io_utils.read_source(..., return_stat=True)``. When provided, the
    destination is re-stat'ed immediately BEFORE ``os.replace``: if its size
    or ``st_mtime_ns`` no longer match -- something else wrote the file in
    the read-to-write window -- the write is refused with
    ``ConcurrentModificationError`` and the destination is untouched. A
    destination that no longer exists is a concurrent modification too
    (this write would otherwise resurrect it). ``None`` (the default) skips
    the guard, preserving the behavior for callers with no read-time stat
    (new files, undo).

    Before creating its own temp, crashed-run residue for THIS target --
    ``.{path.name}.<random8>.tmp`` files at least ``_TEMP_MIN_AGE_SECS`` old
    in the destination's directory -- is swept (best-effort, logged; see
    :func:`_sweep_stale_temps`). A SIGKILL bypasses every exception-path
    unlink, so this is the only cleanup those temps ever get.

    Permission mode (issue #11): an EXISTING destination keeps its current
    permission mode -- the executable bit and group/other read bits survive
    a rewrite instead of being silently dropped by os.replace keeping
    mkstemp's private 0o600 temp mode. A NEW destination gets the standard
    creat default, ``0o666 & ~umask``.

    Raises:
        UnsupportedEncodingError: str content that *encoding* cannot
            represent. Raised BEFORE any temp file is created and before
            anything is written; the file on disk is untouched.
        ConcurrentModificationError: *expected_stat* was provided and the
            destination changed on disk since it was captured. The temp
            file is cleaned up; the destination is untouched.
    """
    # Issue 42: write THROUGH a symlink, never over it (see
    # _resolve_write_target); every step below then acts on the target.
    path = _resolve_write_target(path)
    if isinstance(content, bytes):
        data = content
    else:
        data = encoded_for(path, content, encoding)
    # Only now: a refused text must not take a place in the undo history.
    if backups is not None and path.exists():
        # B22: raw bytes -- the store never decodes, so the backup is
        # exactly what is on disk, whatever the codec.
        backups[str(path)] = path.read_bytes()
    # Sweep site A: remove crashed-run residue for THIS target before
    # creating our own temp. Every call site holds the per-file edit lock,
    # so no legitimate concurrent fastedit can have an in-flight temp for
    # this target here; the matcher's exact shape plus _TEMP_MIN_AGE_SECS
    # keep any other tool's same-shape file safe regardless.
    _sweep_stale_temps(path.parent, prefix=path.name)
    fd, tmp = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp",
    )
    closed = False
    try:
        if not isinstance(content, bytes) and path.exists():
            try:
                had_bom = path.read_bytes()[:3] == b"\xef\xbb\xbf"
            except OSError:
                had_bom = False
            if had_bom and not data.startswith(b"\xef\xbb\xbf"):
                data = b"\xef\xbb\xbf" + data
        write_all(fd, data)
        # B39: the content must survive a power cut, not just the rename.
        os.fsync(fd)
        closed = True
        os.close(fd)
        # B37: checked here, immediately before the rename, so the
        # read-to-write window is closed as tightly as userspace allows.
        _refuse_if_changed_on_disk(path, expected_stat)
        # Issue #11: mkstemp creates the temp with 0o600 and os.replace
        # keeps the TEMP's mode, so every rewrite used to silently drop the
        # target's executable bit and group/other read bits (0755 -> 0600,
        # 0644 -> 0600). Give the temp the mode the TARGET must end up
        # with, chmod'ed before the rename so mode and content land
        # together:
        #   * target exists  -> its own current mode (chmod before replace,
        #     so the rename lands the mode atomically with the content);
        #   * target missing -> the standard creat default, 0o666 & ~umask,
        #     exactly what `cat >`, `tee` or an editor would produce --
        #     never mkstemp's private 0o600.
        # The umask read is the portable os.umask(0)+restore dance; the
        # window where the process umask reads 0 is microseconds and every
        # caller of _atomic_write holds the per-file edit lock.
        try:
            target_mode = stat.S_IMODE(os.stat(path).st_mode)
        except OSError:
            # ubs:ignore -- reads the process umask (0, restored on the next line); pre-existing, the 0 window is microseconds
            mask = os.umask(0)
            os.umask(mask)
            target_mode = 0o666 & ~mask
        try:
            os.chmod(tmp, target_mode)
        except OSError as e:
            # Best-effort on platforms where chmod cannot express the mode:
            # the content write itself must never fail because of it.
            logger.warning(
                "Could not set mode %#o on temp for %s: %s", target_mode, path, e,
            )
        os.replace(tmp, path)  # atomic on POSIX
        _fsync_directory(path.parent)  # B39: durable rename (best-effort)
        if isinstance(content, str):  # bytes are a copy or an undo, no edit
            note_if_unchecked(path)
    except BaseException:
        if not closed:
            os.close(fd)
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
