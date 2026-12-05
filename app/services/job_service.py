import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, update
from fastapi.encoders import jsonable_encoder

from app.core.config import get_settings
from app.core.logging import job_id_context
from app.core.metrics import record_job
from app.persistence.database import AsyncSessionLocal
from app.persistence.jobs import Job, get_job

logger = logging.getLogger(__name__)


class JobManager:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.queue: asyncio.Queue[int] = asyncio.Queue(maxsize=1000)
        self.workers: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        async with AsyncSessionLocal() as session:
            # Recover jobs interrupted by a process/container restart.
            await session.execute(update(Job).where(Job.status == "running").values(status="pending"))
            pending = (await session.execute(select(Job.id).where(Job.status == "pending"))).scalars().all()
            await session.commit()
        for job_id in pending:
            self.queue.put_nowait(job_id)
        self.workers = [asyncio.create_task(self._worker(i)) for i in range(self.settings.worker_concurrency)]
        logger.info("Background job manager started workers=%s", len(self.workers))

    async def stop(self) -> None:
        for worker in self.workers:
            worker.cancel()
        if self.workers:
            await asyncio.gather(*self.workers, return_exceptions=True)
        self.workers.clear()

    async def submit_review(self, payload: dict[str, Any]) -> Job:
        commit = payload.get("head_sha") or "latest"
        key = f"review:{payload['owner']}:{payload['repo']}:{payload['pull_number']}:{commit}"
        async with AsyncSessionLocal() as session:
            query = select(Job).where(
                Job.dedupe_key == key,
                Job.status.in_(["pending", "running", "completed"]),
            )
            existing = (await session.execute(query)).scalar_one_or_none()
            if existing:
                return existing
            job = Job(job_type="github_review", dedupe_key=key, payload=payload, max_attempts=self.settings.job_max_attempts)
            session.add(job)
            try:
                await session.commit()
                await session.refresh(job)
            except IntegrityError:
                await session.rollback()
                existing = (await session.execute(select(Job).where(Job.dedupe_key == key))).scalar_one()
                return existing
        await self.queue.put(job.id)
        record_job("pending", job.job_type)
        return job

    async def _worker(self, worker_number: int) -> None:
        while True:
            job_id = await self.queue.get()
            try:
                await self._run(job_id, worker_number)
            finally:
                self.queue.task_done()

    async def _run(self, job_id: int, worker_number: int) -> None:
        token = job_id_context.set(str(job_id))
        try:
            async with AsyncSessionLocal() as session:
                job = await get_job(session, job_id)
                if not job or job.status == "completed":
                    return
                job.status, job.attempts, job.started_at = "running", job.attempts + 1, datetime.now(timezone.utc)
                await session.commit()
                record_job("running", job.job_type)
                payload = dict(job.payload)
                max_attempts = job.max_attempts
            try:
                from app.graph.graph import review_graph
                result = await asyncio.wait_for(review_graph.ainvoke(payload), timeout=self.settings.job_timeout_seconds)
                async with AsyncSessionLocal() as session:
                    job = await get_job(session, job_id)
                    if job:
                        job.status, job.result, job.completed_at = "completed", jsonable_encoder(result), datetime.now(timezone.utc)
                        await session.commit()
                record_job("completed", "github_review")
            except Exception as exc:
                logger.exception("Background job failed attempt=%s", max_attempts)
                async with AsyncSessionLocal() as session:
                    job = await get_job(session, job_id)
                    if job:
                        job.error = str(exc)[:2000]
                        job.status = "pending" if job.attempts < job.max_attempts else "failed"
                        await session.commit()
                        if job.status == "pending":
                            await asyncio.sleep(min(2 ** job.attempts, 30))
                            await self.queue.put(job.id)
                        else:
                            record_job("failed", job.job_type)
        finally:
            job_id_context.reset(token)


job_manager = JobManager()
