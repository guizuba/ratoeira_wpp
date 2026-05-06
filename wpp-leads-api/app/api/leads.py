from fastapi import APIRouter, File, HTTPException, UploadFile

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
