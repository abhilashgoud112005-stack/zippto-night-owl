"""Install an operator-approved private snapshot on a fresh cloud instance."""
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen


def install(target: Path, url: str, checksum: str):
    if urlsplit(url).scheme != "https" or len(checksum) != 64:
        raise ValueError("Expected HTTPS and a SHA-256 digest")
    target.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
            temporary = Path(out.name)
            with urlopen(url, timeout=30) as response:
                if urlsplit(response.geturl()).scheme != "https":
                    raise ValueError("Unexpected redirect")
                while chunk := response.read(1024 * 1024):
                    if out.tell() + len(chunk) > 100 * 1024 * 1024:
                        raise ValueError("Snapshot too large")
                    digest.update(chunk)
                    out.write(chunk)
        if digest.hexdigest() != checksum.lower():
            raise ValueError("Snapshot checksum mismatch")
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
