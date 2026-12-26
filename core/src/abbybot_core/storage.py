"""Object storage for files (image inputs and outputs, exports...).

Files never go to the local disk, so any bot or worker node can read what another one wrote.
Code depends on the :class:`Storage` protocol; :class:`S3Storage` talks to any S3-compatible
service (SeaweedFS locally, AWS S3, Cloudflare R2, MinIO...).
"""

from contextlib import AsyncExitStack
from types import TracebackType
from typing import Any, Protocol, Self

from aiobotocore.session import get_session
from botocore.config import Config
from botocore.exceptions import ClientError

from abbybot_core.config import CoreSettings


class StorageError(Exception):
    pass


class ObjectNotFoundError(StorageError):
    def __init__(self, key: str) -> None:
        super().__init__(f"Object {key!r} not found")
        self.key = key


class Storage(Protocol):
    async def put(self, key: str, data: bytes, *, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def delete(self, key: str) -> None: ...


class S3Storage:
    """One long-lived S3 client per process: ``async with S3Storage.from_settings(...)``."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str | None,
        access_key: str,
        secret_key: str,
        region: str,
    ) -> None:
        self.bucket = bucket
        self._client_kwargs: dict[str, Any] = {
            "endpoint_url": endpoint_url,
            "aws_access_key_id": access_key,
            "aws_secret_access_key": secret_key,
            "region_name": region,
            # Path-style URLs work with every S3-compatible server.
            "config": Config(s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
        }
        self._stack = AsyncExitStack()
        self._client: Any = None

    @classmethod
    def from_settings(cls, settings: CoreSettings) -> "S3Storage":
        return cls(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url,
            access_key=settings.s3_access_key.get_secret_value(),
            secret_key=settings.s3_secret_key.get_secret_value(),
            region=settings.s3_region,
        )

    async def open(self) -> None:
        self._client = await self._stack.enter_async_context(
            get_session().create_client("s3", **self._client_kwargs)
        )

    async def close(self) -> None:
        await self._stack.aclose()
        self._client = None

    async def __aenter__(self) -> Self:
        await self.open()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.close()

    @property
    def client(self) -> Any:
        if self._client is None:
            raise StorageError("S3Storage is not open")
        return self._client

    async def ensure_bucket(self) -> None:
        """Create the bucket if it does not exist (handy in development)."""
        try:
            await self.client.head_bucket(Bucket=self.bucket)
        except ClientError:
            await self.client.create_bucket(Bucket=self.bucket)

    async def ping(self) -> None:
        """Raise if the bucket cannot be reached."""
        await self.client.head_bucket(Bucket=self.bucket)

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        await self.client.put_object(
            Bucket=self.bucket, Key=key, Body=data, ContentType=content_type
        )

    async def get(self, key: str) -> bytes:
        try:
            response = await self.client.get_object(Bucket=self.bucket, Key=key)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "404"}:
                raise ObjectNotFoundError(key) from error
            raise
        async with response["Body"] as body:
            data: bytes = await body.read()
        return data

    async def delete(self, key: str) -> None:
        await self.client.delete_object(Bucket=self.bucket, Key=key)


class MemoryStorage:
    """In-memory :class:`Storage` for tests."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    async def get(self, key: str) -> bytes:
        try:
            return self.objects[key][0]
        except KeyError:
            raise ObjectNotFoundError(key) from None

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)
