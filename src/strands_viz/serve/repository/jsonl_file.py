import os
from pathlib import Path

BLOCK_SIZE = 64 * 1024


class JsonlFile:
    """Raw access to the lines of one JSONL file that may still be written to.

    A line counts only once it ends with a newline: the line being written is never returned.

    Args:
        path: The file.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def first_line(self) -> bytes:
        """The first complete line, without its newline. Empty if there is none yet."""
        with open(self.path, "rb") as f:
            line = f.readline()
        return line[:-1] if line.endswith(b"\n") else b""

    def last_line(self) -> bytes:
        """The last complete line, without its newline, however long. Empty if there is none yet.

        Reads backwards in blocks, so the cost does not grow with the size of the file.
        """
        with open(self.path, "rb") as f:
            position = f.seek(0, os.SEEK_END)
            data = b""
            while position > 0:
                step = min(BLOCK_SIZE, position)
                position -= step
                f.seek(position)
                data = f.read(step) + data
                end = data.rfind(b"\n")
                if end == -1:
                    continue
                start = data.rfind(b"\n", 0, end) + 1
                if start > 0 or position == 0:
                    return data[start:end]
        return b""

    def read_from(self, offset: int) -> bytes:
        """Everything from byte `offset` to the end of the file, including a line still being written."""
        with open(self.path, "rb") as f:
            f.seek(offset)
            return f.read()
