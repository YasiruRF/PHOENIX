# ADR 0001: Modular Python monolith with SQLite

**Status:** accepted
**Decision:** One Python application with internal modules and a local SQLite database; FastAPI and Next.js added once there is data to visualise.
**Why:** Prototype speed, reproducibility, easy auditing. Microservices add cost without benefit at this stage.
**Consequences:** Module boundaries must stay clean so components can be split later if needed.
