

from fastapi import APIRouter, Request
from ..bot import handle_message

router = APIRouter()


def parse(body: dict):
    return body["from"], body["text"]


@router.get("/")
async def home():
    return {
        "application": "ADCOP",
        "status": "running",
        "message": "Adaptive Cognitive Diagnostic and Optimisation Platform",
        "documentation": "/docs",
        "api_endpoint": "/webhook"
    }


@router.get("/health")
async def health():
    return {"status": "healthy"}


@router.post("/webhook")
async def webhook(req: Request):
    phone, text = parse(await req.json())
    return {"reply": handle_message(phone, text)}
