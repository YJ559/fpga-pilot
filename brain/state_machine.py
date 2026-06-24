# brain/state_machine.py
# RunStateMachine — tracks Vivado run states and enforces decision rules.

from enum import Enum


class RunState(Enum):
    UNKNOWN = "unknown"
    NOT_STARTED = "not_started"
    QUEUED = "queued"
    RUNNING = "running"
    BLOCKED = "blocked"
    COMPLETE = "complete"
    ERROR = "error"
    ABORTED = "aborted"
    OUTDATED = "outdated"
    STALE = "stale"


class RunStateMachine:
    """
    State machine for Vivado synthesis/implementation runs.

    Internal states extend Vivado's native STATUS property with
    brain-level states (STALE, UNKNOWN) that Vivado doesn't track.

    State transition rules:
      UNKNOWN     ──[get_run_status]──→ actual state
      NOT_STARTED ──[launch]──→ QUEUED
      QUEUED      ──[poll]───→ RUNNING | BLOCKED
      BLOCKED     ──[poll]───→ QUEUED | ERROR | (timeout→ERROR)
      RUNNING     ──[poll]───→ RUNNING | COMPLETE | ERROR | ABORTED
      COMPLETE    ──[source change]──→ STALE
      COMPLETE    ──[reset]──→ NOT_STARTED
      ERROR       ──[read_log + reset]──→ NOT_STARTED
      ABORTED     ──[reset]──→ NOT_STARTED
      OUTDATED    ──[reset]──→ NOT_STARTED
      STALE       ──[reset]──→ NOT_STARTED
    """

    # Mapping from Vivado STATUS strings to internal RunState
    _VIVADO_STATUS_MAP = {
        "not started": RunState.NOT_STARTED,
        "queued": RunState.QUEUED,
        "running": RunState.RUNNING,
        "route_design": RunState.RUNNING,
        "opt_design": RunState.RUNNING,
        "place_design": RunState.RUNNING,
        "phys_opt_design": RunState.RUNNING,
        "synth_design": RunState.RUNNING,
        "write_bitstream": RunState.RUNNING,
        "complete!": RunState.COMPLETE,
        "complete": RunState.COMPLETE,
        "synth_design complete!": RunState.COMPLETE,
        "route_design complete!": RunState.COMPLETE,
        "error": RunState.ERROR,
        "aborted": RunState.ABORTED,
        "outdated": RunState.OUTDATED,
        "reset": RunState.NOT_STARTED,
    }

    _RUNNING_STATUSES = {
        "running",
        "running synth_design",
        "running route_design",
        "running opt_design",
        "running place_design",
        "running phys_opt_design",
        "running synth_design",
        "running write_bitstream",
        "route_design",
        "opt_design",
        "place_design",
        "phys_opt_design",
        "synth_design",
        "write_bitstream",
        "queued",
    }

    @classmethod
    def parse_vivado_status(cls, status_str: str) -> RunState:
        """
        Parse a Vivado STATUS property string into an internal RunState.

        Args:
            status_str: Raw STATUS string from Vivado (case-insensitive match).

        Returns:
            RunState enum value.
        """
        if not status_str:
            return RunState.UNKNOWN

        key = status_str.strip().lower()
        # Strip trailing dots (Vivado uses "Running synth_design...")
        key = key.rstrip(".")
        # Try exact match first
        if key in cls._VIVADO_STATUS_MAP:
            return cls._VIVADO_STATUS_MAP[key]
        # Try matching "Running <step>" patterns
        if key.startswith("running "):
            return RunState.RUNNING
        return RunState.UNKNOWN

    @classmethod
    def can_launch(cls, state: RunState) -> tuple:
        """
        Check whether a run can be launched from its current state.

        Returns:
            (allowed: bool, reason: str)
        """
        if state == RunState.NOT_STARTED:
            return True, "Ready to launch"
        if state == RunState.UNKNOWN:
            return False, "Run status unknown — query status first"
        if state == RunState.QUEUED:
            return False, "Run is already queued"
        if state == RunState.RUNNING:
            return False, "Run is already running"
        if state == RunState.BLOCKED:
            return False, "Run is blocked — resolve blocking condition first"
        if state == RunState.COMPLETE:
            return False, "Run is complete — reset before re-launching"
        if state == RunState.ERROR:
            return False, "Run has errors — read log, fix, then reset before re-launching"
        if state == RunState.ABORTED:
            return False, "Run was aborted — reset before re-launching"
        if state == RunState.OUTDATED:
            return False, "Run is outdated — reset before re-launching"
        if state == RunState.STALE:
            return False, "Run is stale (source files changed) — reset before re-launching"
        return False, f"Unknown state: {state}"

    @classmethod
    def needs_reset_before_launch(cls, state: RunState) -> bool:
        """
        Check whether the run needs a reset() before it can be launched.

        Returns True for: COMPLETE, ERROR, ABORTED, OUTDATED, STALE.
        """
        return state in {
            RunState.COMPLETE,
            RunState.ERROR,
            RunState.ABORTED,
            RunState.OUTDATED,
            RunState.STALE,
        }

    @classmethod
    def can_report(cls, state: RunState) -> tuple:
        """
        Check whether reports can be generated from this state.

        Reports (utilization, timing) can only be generated for COMPLETE runs.

        Returns:
            (allowed: bool, reason: str)
        """
        if state == RunState.COMPLETE:
            return True, "Run is complete, reports available"
        return False, f"Cannot generate reports — run state is {state.value}"

    @classmethod
    def is_terminal(cls, state: RunState) -> bool:
        """
        Check if state is terminal (not actively executing).
        Terminal states: COMPLETE, ERROR, ABORTED, NOT_STARTED.
        """
        return state in {
            RunState.COMPLETE,
            RunState.ERROR,
            RunState.ABORTED,
            RunState.NOT_STARTED,
        }

    @classmethod
    def is_running_state(cls, state: RunState) -> bool:
        """
        Check if state indicates active execution.
        """
        return state in {RunState.QUEUED, RunState.RUNNING, RunState.BLOCKED}
