"""The former name of :mod:`aiohikvision.services.crypto`, kept until 0.3.

Code written for 0.2.5 or earlier imports ``aiohikvision.services.scrambling``: it gets the
same names, and a :class:`DeprecationWarning` that says where they went.
"""

from __future__ import annotations

import warnings

from aiohikvision.services.crypto import (
    BLOCK,
    ENCRYPTED_PREFIX,
    PACK_START,
    PTS_WRAP,
    START_CODE,
    ProgramStream,
    cipher_key,
)

__all__ = [
    "BLOCK",
    "ENCRYPTED_PREFIX",
    "PACK_START",
    "PTS_WRAP",
    "START_CODE",
    "ProgramStream",
    "cipher_key",
]

warnings.warn(
    "aiohikvision.services.scrambling is aiohikvision.services.crypto since 0.2.6, "
    "and goes in 0.3: import aiohikvision.services.crypto",
    DeprecationWarning,
    stacklevel=2,
)
