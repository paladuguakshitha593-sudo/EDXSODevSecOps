# Setup, Rollback & Incident Response Runbook

## 1. Setup & Deployment
```powershell
Copy-Item .env.example .env
docker compose up -d --build
```

## 2. Rollback
```powershell
git checkout <previous-known-good-commit>
docker compose up -d --build
```

## 3. Incident Response Runbook
1. **Triage:** Check `docker compose ps`, `GET /health`, and Prometheus alerts (`http://localhost:9090/alerts`).
2. **Contain:** If an endpoint or user is abusing the API, enable rate limiting at the edge/WAF or revoke compromised tokens.
3. **Preserve Evidence:** Export structured JSON logs (`docker compose logs api worker > incident_logs.json`) with `request_id` and `job_id`.
4. **Remediate:** Roll back bad deploys or patch vulnerable dependencies; run `pip-audit` and `trivy` in CI.
5. **Recover:** Verify `/health` returns `200 OK` and `video_jobs_queued_total` resumes increasing.
6. **Communicate:** Update status page / stakeholders and document in a blameless postmortem.
