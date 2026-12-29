import json
import logging
import time
import uuid
from datetime import datetime, timezone
from flask import Flask, g, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from app.config import Config
from app.database import SessionLocal, init_db
from app.models import CreditLedger, User, VideoJob
from app.tasks import generate_video_task

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("api")

app = Flask(__name__)
app.config.from_object(Config)
init_db()

REQUEST_COUNT = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"]
)
REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request latency", ["method", "endpoint"]
)
JOBS_QUEUED = Counter("video_jobs_queued_total", "Total video generation jobs queued")


def log_json(level, event, **kwargs):
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": getattr(g, "request_id", None),
        "event": event,
        **kwargs,
    }
    logger.log(level, json.dumps(payload))


@app.before_request
def attach_request_id():
    g.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    g.start_time = time.time()


@app.after_request
def add_request_id_header(response):
    response.headers["X-Request-ID"] = g.request_id
    if request.path != "/metrics":
        duration = time.time() - getattr(g, "start_time", time.time())
        REQUEST_COUNT.labels(request.method, request.path, response.status_code).inc()
        REQUEST_LATENCY.labels(request.method, request.path).observe(duration)
    return response


@app.route("/metrics", methods=["GET"])
def metrics():
    """Expose Prometheus metrics."""
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint for container orchestration and monitoring."""
    return jsonify(
        {
            "status": "healthy",
            "service": "ai-video-sim-api",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    ), 200


@app.route("/api/generate", methods=["POST"])
def create_video_job():
    """Reserve credits, create a video job in PostgreSQL, and enqueue Celery task."""
    data = request.get_json(silent=True) or {}
    prompt = data.get("prompt", "").strip()
    username = data.get("username", "demo_user").strip()

    if not prompt:
        return jsonify({"error": "Field 'prompt' is required."}), 400

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).with_for_update().first()
        if not user:
            user = User(username=username, credits_balance=10)
            db.add(user)
            db.flush()

        cost = 1
        if user.credits_balance < cost:
            log_json(logging.WARNING, "insufficient_credits", username=username)
            return jsonify({"error": "Insufficient credits."}), 402

        # Reserve credits immediately so concurrent requests cannot overspend
        user.credits_balance -= cost
        job = VideoJob(user_id=user.id, prompt=prompt, status="queued", credits_cost=cost)
        db.add(job)
        db.flush()

        db.add(CreditLedger(user_id=user.id, job_id=job.id, action="reserve", amount=cost))
        db.commit()

        generate_video_task.delay(job.id)
        JOBS_QUEUED.inc()
        log_json(logging.INFO, "job_queued", job_id=job.id, username=username)

        return jsonify(
            {
                "job_id": job.id,
                "status": job.status,
                "credits_remaining": user.credits_balance,
                "request_id": g.request_id,
            }
        ), 202
    except Exception as exc:
        db.rollback()
        log_json(logging.ERROR, "job_create_failed", error=str(exc))
        return jsonify({"error": "Internal server error."}), 500
    finally:
        db.close()


@app.route("/api/jobs/<job_id>", methods=["GET"])
def get_video_job(job_id):
    """Retrieve the status of a video generation job."""
    db = SessionLocal()
    try:
        job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
        if not job:
            return jsonify({"error": "Job not found."}), 404
        return jsonify(
            {
                "job_id": job.id,
                "status": job.status,
                "prompt": job.prompt,
                "credits_cost": job.credits_cost,
                "credits_settled": job.credits_settled,
                "error_message": job.error_message,
                "created_at": job.created_at.isoformat(),
                "updated_at": job.updated_at.isoformat(),
            }
        ), 200
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
