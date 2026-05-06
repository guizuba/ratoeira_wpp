from pathlib import Path


BASE_DIR = Path.cwd()


def write_file(relative_path: str, content: str) -> None:
    path = BASE_DIR / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


requirements_path = BASE_DIR / "requirements.txt"
requirements = requirements_path.read_text(encoding="utf-8")

if "openpyxl" not in requirements:
    requirements += "\nopenpyxl\n"
    requirements_path.write_text(requirements, encoding="utf-8")


write_file("app/utils/__init__.py", "")

write_file(
    "app/database/sqlite.py",
    """import sqlite3
from pathlib import Path


DB_PATH = Path("wpp_leads.db")


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def _column_exists(connection: sqlite3.Connection, table: str, column: str) -> bool:
    rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row["name"] == column for row in rows)


def _add_column_if_missing(
    connection: sqlite3.Connection,
    table: str,
    column: str,
    column_type: str,
) -> None:
    if not _column_exists(connection, table, column):
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")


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

        extra_columns = {
            "email": "TEXT",
            "lead_date": "TEXT",
            "lead_time": "TEXT",
            "campaign_name": "TEXT",
            "adset_name": "TEXT",
            "ad_name": "TEXT",
            "placement": "TEXT",
            "forms": "TEXT",
            "company_name": "TEXT",
            "raw_payload": "TEXT",
        }

        for column, column_type in extra_columns.items():
            _add_column_if_missing(connection, "leads", column, column_type)

        connection.commit()
""",
)

write_file(
    "app/utils/lead_importer.py",
    """import csv
import io
import json
import re
from typing import Any

from openpyxl import load_workbook


def normalize_header(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = text.replace("\\ufeff", "")
    text = re.sub(r"\\s+", " ", text)
    return text


def clean_text(value: Any) -> str | None:
    if value is None:
        return None

    text = str(value).strip()

    if not text:
        return None

    return text


def normalize_phone(value: Any) -> str | None:
    text = clean_text(value)

    if not text:
        return None

    digits = re.sub(r"\\D", "", text)

    if digits.startswith("00"):
        digits = digits[2:]

    if len(digits) in (10, 11):
        digits = f"55{digits}"

    if len(digits) < 10:
        return None

    return digits


def parse_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default

    text = str(value).strip().lower()

    if text in {"true", "1", "sim", "s", "yes", "y"}:
        return True

    if text in {"false", "0", "não", "nao", "n", "no"}:
        return False

    return default


def parse_upload_file(filename: str, content: bytes) -> list[dict[str, Any]]:
    lower_filename = filename.lower()

    if lower_filename.endswith(".xlsx"):
        return parse_xlsx(content)

    if lower_filename.endswith(".csv") or lower_filename.endswith(".txt"):
        return parse_csv(content)

    raise ValueError("Formato inválido. Envie um arquivo .csv ou .xlsx.")


def parse_csv(content: bytes) -> list[dict[str, Any]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    sample = text[:4096]

    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\\t|")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";"

    reader = csv.DictReader(io.StringIO(text), dialect=dialect)

    rows: list[dict[str, Any]] = []

    for row in reader:
        normalized_row = {
            normalize_header(key): clean_text(value)
            for key, value in row.items()
            if key is not None
        }

        if any(normalized_row.values()):
            rows.append(normalized_row)

    return rows


def parse_xlsx(content: bytes) -> list[dict[str, Any]]:
    workbook = load_workbook(io.BytesIO(content), data_only=True)
    worksheet = workbook.active

    rows = list(worksheet.iter_rows(values_only=True))

    if not rows:
        return []

    headers = [normalize_header(header) for header in rows[0]]
    data_rows: list[dict[str, Any]] = []

    for row in rows[1:]:
        normalized_row = {
            headers[index]: clean_text(value)
            for index, value in enumerate(row)
            if index < len(headers) and headers[index]
        }

        if any(normalized_row.values()):
            data_rows.append(normalized_row)

    return data_rows


def map_import_row_to_lead(
    row: dict[str, Any],
    default_has_opt_in: bool,
) -> dict[str, Any] | None:
    phone = normalize_phone(row.get("telefone") or row.get("phone"))

    if not phone:
        return None

    campaign_name = (
        row.get("campaing name")
        or row.get("campaign name")
        or row.get("campanha")
    )

    data = {
        "name": row.get("nome") or row.get("name"),
        "email": row.get("email"),
        "phone": phone,
        "source": "import_file",
        "product_interest": row.get("forms"),
        "has_opt_in": parse_bool(row.get("has_opt_in"), default=default_has_opt_in),
        "lead_date": row.get("data"),
        "lead_time": row.get("hora"),
        "campaign_name": campaign_name,
        "adset_name": row.get("adset name"),
        "ad_name": row.get("ad name"),
        "placement": row.get("placement"),
        "forms": row.get("forms"),
        "company_name": row.get("nome da empresa"),
        "raw_payload": json.dumps(row, ensure_ascii=False),
    }

    return data
""",
)

