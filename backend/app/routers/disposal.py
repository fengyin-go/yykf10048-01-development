"""处置视图专用接口：按办理时间排列同轮事件，并凭处置凭证管控再派。

这些固定路径必须在通用资源路由 /api/{module} 之前注册，否则会被动态路径抢先匹配。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.disposal import DisposalService

router = APIRouter(prefix="/api/disposal", tags=["处置视图"])
service = DisposalService()


class RedispatchPayload(BaseModel):
    处置编号: str
    values: dict[str, Any] = Field(default_factory=dict)


@router.get("/view")
def disposal_view(lease_no: str | None = None) -> dict[str, Any]:
    """处置视图：每个租约每一轮一张凭证，事件按办理时间排列且严格限定同轮。"""
    vouchers = service.disposal_view(lease_no=lease_no)
    return {"items": vouchers, "total": len(vouchers)}


@router.get("/voucher/{number}")
def voucher_detail(number: str) -> dict[str, Any]:
    """已确认或在途的回收凭证都按原处置编号查询。"""
    voucher = service.voucher_by_number(number)
    if voucher is None:
        raise HTTPException(status_code=404, detail=f"处置凭证 {number} 不存在")
    return voucher


@router.post("/redispatch")
def redispatch(payload: RedispatchPayload) -> dict[str, Any]:
    """回收接口凭已确认凭证允许一次新分配；同一凭证重复再派会被拒绝。"""
    entry, message = service.redispatch(payload.处置编号, payload.values)
    return {"ok": entry is not None, "message": message, "entry": entry}
