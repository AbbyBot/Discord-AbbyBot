from collections.abc import Iterator, Sequence
from itertools import islice

# asyncpg allows 32767 bind parameters per statement; keep bulk statements well below it.
MAX_ROWS_PER_STATEMENT = 2000


def chunks[T](items: Sequence[T], size: int = MAX_ROWS_PER_STATEMENT) -> Iterator[Sequence[T]]:
    iterator = iter(items)
    while chunk := list(islice(iterator, size)):
        yield chunk
