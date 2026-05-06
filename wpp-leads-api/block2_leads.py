from pathlib import Path


BASE_DIR = Path.cwd()


def write_file(relative_path: str, content: str) -> None:
    path = BASE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


write_file(
    "app/database/memory.py",
    """from typing import Any
from uuid import uuid4
from datetime import datetime, UTC


class LeadMemoryStore:
    def __init__(self) -> None:
        self._leads: dict[str, dict[str, Any]] = {}

    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        lead_id = str(uuid4())

        lead = {
            "lead_id": lead_id,
            "name": data.get("name"),
            "phone": data["phone"],
            "source": data.get("source"),
            "product_interest": data.get("product_interest"),
            "has_opt_in": data.get("has_opt_in", False),
            "opt_out": False,
            "created_at": datetime.now(UTC).isoformat(),
        }

        self._leads[lead_id] = lead
        return lead

    def list_all(self) -> list[dict[str, Any]]:
        return list(self._leads.values())

    def get_by_id(self, lead_id: str) -> dict[str, Any] | None:
        return self._leads.get(lead_id)


lead_store = LeadMemoryStore()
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


class LeadResponse(BaseModel):
    lead_id: str
    name: str | None = None
    phone: str
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool
    opt_out: bool
    created_at: str
""",
)

write_file(
    "app/api/leads.py",
    """from fastapi import APIRouter, HTTPException

from app.database.memory import lead_store
from app.schemas.lead import LeadCreate, LeadResponse


router = APIRouter()


@router.post("", response_model=LeadResponse)
def create_lead(payload: LeadCreate):
    lead = lead_store.create(payload.model_dump())
    return lead


@router.get("", response_model=list[LeadResponse])
def list_leads():
    return lead_store.list_all()


@router.get("/{lead_id}", response_model=LeadResponse)
def get_lead(lead_id: str):
    lead = lead_store.get_by_id(lead_id)

    if lead is None:
        raise HTTPException(status_code=404, detail="Lead não encontrado")

    return lead
""",
)

write_file(
    "app/main.py",
    """from fastapi import FastAPI

from app.api.leads import router as leads_router
from app.api.webhook import router as webhook_router


app = FastAPI(
    title="WPP Leads API",
    description="API para campanhas e disparos via WhatsApp Business Cloud API.",
    version="0.1.0",
)

app.include_router(webhook_router, prefix="/webhook", tags=["Webhook"])
app.include_router(leads_router, prefix="/leads", tags=["Leads"])


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "wpp-leads-api",
    }
""",
)

print("Bloco 2 aplicado com sucesso.")
print("Rotas criadas:")
print("POST /leads")
print("GET /leads")
print("GET /leads/{lead_id}")