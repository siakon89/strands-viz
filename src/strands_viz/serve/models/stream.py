from typing import Literal

from pydantic import BaseModel, ConfigDict


class StreamEnd(BaseModel):
    """Why a live stream stopped. The client must not reconnect.

    `finished`: the run ended. `stale`: the run file stopped growing without a `run_finished`.
    `corrupt`: a line is not a valid event; `detail` says which.
    """

    model_config = ConfigDict(extra="forbid")

    reason: Literal["finished", "stale", "corrupt"]
    detail: str | None = None
