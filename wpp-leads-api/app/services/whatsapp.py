from typing import Any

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
