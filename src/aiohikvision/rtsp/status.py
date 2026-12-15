"""The status codes an RTSP server answers with (RFC 2326, section 7.1.1), and what each says.

Nothing is raised from them: FFmpeg reads the answers, and names the code in its messages.
"""

from __future__ import annotations

from enum import IntEnum


class RtspStatus(IntEnum):
    """The status code of an RTSP answer: 2xx done, 3xx elsewhere, 4xx refused, 5xx failed."""

    CONTINUE = 100
    """Go on with the request."""
    OK = 200
    """Done."""
    CREATED = 201
    """The recording was created."""
    LOW_ON_STORAGE_SPACE = 250
    """Done, but little room is left to record."""
    MULTIPLE_CHOICES = 300
    """The stream is at several addresses."""
    MOVED_PERMANENTLY = 301
    """The stream has another address from now on."""
    MOVED_TEMPORARILY = 302
    """The stream has another address for now."""
    SEE_OTHER = 303
    """The answer is at another address."""
    NOT_MODIFIED = 304
    """The description has not changed."""
    USE_PROXY = 305
    """The stream is reached through a proxy only."""
    BAD_REQUEST = 400
    """The request is malformed."""
    UNAUTHORIZED = 401
    """The account is missing, or refused."""
    PAYMENT_REQUIRED = 402
    """Reserved."""
    FORBIDDEN = 403
    """The account may not watch this."""
    NOT_FOUND = 404
    """No such stream: a wrong channel or path."""
    METHOD_NOT_ALLOWED = 405
    """The stream does not take this method."""
    NOT_ACCEPTABLE = 406
    """No description in a format the client takes."""
    PROXY_AUTHENTICATION_REQUIRED = 407
    """The proxy asks for an account."""
    REQUEST_TIMEOUT = 408
    """The client took too long."""
    GONE = 410
    """The stream is gone for good."""
    LENGTH_REQUIRED = 411
    """The request does not say its length."""
    PRECONDITION_FAILED = 412
    """A condition of the request does not hold."""
    REQUEST_ENTITY_TOO_LARGE = 413
    """The request is too large."""
    REQUEST_URI_TOO_LARGE = 414
    """The address is too long."""
    UNSUPPORTED_MEDIA_TYPE = 415
    """The request's body is in a format the server does not read."""
    PARAMETER_NOT_UNDERSTOOD = 451
    """The server does not know a parameter."""
    CONFERENCE_NOT_FOUND = 452
    """No such conference."""
    NOT_ENOUGH_BANDWIDTH = 453
    """No room for another viewer."""
    SESSION_NOT_FOUND = 454
    """The session is unknown, or timed out."""
    METHOD_NOT_VALID_IN_THIS_STATE = 455
    """The session is not ready for this method."""
    HEADER_FIELD_NOT_VALID_FOR_RESOURCE = 456
    """The stream cannot do what a header asks."""
    INVALID_RANGE = 457
    """The period is outside the recording."""
    PARAMETER_IS_READ_ONLY = 458
    """The parameter can only be read."""
    AGGREGATE_OPERATION_NOT_ALLOWED = 459
    """The method is for one track, not the whole stream."""
    ONLY_AGGREGATE_OPERATION_ALLOWED = 460
    """The method is for the whole stream, not one track."""
    UNSUPPORTED_TRANSPORT = 461
    """None of the transports asked for (TCP, UDP, multicast)."""
    DESTINATION_UNREACHABLE = 462
    """The client was not reached: a wrong address or a firewall."""
    INTERNAL_SERVER_ERROR = 500
    """The device failed."""
    NOT_IMPLEMENTED = 501
    """The device has no such method."""
    BAD_GATEWAY = 502
    """The camera behind the recorder or gateway answered wrongly."""
    SERVICE_UNAVAILABLE = 503
    """The device is busy; it may work later."""
    GATEWAY_TIMEOUT = 504
    """The camera behind the recorder or gateway did not answer."""
    RTSP_VERSION_NOT_SUPPORTED = 505
    """The device speaks another version of RTSP."""
    OPTION_NOT_SUPPORTED = 551
    """The device lacks an option the client requires."""


def rtsp_status(code: int) -> RtspStatus | None:
    """Return the member of a status code; None for one the RFC does not name."""
    try:
        return RtspStatus(code)
    except ValueError:
        return None
