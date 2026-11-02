from pydantic import BaseModel, ConfigDict


class Health(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    runs_dir: str  # the folder the server reads run files from, as an absolute path


class ErrorResponse(BaseModel):
    """The body of an error the API raises itself (a run that is missing or has an invalid line)."""

    model_config = ConfigDict(extra="forbid")

    detail: str
