# System Architecture & Security Trust-Boundary Diagrams

## 1. System Architecture Diagram

```mermaid
flowchart LR
    Client["User / Client (Web App)"] --> Edge["Edge Security (WAF / Rate Limits)"]
    Edge --> API["Flask API + Gunicorn (:5000)"]
    API --> DB[("PostgreSQL (:5432)")]
    API --> Redis[("Redis Queue (:6379)")]
    Redis --> Worker["Celery Worker (30-90s Sim)"]
    Worker --> DB
    API --> Prom["Prometheus (:9090)"]
    Prom --> Graf["Grafana (:3000)"]
```

## 2. Security & Trust-Boundary Diagram

```mermaid
flowchart TB
    subgraph Public["Untrusted Zone (Public Internet)"]
        User["User / AI Browser Agent"]
    end

    subgraph Edge["Edge / Perimeter"]
        WAF["WAF + Rate Limiting + Bot Controls"]
    end

    subgraph AppNet["Private Backend Network (backend_net)"]
        API["Flask API (Non-Root Container)"]
        Worker["Celery Worker (Non-Root Container)"]
        Redis["Redis Broker"]
        DB["PostgreSQL (Row-Level Locking & Ledger)"]
        Mon["Prometheus + Grafana"]
    end

    User -->|"HTTPS / TLS"| WAF
    WAF -->|"Validated Requests"| API
    API -->|"Least-Privilege Env Secrets"| DB
    API --> Redis
    Redis --> Worker
    Worker --> DB
    API -->|"/metrics"| Mon
```
