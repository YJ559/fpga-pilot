# brain/source_tracker.py
# SourceTracker — tracks source file hashes and reverse dependencies.
# Detects STALE runs when source files change.

import hashlib
import os


class SourceTracker:
    """
    Tracks file → run and run → file mappings with hash snapshots.

    Bidirectional mapping:
      _run_snapshots: run_name → {filepath: md5hash}
      _file_to_runs:  filepath → {run_name, ...}

    Usage:
      st = SourceTracker()
      st.on_file_added("led.v", "sources_1")  → marks affected runs STALE
      st.snapshot_run("synth_1", ["led.v", "led.xdc"])  → build reverse map
      st.check_stale("synth_1")  → True if any file hash changed
      st.mark_stale_by_file("led.v")  → mark all runs using this file as STALE
    """

    def __init__(self):
        self._run_snapshots: dict[str, dict[str, str]] = {}
        self._file_to_runs: dict[str, set[str]] = {}

    # ------------------------------------------------------------------
    # File → Run reverse mapping
    # ------------------------------------------------------------------

    def on_file_added(self, filepath: str, fileset: str = "sources_1") -> set[str]:
        """
        Called after add_source/add_constraint.
        Returns the set of runs that are affected by this file addition.
        """
        _ = fileset  # reserved for future use (per-fileset tracking)
        affected = self._file_to_runs.get(filepath, set())
        return affected

    def get_affected_runs(self, filepath: str) -> set[str]:
        """
        Which runs would be affected by a change to this file?

        Returns:
            Set of run names that include this file in their snapshot.
        """
        return self._file_to_runs.get(filepath, set())

    # ------------------------------------------------------------------
    # Run → File snapshot
    # ------------------------------------------------------------------

    def snapshot_run(self, run_name: str, files: list[str]):
        """
        Record a hash snapshot for the given run and build the reverse mapping.

        Args:
            run_name: e.g. "synth_1", "impl_1"
            files: list of file paths included in this run.
        """
        snapshot = {}
        for f in files:
            h = self._hash_file(f)
            if h is not None:
                snapshot[f] = h

        self._run_snapshots[run_name] = snapshot

        # Build reverse mapping: file → runs
        for f in files:
            self._file_to_runs.setdefault(f, set()).add(run_name)

    def remove_run(self, run_name: str):
        """
        Remove a run from tracking (e.g., after reset).
        """
        self._run_snapshots.pop(run_name, None)

        # Clean up reverse mapping
        for f, runs in list(self._file_to_runs.items()):
            runs.discard(run_name)
            if not runs:
                del self._file_to_runs[f]

    # ------------------------------------------------------------------
    # Staleness detection
    # ------------------------------------------------------------------

    def check_stale(self, run_name: str) -> bool:
        """
        Check whether a run is STALE by recomputing file hashes
        and comparing against the stored snapshot.

        Returns:
            True if any tracked file's hash has changed since the snapshot.
        """
        snapshot = self._run_snapshots.get(run_name)
        if snapshot is None:
            # No snapshot → can't determine staleness
            return False

        for filepath, old_hash in snapshot.items():
            new_hash = self._hash_file(filepath)
            if new_hash is None or new_hash != old_hash:
                return True

        return False

    def mark_stale_by_file(self, filepath: str) -> set[str]:
        """
        Find all runs that depend on the given file and mark them STALE.

        Returns:
            Set of run names marked as stale.
        """
        affected = self._file_to_runs.get(filepath, set())
        return affected

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _hash_file(filepath: str) -> str | None:
        """
        Compute MD5 hash of a file.

        Returns:
            Hex digest string, or None if the file doesn't exist or can't be read.
        """
        if not os.path.isfile(filepath):
            return None

        try:
            h = hashlib.md5()
            with open(filepath, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
            return h.hexdigest()
        except OSError:
            return None
