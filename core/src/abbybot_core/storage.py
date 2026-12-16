"""Object storage for files (image inputs and outputs, exports...).

Files never go to the local disk, so any bot or worker node can read what another one wrote.
The S3-compatible implementation (MinIO locally, S3/R2 in production) arrives with the image
worker in Phase 5.
"""

from typing import Protocol


class Storage(Protocol):
    async def put(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...
