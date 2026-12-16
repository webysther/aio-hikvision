"""The errors of hikvision, with the message and the error behind each."""

from __future__ import annotations


class _Error(Exception):
    def __init__(self, message: str = "", original: BaseException | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.original = original

    def __str__(self) -> str:
        """Say the message, then the error behind it."""
        if self.original is None:
            return self.message
        return f'{self.message} Original exception: {type(self.original).__name__}, "{self.original}"'


class MissingParamError(_Error):
    """A device was asked for without its address."""


class HikvisionError(_Error):
    """The device could not be reached, or refused the account."""
