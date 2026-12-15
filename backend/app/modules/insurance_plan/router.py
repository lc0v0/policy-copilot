from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.insurance_plan.schemas import InsurancePlanResponse
from app.modules.insurance_plan.service import InsurancePlanService

router = APIRouter(prefix="/api/v1/insurance-plans", tags=["insurance-plans"])


def get_service(
    session: AsyncSession = Depends(get_session),
) -> InsurancePlanService:
    return InsurancePlanService(session)


@router.get("/{plan_id}", response_model=InsurancePlanResponse)
async def get_plan(
    plan_id: UUID,
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: InsurancePlanService = Depends(get_service),
) -> InsurancePlanResponse:
    plan = await service.get_plan(plan_id, user_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="保险方案不存在")
    return plan


@router.patch(
    "/{plan_id}/items/{item_id}/insured",
    response_model=InsurancePlanResponse,
)
async def mark_item_insured(
    plan_id: UUID,
    item_id: UUID,
    user_id: Annotated[int, Header(alias="x-user-id")],
    service: InsurancePlanService = Depends(get_service),
) -> InsurancePlanResponse:
    plan = await service.mark_item_insured(plan_id, item_id, user_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="保险方案项不存在")
    return plan
