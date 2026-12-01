import logging

from fastapi import FastAPI

from .config import settings
from .routes.public import router as public_router

logging.basicConfig(level=settings.log_level)

app = FastAPI()
app.include_router(public_router)
