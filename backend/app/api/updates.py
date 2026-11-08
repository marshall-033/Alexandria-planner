"""Admin: release update checks and availability."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import updates
from ..deps import AdminUser, DB

router = APIRouter(prefix="/api/admin/updates", tags=["admin"])


class ApplyIn(BaseModel):
    target: Literal["stable", "beta"]


@router.get("")
async def status(_: AdminUser) -> dict:
    return updates.payload()


@router.post("/check")
async def check_now(db: DB, _: AdminUser) -> dict:
    try:
        return await updates.check_now(db)
    except updates.CheckTooSoon:
        raise HTTPException(429, "updates.too_soon") from None


@router.post("/apply", status_code=202)
async def apply_now(data: ApplyIn, admin: AdminUser) -> dict:
    try:
        req = updates.apply_request(target=data.target, requested_by=admin.id)
    except updates.ApplyNoTargetUpdate:
        raise HTTPException(409, "updates.not_available") from None
    except updates.ApplyAlreadyRunning:
        raise HTTPException(409, "updates.apply_in_progress") from None
    except updates.UpdaterUnavailable:
        raise HTTPException(503, "updates.updater_unavailable") from None
    return {"accepted": True, "id": req["id"], "target": req["target"], "version": req["version"]}
