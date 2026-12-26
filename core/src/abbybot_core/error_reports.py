"""What is written down about an error: enough to fix it, and nothing about the people involved.

The message of an exception is left out on purpose. It often carries values, like the row that
the database rejected or the text that could not be parsed.
"""

import errno
import hashlib
import re
from collections.abc import Iterator
from dataclasses import dataclass
from traceback import StackSummary, walk_tb

# Crockford's base 32: no I, L, O or U, which are easily confused when read aloud or copied.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LENGTH = 6
MAX_FRAMES = 30  # of each exception, the closest to the error
MAX_CHAIN = 5
_ROOTS = re.compile(r".*/(?:site-packages|src|python3\.\d+)/")


@dataclass(frozen=True, slots=True)
class ErrorReport:
    code: str  # the same for every error of the same kind in the same place
    source: str
    place: str
    type: str
    detail: str | None
    location: str
    trace: str
    guild_id: int | None = None


def _type_name(error: BaseException) -> str:
    kind = type(error)
    return kind.__name__ if kind.__module__ == "builtins" else f"{kind.__module__}.{kind.__name__}"


def _detail(error: BaseException) -> str | None:
    """Numbers and codes that say what went wrong, known not to carry anything else."""
    status, code = getattr(error, "status", None), getattr(error, "code", None)
    if isinstance(status, int):  # Discord
        return f"HTTP {status}" + (f", code {code}" if isinstance(code, int) and code else "")
    sqlstate = getattr(getattr(error, "orig", None), "sqlstate", None)
    if isinstance(sqlstate, str) and re.fullmatch(r"[0-9A-Z]{5}", sqlstate):
        return f"SQLSTATE {sqlstate}"
    if isinstance(error, OSError) and error.errno is not None:
        return errno.errorcode.get(error.errno)
    return None


def _chain(error: BaseException) -> Iterator[BaseException]:
    """The error and what caused it."""
    current: BaseException | None = error
    seen: set[int] = set()
    while current is not None and id(current) not in seen and len(seen) < MAX_CHAIN:
        yield current
        seen.add(id(current))
        if isinstance(current, BaseExceptionGroup):
            current = current.exceptions[0]
        elif current.__cause__ is not None or current.__suppress_context__:
            current = current.__cause__
        else:
            current = current.__context__


def _frames(error: BaseException) -> list[tuple[str, int, str]]:
    """``(file, line, function)``, from the outermost to where it was raised."""
    stack = StackSummary.extract(walk_tb(error.__traceback__), lookup_lines=False)
    return [
        (_ROOTS.sub("", frame.filename.replace("\\", "/")), frame.lineno or 0, frame.name)
        for frame in stack[-MAX_FRAMES:]
    ]


def _code(*parts: str) -> str:
    number = int.from_bytes(hashlib.sha256("\0".join(parts).encode()).digest()[:8])
    return "".join(_ALPHABET[number >> (5 * i) & 31] for i in range(CODE_LENGTH))


def describe_error(
    error: BaseException, *, source: str, place: str, guild_id: int | None = None
) -> ErrorReport:
    kind, frames = _type_name(error), _frames(error)
    ours = [frame for frame in frames if frame[0].startswith("abbybot_")]
    file, line, function = (ours or frames or [("?", 0, "?")])[-1]
    blocks = []
    for link in _chain(error):
        detail = _detail(link)
        title = _type_name(link) + (f" ({detail})" if detail else "")
        blocks.append("\n".join([title, *(f"  {f}:{n} in {name}" for f, n, name in _frames(link))]))
    return ErrorReport(
        # Without the line: it moves with every change of the file.
        code=_code(source, place, kind, file, function),
        source=source,
        place=place[:100],
        type=kind[:150],
        detail=_detail(error),
        location=f"{file}:{line} in {function}"[:250],
        trace="\n\nCaused by: ".join(blocks),
        guild_id=guild_id,
    )
