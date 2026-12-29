import json
import logging
import random
import time
from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import CreditLedger, User, VideoJob

logger = logging.getLogger("celery_worker")


def log_json(level, event, **kwargs):
    payload = {"event": event, **kwargs}
    logger.log(level, json.dumps(payload))


@celery_app.task(bind=True, max_retries=2, default_retry_delay=5)
def generate_video_task(self, job_id: str):
    """Simulate AI video generation (30-90s) with safe, idempotent credit settlement."""
    db = SessionLocal()
    try:
        job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
        if not job:
            log_json(logging.ERROR, "job_not_found", job_id=job_id)
            return

        if job.status == "completed":
            log_json(logging.INFO, "job_already_completed", job_id=job_id)
            return

        job.status = "processing"
        db.commit()
        log_json(logging.INFO, "job_started", job_id=job_id, user_id=job.user_id)

        # Simulate 30-90 second AI video generation
        duration = random.randint(30, 90)
        time.sleep(duration)

        # Mark completed and settle reserved credits (idempotent: only if credits_settled == 0)
        job.status = "completed"
        if job.credits_settled == 0:
            job.credits_settled = 1
            db.add(
                CreditLedger(
                    user_id=job.user_id,
                    job_id=job.id,
                    action="deduct",
                    amount=job.credits_cost,
                )
            )
        db.commit()
        log_json(logging.INFO, "job_completed", job_id=job_id, duration_seconds=duration)

    except Exception as exc:
        db.rollback()
        log_json(logging.ERROR, "job_error", job_id=job_id, error=str(exc))
        try:
            raise self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            # Final failure: mark failed and refund reserved credits if not yet settled
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if job and job.credits_settled == 0:
                user = db.query(User).filter(User.id == job.user_id).with_for_update().first()
                if user:
                    user.credits_balance += job.credits_cost
                job.credits_settled = -1
                job.status = "failed"
                job.error_message = str(exc)
                db.add(
                    CreditLedger(
                        user_id=job.user_id,
                        job_id=job.id,
                        action="refund",
                        amount=job.credits_cost,
                    )
                )
                db.commit()
                log_json(logging.WARNING, "job_failed_refunded", job_id=job_id)
    finally:
        db.close()
