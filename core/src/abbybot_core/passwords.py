"""Password hashes (scrypt, from the standard library). Slow on purpose: run them in a thread."""

import base64
import hashlib
import hmac
import os

# One of the settings recommended by OWASP: 32 MB of memory, three times.
N, R, P = 2**15, 8, 3
SALT_BYTES = 16


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=n, r=r, p=p, maxmem=2 * 128 * n * r, dklen=32
    )


def hash_password(password: str) -> str:
    """``scrypt$n$r$p$salt$hash``: the settings travel along, so they can change later."""
    salt = os.urandom(SALT_BYTES)
    parts = (base64.b64encode(raw).decode() for raw in (salt, _derive(password, salt, N, R, P)))
    return "$".join(("scrypt", str(N), str(R), str(P), *parts))


def verify_password(password: str, stored: str) -> bool:
    _, n, r, p, salt, expected = stored.split("$")
    derived = _derive(password, base64.b64decode(salt), int(n), int(r), int(p))
    return hmac.compare_digest(derived, base64.b64decode(expected))
