"""One finding, and the form the Martian benchmark reads it in."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    body: str

    def to_comment(self) -> dict:
        """A review comment as the Martian benchmark's judge reads it: a body, and where it was left."""
        return {"body": self.body, "path": self.path, "line": self.line}


class RunFailed(Exception):
    """A tool did not finish, so its silence says nothing. It is not an empty review.

    A run that returns no findings and a run that never ran look the same in a table of counts and are
    opposite facts, so a driver that cannot tell which it saw raises this and the PR is recorded as
    failed, and left out of the score for that tool rather than scored as a clean review.
    """

    def __init__(self, message: str, log: str = "") -> None:
        super().__init__(message)
        self.log = log
