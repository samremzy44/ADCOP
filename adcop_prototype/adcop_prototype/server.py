"""Compatibility entry point; run with ``uvicorn server:app``."""
from app.main import app as app
from app.routes.public import parse as parse, webhook as webhook
