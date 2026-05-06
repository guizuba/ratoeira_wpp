import csv
import io
import json
import re
from typing import Any

from openpyxl import load_workbook


def normalize_header(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = text.replace("\ufeff", "")
    text = re.sub(r"\s+", " ", text)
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

    digits = re.sub(r"\D", "", text)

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
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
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
