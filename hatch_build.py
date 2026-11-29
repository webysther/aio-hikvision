"""Put the text of the Apache License 2.0 in the package without keeping it in the repository.

The parts derived from Hikvision Bridge keep its Apache License 2.0, whose section 4(a) asks
for a copy of the license with every distribution. The text is fetched from apache.org when
the package is built from a checkout, checked against its known hash, and written to
``LICENSES/Apache-2.0.txt`` (ignored by git), which ``license-files`` takes into the sdist and
the wheel. A build from the sdist finds the file there and needs no network.
"""

from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path
from typing import Any, Final

from hatchling.metadata.plugin.interface import MetadataHookInterface

APACHE_URL: Final = "https://www.apache.org/licenses/LICENSE-2.0.txt"
# SHA-256 of the canonical text published by the Apache Software Foundation (11358 bytes)
APACHE_SHA256: Final = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
APACHE_PATH: Final = Path("LICENSES/Apache-2.0.txt")
FETCH_TIMEOUT: Final = 30  # seconds; a build is not interactive


def fetch_apache_license(root: Path) -> None:
    """Write the Apache License 2.0 under ``root``, unless it is already there."""
    path = root / APACHE_PATH
    if path.exists():
        return
    # A constant https URL, not one a user gives
    with urllib.request.urlopen(APACHE_URL, timeout=FETCH_TIMEOUT) as answer:  # noqa: S310
        text = answer.read()
    if hashlib.sha256(text).hexdigest() != APACHE_SHA256:
        msg = f"The Apache License 2.0 from {APACHE_URL} is not the expected text"
        raise RuntimeError(msg)
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(text)


class CustomMetadataHook(MetadataHookInterface):
    """Fetch the license before the metadata lists the license files."""

    def update(self, metadata: dict[str, Any]) -> None:  # noqa: ARG002  # the interface's signature
        """Leave the metadata as it is; make sure the file it names exists."""
        fetch_apache_license(Path(self.root))
