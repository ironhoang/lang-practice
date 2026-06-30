import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import get_current_user
from app.database import get_db
from app.models.content import Category, Level, Phrase, Unit
from app.schemas.common import CurrentUser
from app.schemas.content import CategoryResponse, LevelResponse, UnitDetailResponse, UnitResponse

router = APIRouter()


@router.get("/levels", response_model=list[LevelResponse])
async def list_levels(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(
        select(Level, func.count(Unit.id).label("unit_count"))
        .outerjoin(Unit, Unit.level_id == Level.id)
        .group_by(Level.id)
        .order_by(Level.display_order)
    )
    return [
        LevelResponse.model_validate({**row.Level.__dict__, "unit_count": row.unit_count})
        for row in rows.all()
    ]


@router.get("/categories", response_model=list[CategoryResponse])
async def list_categories(db: AsyncSession = Depends(get_db)):
    rows = await db.execute(
        select(Category, func.count(Unit.id).label("unit_count"))
        .outerjoin(Unit, Unit.category_id == Category.id)
        .group_by(Category.id)
    )
    return [
        CategoryResponse.model_validate({**row.Category.__dict__, "unit_count": row.unit_count})
        for row in rows.all()
    ]


@router.get("/units", response_model=list[UnitResponse])
async def list_units(
    level_id: uuid.UUID = Query(...),
    category_id: uuid.UUID = Query(...),
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Unit)
        .where(Unit.level_id == level_id, Unit.category_id == category_id)
        .order_by(Unit.display_order)
    )
    return result.scalars().all()


@router.get("/units/{unit_id}", response_model=UnitDetailResponse)
async def get_unit(
    unit_id: uuid.UUID,
    _: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Unit)
        .options(selectinload(Unit.phrases).selectinload(Phrase.examples))
        .where(Unit.id == unit_id)
    )
    unit = result.scalar_one_or_none()
    if not unit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unit không tồn tại")
    return unit
