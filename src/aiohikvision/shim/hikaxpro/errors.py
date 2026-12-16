"""The errors of hikaxpro."""

from __future__ import annotations


class IncorrectResponseContentError(Exception):
    """The answer to the login was not one. Never raised here: ``HikAxPro.connect`` returns False."""

    def __init__(self) -> None:
        """Say so."""
        super().__init__("Response content is not in expected form.")


class UnexpectedResponseCodeError(Exception):
    """The panel refused what it was asked."""

    def __init__(self, response_code: int, response_text: str) -> None:
        """Say what it answered."""
        super().__init__(
            f"Unexpected response status code {response_code} returned with message {response_text}"
        )
