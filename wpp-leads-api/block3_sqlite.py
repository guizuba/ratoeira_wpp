from pathlib import Path


BASE_DIR = Path.cwd()


def write_file(relative_path: str, content: str) -> None:
    path = BASE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


write_file("app/repositories/__init__.py", "")

write_file(
    "app/database/sqlite.py",
    """import sqlite3
from pathlib import Path


DB_PATH = Path("wpp_leads.db")


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS leads (
                lead_id TEXT PRIMARY KEY,
                name TEXT,
                phone TEXT NOT NULL,
                source TEXT,
                product_interest TEXT,
                has_opt_in INTEGER NOT NULL DEFAULT 0,
                opt_out INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            '''
        )
        connection.commit()
""",
)

write_file(
    "app/repositories/leads_repository.py",
    """from typing import Any
from uuid import uuid4
from datetime import datetime, UTC

from app.database.sqlite import get_connection


class LeadsRepository:
    def create(self, data: dict[str, Any]) -> dict[str, Any]:
        lead = {
            "lead_id": str(uuid4()),
            "name": data.get("name"),
            "phone": data["phone"],
            "source": data.get("source"),
            "product_interest": data.get("product_interest"),
            "has_opt_in": bool(data.get("has_opt_in", False)),
            "opt_out": False,
            "created_at": datetime.now(UTC).isoformat(),
        }

        with get_connection() as connection:
            connection.execute(
                '''
                INSERT INTO leads (
                    lead_id,
                    name,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    lead["lead_id"],
                    lead["name"],
                    lead["phone"],
                    lead["source"],
                    lead["product_interest"],
                    int(lead["has_opt_in"]),
                    int(lead["opt_out"]),
                    lead["created_at"],
                ),
            )
            connection.commit()

        return lead

    def list_all(self) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
                SELECT
                    lead_id,
                    name,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at
                FROM leads
                ORDER BY created_at DESC
                '''
            ).fetchall()

        return [self._row_to_dict(row) for row in rows]

    def get_by_id(self, lead_id: str) -> dict[str, Any] | None:
        with get_connection() as connection:
            row = connection.execute(
                '''
                SELECT
                    lead_id,
                    name,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at
                FROM leads
                WHERE lead_id = ?
                ''',
                (lead_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_dict(row)

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        return {
            "lead_id": row["lead_id"],
            "name": row["name"],
            "phone": row["phone"],
            "source": row["source"],
            "product_interest": row["product_interest"],
            "has_opt_in": bool(row["has_opt_in"]),
            "opt_out": bool(row["opt_out"]),
            "created_at": row["created_at"],
        }


leads_repository = LeadsRepository()
""",
)

write_file(
    "app/api/leads.py",
    """from fastapi import APIRouter, HTTPException

from app.repositories.leads_repository import leads_repository
from app.schemas.lead import LeadCreate, LeadResponse


router = APIRouter()


@router.post("", response_model=LeadResponse)
def create_lead(payload: LeadCreate):
    lead = leads_repository.create(payload.model_dump())
    return lead


@router.get("", response_model=list[LeadResponse])
def list_leads():
    return leads_repository.list_all()


@router.get("/{lead_id}", response_model=LeadResponse)
def get_lead(lead_id: str):
    lead = leads_repository.get_by_id(lead_id)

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
from app.database.sqlite import init_db


app = FastAPI(
    title="WPP Leads API",
    description="API para campanhas e disparos via WhatsApp Business Cloud API.",
    version="0.1.0",
)


@app.on_event("startup")
def startup_event():
    init_db()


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

print("Bloco 3 aplicado com sucesso.")
print("SQLite configurado.")
print("Arquivo de banco esperado: wpp_leads.db")