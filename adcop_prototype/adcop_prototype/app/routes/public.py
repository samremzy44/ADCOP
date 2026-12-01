from fastapi import APIRouter, Request

from ..bot import handle_message

router = APIRouter()


def parse(body: dict):
    return body["from"], body["text"]


@router.post("/webhook")
async def webhook(req: Request):
    phone, text = parse(await req.json())
    return {"reply": handle_message(phone, text)}
