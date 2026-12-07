"""Standalone job worker: `python -m app.workers.runner` (use with JOBS_MODE=worker)."""
from app.core.logging import configure_logging
from app.services.job_service import work_forever

if __name__ == "__main__":
    configure_logging()
    work_forever()
