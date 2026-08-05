from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.services import local_catalog
from app.services.posiflora import get_recipe, get_recipe_categories, get_recipes

router = APIRouter(tags=["recipes"])

_LOCAL = settings.catalog_source == "local"


@router.get("/recipes")
async def list_recipes(
    category: str | None = Query(default=None), db: AsyncSession = Depends(get_db)
):
    try:
        if _LOCAL:
            return await local_catalog.get_recipes(db, category_id=category)
        return await get_recipes(category_id=category)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recipes/{recipe_id}")
async def retrieve_recipe(recipe_id: str, db: AsyncSession = Depends(get_db)):
    try:
        if _LOCAL:
            return await local_catalog.get_recipe(db, recipe_id)
        return await get_recipe(recipe_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recipe-categories")
async def list_recipe_categories(db: AsyncSession = Depends(get_db)):
    try:
        if _LOCAL:
            return await local_catalog.get_recipe_categories(db)
        return await get_recipe_categories()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
