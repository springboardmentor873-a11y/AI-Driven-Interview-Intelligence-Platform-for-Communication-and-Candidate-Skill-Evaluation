"""Gunicorn settings for the production container (Milestone 4, Day 7). Everything can be changed with an environment variable."""
import multiprocessing
import os

bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"
# Each request that waits for the AI service holds a thread for up to a couple of minutes, so run several workers
# with a few threads each. WEB_CONCURRENCY sets the workers (default: 2 per CPU plus 1, at most 9).
workers = int(os.getenv("WEB_CONCURRENCY", min(multiprocessing.cpu_count() * 2 + 1, 9)))
threads = int(os.getenv("GUNICORN_THREADS", "2"))
# The AI call can take 30 seconds and is retried up to 3 times, so a request may legitimately take 90+ seconds.
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30
keepalive = 5
# Restart each worker now and then so a slow memory leak can never grow without limit
max_requests = int(os.getenv("GUNICORN_MAX_REQUESTS", "1000"))
max_requests_jitter = 100
worker_tmp_dir = "/dev/shm"
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()
# nginx and the load balancer are in front: trust their X-Forwarded-* headers
forwarded_allow_ips = os.getenv("FORWARDED_ALLOW_IPS", "*")
