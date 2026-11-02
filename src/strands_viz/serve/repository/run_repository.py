from typing import Protocol

from ..models.events import RunEvent


class RunCursor(Protocol):
    """The events of a run written since the last poll."""

    def poll(self) -> list[RunEvent]:
        """The complete events written since the last poll, in order. Empty when there are none.

        Raises:
            CorruptRunError: The next event is not valid; the valid ones before it are returned first.
        """
        ...


class RunRepository(Protocol):
    """Where the services get the runs from. It retrieves data and applies no rules to it.

    Every method that takes a `run_id` raises `RunNotFoundError` when there is no such run.
    Retrieving an event raises `CorruptRunError` when it is not valid.

    Attributes:
        location: Where the runs are read from, for humans.
    """

    location: str

    def run_ids(self) -> list[str]:
        """The ids of the runs that exist."""
        ...

    def first_event(self, run_id: str) -> RunEvent | None:
        """The first event of the run, or None when nothing has been written to it yet."""
        ...

    def last_event(self, run_id: str) -> RunEvent | None:
        """The last complete event of the run, or None when nothing has been written to it yet."""
        ...

    def events(self, run_id: str) -> list[RunEvent]:
        """All the complete events of the run, in order."""
        ...

    def modified_at(self, run_id: str) -> float:
        """When the run was last written to, in unix seconds."""
        ...

    def cursor(self, run_id: str) -> RunCursor:
        """A cursor over the run's events, from the first. Raises when called, not when polled."""
        ...
