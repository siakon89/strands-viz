from pydantic import BaseModel, ConfigDict


class ServeSettings(BaseModel):
    """How the services judge and follow runs. All times are in seconds.

    Attributes:
        stale_after: How long an unfinished run's file may go without being written to before the
            run is `incomplete` (in the list) or its stream ends as `stale`.
        keepalive_s: How long a stream may be silent before it signals that it is alive, so that a
            proxy does not cut the idle connection.
        poll_s: How long a stream waits between looks at a run that is still being written.
    """

    model_config = ConfigDict(extra="forbid")

    stale_after: float = 300.0
    keepalive_s: float = 15.0
    poll_s: float = 0.2