write_file(
    "app/schemas/lead.py",
    """from pydantic import BaseModel, Field


class LeadCreate(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str = Field(
        ...,
        description="Telefone em formato internacional. Ex: 5544999999999",
    )
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool = False
    lead_date: str | None = None
    lead_time: str | None = None
    campaign_name: str | None = None
    adset_name: str | None = None
    ad_name: str | None = None
    placement: str | None = None
    forms: str | None = None
    company_name: str | None = None


class LeadResponse(BaseModel):
    lead_id: str
    name: str | None = None
    email: str | None = None
    phone: str
    source: str | None = None
    product_interest: str | None = None
    has_opt_in: bool
    opt_out: bool
    created_at: str
    lead_date: str | None = None
    lead_time: str | None = None
    campaign_name: str | None = None
    adset_name: str | None = None
    ad_name: str | None = None
    placement: str | None = None
    forms: str | None = None
    company_name: str | None = None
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
            "email": data.get("email"),
            "phone": data["phone"],
            "source": data.get("source"),
            "product_interest": data.get("product_interest"),
            "has_opt_in": bool(data.get("has_opt_in", False)),
            "opt_out": False,
            "created_at": datetime.now(UTC).isoformat(),
            "lead_date": data.get("lead_date"),
            "lead_time": data.get("lead_time"),
            "campaign_name": data.get("campaign_name"),
            "adset_name": data.get("adset_name"),
            "ad_name": data.get("ad_name"),
            "placement": data.get("placement"),
            "forms": data.get("forms"),
            "company_name": data.get("company_name"),
            "raw_payload": data.get("raw_payload"),
        }

        with get_connection() as connection:
            connection.execute(
                '''
                INSERT INTO leads (
                    lead_id,
                    name,
                    email,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at,
                    lead_date,
                    lead_time,
                    campaign_name,
                    adset_name,
                    ad_name,
                    placement,
                    forms,
                    company_name,
                    raw_payload
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    lead["lead_id"],
                    lead["name"],
                    lead["email"],
                    lead["phone"],
                    lead["source"],
                    lead["product_interest"],
                    int(lead["has_opt_in"]),
                    int(lead["opt_out"]),
                    lead["created_at"],
                    lead["lead_date"],
                    lead["lead_time"],
                    lead["campaign_name"],
                    lead["adset_name"],
                    lead["ad_name"],
                    lead["placement"],
                    lead["forms"],
                    lead["company_name"],
                    lead["raw_payload"],
                ),
            )
            connection.commit()

        return self._public_lead_dict(lead)

    def list_all(self) -> list[dict[str, Any]]:
        with get_connection() as connection:
            rows = connection.execute(
                '''
                SELECT
                    lead_id,
                    name,
                    email,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at,
                    lead_date,
                    lead_time,
                    campaign_name,
                    adset_name,
                    ad_name,
                    placement,
                    forms,
                    company_name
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
                    email,
                    phone,
                    source,
                    product_interest,
                    has_opt_in,
                    opt_out,
                    created_at,
                    lead_date,
                    lead_time,
                    campaign_name,
                    adset_name,
                    ad_name,
                    placement,
                    forms,
                    company_name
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
            "email": row["email"],
            "phone": row["phone"],
            "source": row["source"],
            "product_interest": row["product_interest"],
            "has_opt_in": bool(row["has_opt_in"]),
            "opt_out": bool(row["opt_out"]),
            "created_at": row["created_at"],
            "lead_date": row["lead_date"],
            "lead_time": row["lead_time"],
            "campaign_name": row["campaign_name"],
            "adset_name": row["adset_name"],
            "ad_name": row["ad_name"],
            "placement": row["placement"],
            "forms": row["forms"],
            "company_name": row["company_name"],
        }

    def _public_lead_dict(self, lead: dict[str, Any]) -> dict[str, Any]:
        return {
            key: value
            for key, value in lead.items()
            if key != "raw_payload"
        }


leads_repository = LeadsRepository()
""",
)

write_file(
    "app/api/leads.py",
    """from fastapi import APIRouter, File, HTTPException, UploadFile

from app.repositories.leads_repository import leads_repository
from app.schemas.lead import LeadCreate, LeadResponse
from app.utils.lead_importer import map_import_row_to_lead, parse_upload_file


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


@router.post("/import-file")
async def import_leads_file(
    file: UploadFile = File(...),
    default_has_opt_in: bool = False,
):
    content = await file.read()

    try:
        rows = parse_upload_file(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    imported = 0
    skipped = 0
    errors: list[dict[str, str | int]] = []

    for index, row in enumerate(rows, start=2):
        lead_data = map_import_row_to_lead(
            row=row,
            default_has_opt_in=default_has_opt_in,
        )

        if lead_data is None:
            skipped += 1
            errors.append(
                {
                    "row": index,
                    "error": "Telefone ausente ou inválido",
                }
            )
            continue

        try:
            leads_repository.create(lead_data)
            imported += 1
        except Exception as exc:
            skipped += 1
            errors.append(
                {
                    "row": index,
                    "error": str(exc),
                }
            )

    return {
        "filename": file.filename,
        "total_rows": len(rows),
        "imported": imported,
        "skipped": skipped,
        "errors": errors[:20],
    }
""",
)

print("Bloco 4 aplicado com sucesso.")
print("Importação CSV/XLSX criada em: POST /leads/import-file")
print("Campos extras adicionados ao SQLite.")