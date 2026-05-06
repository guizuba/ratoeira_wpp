from typing import Any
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
