# Gunicorn configuration file for high-performance SaaS deployment
# Usage: gunicorn -c config/gunicorn.conf.py config.wsgi:application

import multiprocessing
import os

# Server socket
bind = "0.0.0.0:8000"
backlog = 2048

# Worker processes
# Formula: (2 * CPU cores) + 1 for optimal performance
workers = (2 * multiprocessing.cpu_count()) + 1
worker_class = "sync"  # Use 'gevent' or 'eventlet' for async if needed
worker_connections = 1000
max_requests = 1000  # Restart workers after 1000 requests (prevents memory leaks)
max_requests_jitter = 50  # Add randomness to prevent all workers restarting at once
timeout = 360  # Worker timeout in seconds (increased for AI generation - 6 minutes)
graceful_timeout = 90  # Graceful shutdown timeout (increased)
keepalive = 5  # Keep-alive connections for better performance

# Process naming
proc_name = "vendor-assessment"

# Server mechanics
daemon = False  # Set to True if not using systemd
pidfile = "/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/gunicorn.pid"
user = None  # Run as current user
group = None
tmp_upload_dir = None
umask = 0

# Logging
accesslog = "/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/gunicorn-access.log"
errorlog = "/home/ubuntu/Vendor-Assessment/Project-Vendor/logs/gunicorn-error.log"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# Capture output from print statements
capture_output = True

# Security
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# Server hooks for monitoring
def on_starting(server):
    """Called just before the master process is initialized."""
    pass

def on_reload(server):
    """Called when SIGHUP is received."""
    pass

def when_ready(server):
    """Called just after the server is started."""
    pass

def pre_fork(server, worker):
    """Called just before a worker is forked."""
    pass

def post_fork(server, worker):
    """Called just after a worker has been forked."""
    pass

def post_worker_init(worker):
    """Called just after a worker has initialized the application."""
    pass

def worker_int(worker):
    """Called when a worker receives SIGINT or SIGQUIT."""
    pass

def worker_abort(worker):
    """Called when a worker receives SIGABRT."""
    pass

def pre_exec(server):
    """Called just before a new master process is forked."""
    pass

def child_exit(server, worker):
    """Called in the master process after a worker has exited."""
    pass

def worker_exit(server, worker):
    """Called in the worker process just after a worker has exited."""
    pass

def nworkers_changed(server, new_value, old_value):
    """Called when the number of workers has been changed."""
    pass

def on_exit(server):
    """Called just before exiting Gunicorn."""
    pass

