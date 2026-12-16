import multiprocessing
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
worker_class = "uvicorn.workers.UvicornWorker"
workers = int(os.environ.get("WEB_CONCURRENCY", min(4, multiprocessing.cpu_count() * 2)))
timeout = 120          # LLM grading and Whisper can take a while
graceful_timeout = 30
keepalive = 5
forwarded_allow_ips = "*"
accesslog = None       # the app logs requests itself
max_requests = 2000
max_requests_jitter = 200
