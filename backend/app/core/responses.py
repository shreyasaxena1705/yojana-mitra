"""Standard success envelope (spec §11.2)."""
from typing import Any

from app.core.errors import request_id_var


def ok(data: Any) -> dict:
    return {"data": data, "meta": {"request_id": request_id_var.get()}}


def paginated(items: list, page: int, page_size: int, total: int) -> dict:
    return ok({"items": items, "page": page, "page_size": page_size, "total": total})
