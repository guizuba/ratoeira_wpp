from typing import Any

from fastapi import APIRouter, Request, Response

from app.config import settings


router = APIRouter()


@router.get("/whatsapp")
async def verify_whatsapp_webhook(request: Request):
    params = request.query_params

    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return Response(content=challenge, media_type="text/plain")

    return Response(content="Forbidden", status_code=403)


@router.post("/whatsapp")
async def receive_whatsapp_webhook(request: Request):
    body = await request.json()

    messages = extract_messages_from_webhook(body)
    statuses = extract_statuses_from_webhook(body)

    print("Webhook recebido:")
    print(body)

    return {
        "status": "received",
        "messages_count": len(messages),
        "statuses_count": len(statuses),
    }


def extract_messages_from_webhook(payload: dict[str, Any]) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            messages.extend(value.get("messages", []))

    return messages


def extract_statuses_from_webhook(payload: dict[str, Any]) -> list[dict[str, Any]]:
    statuses: list[dict[str, Any]] = []

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            statuses.extend(value.get("statuses", []))

    return statuses
