from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from app.modules.insurance_plan.repository import InsurancePlanRepository
from app.modules.insurance_plan.schemas import (
    InsurancePlanCreate,
    InsurancePlanItemResponse,
    InsurancePlanResponse,
)
from app.modules.product.models import Product


class InsurancePlanService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = InsurancePlanRepository(session)

    async def create_plan(
        self,
        user_id: int,
        data: InsurancePlanCreate,
    ) -> UUID:
        try:
            plan = await self.repository.create(
                user_id=user_id,
                data=data,
            )
            await self.session.commit()
            return plan.id
        except Exception:
            await self.session.rollback()
            raise

    async def get_plan(
        self,
        plan_id: UUID,
        user_id: int,
    ) -> InsurancePlanResponse | None:
        plan = await self.repository.get_for_user(plan_id, user_id)
        if plan is None:
            return None
        rows = await self.repository.list_items(plan_id)
        return self._to_response(plan, rows)

    async def mark_item_insured(
        self,
        plan_id: UUID,
        item_id: UUID,
        user_id: int,
    ) -> InsurancePlanResponse | None:
        item = await self.repository.get_owned_item(plan_id, item_id, user_id)
        if item is None:
            return None

        item.status = "insured"
        await self.session.flush()

        rows = await self.repository.list_items(plan_id)
        plan = await self.repository.get_for_user(plan_id, user_id)
        if plan is None:
            return None

        if rows and all(row_item.status == "insured" for row_item, _ in rows):
            plan.status = "insured"

        await self.session.commit()
        return self._to_response(plan, rows)

    def _to_response(
        self,
        plan: InsurancePlan,
        rows: list[tuple[InsurancePlanItem, Product]],
    ) -> InsurancePlanResponse:
        return InsurancePlanResponse(
            id=plan.id,
            user_id=plan.user_id,
            plan_name=plan.plan_name,
            summary=plan.summary,
            insured_profile=plan.insured_profile,
            annual_premium_budget=plan.annual_premium_budget,
            status=plan.status,
            items=[
                InsurancePlanItemResponse(
                    id=item.id,
                    plan_id=item.plan_id,
                    product_id=item.product_id,
                    product_name=product.name,
                    category=product.category,
                    priority=item.priority,
                    recommendation_reason=item.recommendation_reason,
                    annual_premium_budget=item.annual_premium_budget,
                    status=item.status,
                )
                for item, product in rows
            ],
        )
