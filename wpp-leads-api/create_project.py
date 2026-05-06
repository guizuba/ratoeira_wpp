from pathlib import Path


BASE_DIR = Path.cwd()


def write_file(relative_path: str, content: str) -> None:
    path = BASE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


write_file(
    "requirements.txt",
    """fastapi
uvicorn[standard]
pydantic-settings
python-dotenv
httpx
python-multipart
""",
)

write_file(
    ".gitignore",
    """.env
.venv
__pycache__/
*.pyc
.pytest_cache/
.DS_Store
""",
)

write_file(
    ".env.example",
    """APP_NAME=wpp-leads-api
WHATSAPP_VERIFY_TOKEN=meu_token_de_verificacao
WHATSAPP_ACCESS_TOKEN=seu_token_meta
WHATSAPP_PHONE_NUMBER_ID=seu_phone_number_id
WHATSAPP_API_VERSION=v20.0
""",
)

write_file("app/__init__.py", "")
write_file("app/api/__init__.py", "")
write_file("app/services/__init__.py", "")
write_file("app/schemas/__init__.py", "")
write_file("app/database/__init__.py", "")

write_file(
    "app/config.py",
    """from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "wpp-leads-api"

    whatsapp_verify_token: str
    whatsapp_access_token: str
    whatsapp_phone_number_id: str
    whatsapp_api_version: str = "v20.0"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
""",
)

write_file(
    "app/main.py",
    """from fastapi import FastAPI

from app.api.webhook import router as webhook_router


app = FastAPI(
    title="WPP Leads API",
    description="API para campanhas e disparos via WhatsApp Business Cloud API.",
    version="0.1.0",
)

app.include_router(webhook_router, prefix="/webhook", tags=["Webhook"])


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "wpp-leads-api",
    }
""",
)

write_file(
    "app/api/webhook.py",
    """from typing import Any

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
""",
)

write_file(
    "app/services/whatsapp.py",
    """from typing import Any

import httpx

from app.config import settings


class WhatsAppService:
    def __init__(self) -> None:
        self.base_url = (
            f"https://graph.facebook.com/"
            f"{settings.whatsapp_api_version}/"
            f"{settings.whatsapp_phone_number_id}/messages"
        )

        self.headers = {
            "Authorization": f"Bearer {settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }

    async def send_text_message(self, to_phone: str, message: str) -> dict[str, Any]:
        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "text",
            "text": {
                "body": message,
            },
        }

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self.base_url,
                headers=self.headers,
                json=payload,
            )

        response.raise_for_status()
        return response.json()

    async def send_template_message(
        self,
        to_phone: str,
        template_name: str,
        language_code: str = "pt_BR",
        parameters: list[str] | None = None,
    ) -> dict[str, Any]:
        parameters = parameters or []

        payload = {
            "messaging_product": "whatsapp",
            "to": to_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {
                    "code": language_code,
                },
            },
        }

        if parameters:
            payload["template"]["components"] = [
                {
                    "type": "body",
                    "parameters": [
                        {
                            "type": "text",
                            "text": value,
                        }
                        for value in parameters
                    ],
                }
            ]

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                self.base_url,
                headers=self.headers,
                json=payload,
            )

        response.raise_for_status()
        return response.json()


whatsapp_service = WhatsAppService()
""",
)

write_file(
    "app/schemas/lead.py",
    """from pydantic import BaseModel, Field


class LeadCreate(BaseModel):
    name: str | None = None
    phone: str = Field(
        ...,
        description="Telefone em formato internacional. Ex: 5544999999999",
    )
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool = False
""",
)

write_file(
    "app/database/models.py",
    """from dataclasses import dataclass
from datetime import datetime


@dataclass
class Lead:
    lead_id: str
    phone: str
    name: str | None = None
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool = False
    opt_out: bool = False
    created_at: datetime | None = None
""",
)

write_file(
    "README.md",
    """# WPP Leads API

API para gerenciamento de leads, campanhas e disparos via WhatsApp Business Cloud API.

## Rodar localmente

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

pip install -r requirements.txt

uvicorn app.main:app --reload

Acesse:

http://localhost:8000/health

http://localhost:8000/docs
""",
)

env_example = BASE_DIR / ".env.example"
env_file = BASE_DIR / ".env"

if not env_file.exists():
    env_file.write_text(env_example.read_text(encoding="utf-8"), encoding="utf-8")


print("Projeto criado com sucesso.")
print(f"Pasta: {BASE_DIR}")