import functools
import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger("strands_viz")


def safe(fn: Callable[..., None]) -> Callable[..., None]:
    """Make a hook callback unable to break the user's workflow.

    Strands calls our callbacks inside the user's Graph or Swarm run, so an exception raised in one
    would fail that run. The wrapped callback logs any `Exception` with its traceback, at ERROR
    level on the `strands_viz` logger, and returns. The log line names the callback and the Strands
    event, e.g. "strands-viz: VizPlugin.on_node_end failed on AfterNodeCallEvent; this event is not
    recorded". The event it was recording is lost; the run goes on. `KeyboardInterrupt`,
    `SystemExit` and other non-`Exception` errors still propagate.

    Put it under `@hook`: `functools.wraps` keeps the callback's type hints, which `@hook` reads to
    know which Strands event to subscribe to.

        @hook
        @safe
        def on_node_end(self, event: AfterNodeCallEvent) -> None: ...

    Args:
        fn: A callback that returns nothing and takes the Strands event as its last argument.

    Returns:
        The wrapped callback, with the same name, docstring and type hints as `fn`.
    """

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> None:
        try:
            fn(*args, **kwargs)
        except Exception:
            event = type(args[-1]).__name__ if args else "no event"
            logger.exception("strands-viz: %s failed on %s; this event is not recorded", fn.__qualname__, event)

    return wrapper
