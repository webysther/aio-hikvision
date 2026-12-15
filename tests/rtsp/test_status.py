"""The status codes of RTSP."""

from __future__ import annotations

from aiohikvision.rtsp.status import RtspStatus, rtsp_status


def test_every_code_is_one_member() -> None:
    """No two names share a code, which would make one of them an alias."""
    assert len(RtspStatus.__members__) == len(list(RtspStatus))
    codes = [status.value for status in RtspStatus]
    assert codes == sorted(codes)
    assert {code // 100 for code in codes} == {1, 2, 3, 4, 5}


def test_a_status_is_found_by_its_code() -> None:
    """A code without a name gives None, not an error."""
    assert rtsp_status(453) is RtspStatus.NOT_ENOUGH_BANDWIDTH
    assert rtsp_status(401) is RtspStatus.UNAUTHORIZED
    assert rtsp_status(551) is RtspStatus.OPTION_NOT_SUPPORTED
    assert rtsp_status(409) is None
