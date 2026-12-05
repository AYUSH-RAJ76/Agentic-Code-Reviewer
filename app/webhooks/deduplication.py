
import asyncio
import logging
import time
from dataclasses import dataclass
from enum import Enum


logger = logging.getLogger(__name__)


class DeliveryState(str, Enum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class DeliveryRecord:
    state: DeliveryState
    updated_at: float


class WebhookDeduplicator:
    """
    In-memory webhook deduplication.

    Prevents:
    1. Reprocessing the same GitHub delivery ID.
    2. Concurrent duplicate reviews for the same PR commit.

    Failed reviews can be retried.
    """

    def __init__(self, ttl_seconds: int = 3600):
        self.ttl_seconds = ttl_seconds

        self._deliveries: dict[str, DeliveryRecord] = {}
        self._reviews: dict[str, DeliveryRecord] = {}

        self._lock = asyncio.Lock()

    @staticmethod
    def _review_key(
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
    ) -> str:
        return f"{owner.lower()}/{repo.lower()}#{pull_number}:{head_sha}"

    def _cleanup_expired(self) -> None:
        now = time.monotonic()

        self._deliveries = {
            key: record
            for key, record in self._deliveries.items()
            if now - record.updated_at < self.ttl_seconds
        }

        self._reviews = {
            key: record
            for key, record in self._reviews.items()
            if now - record.updated_at < self.ttl_seconds
        }

    async def claim(
        self,
        delivery_id: str | None,
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
    ) -> tuple[bool, str]:
        """
        Atomically claim a delivery and PR commit.

        Returns:
            (True, reason)  -> review may proceed
            (False, reason) -> duplicate/in-progress review
        """

        review_key = self._review_key(
            owner,
            repo,
            pull_number,
            head_sha,
        )

        async with self._lock:
            self._cleanup_expired()

            # Exact GitHub delivery retry.
            if delivery_id and delivery_id in self._deliveries:
                record = self._deliveries[delivery_id]

                if record.state != DeliveryState.FAILED:
                    return False, "duplicate_delivery"

            # Another delivery already processed this PR commit.
            review_record = self._reviews.get(review_key)

            if review_record and review_record.state in {
                DeliveryState.PROCESSING,
                DeliveryState.COMPLETED,
            }:
                return False, "review_already_claimed"

            now = time.monotonic()

            if delivery_id:
                self._deliveries[delivery_id] = DeliveryRecord(
                    state=DeliveryState.PROCESSING,
                    updated_at=now,
                )

            self._reviews[review_key] = DeliveryRecord(
                state=DeliveryState.PROCESSING,
                updated_at=now,
            )

            return True, "claimed"

    async def complete(
        self,
        delivery_id: str | None,
        owner: str,
        repo: str,
        pull_number: int,
        head_sha: str,
        success: bool,
    ) -> None:
        review_key = self._review_key(
            owner,
            repo,
            pull_number,
            head_sha,
        )

        state = (
            DeliveryState.COMPLETED
            if success
            else DeliveryState.FAILED
        )

        async with self._lock:
            now = time.monotonic()

            if delivery_id:
                self._deliveries[delivery_id] = DeliveryRecord(
                    state=state,
                    updated_at=now,
                )

            self._reviews[review_key] = DeliveryRecord(
                state=state,
                updated_at=now,
            )


webhook_deduplicator = WebhookDeduplicator()