from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter(
    prefix="/items",
    tags=["items"],
    responses={404: {"description": "Not found"}},
)

class Item(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    price: float

items_db = [
    Item(id=1, name="Hammer", price=10.99),
    Item(id=2, name="Screwdriver", price=5.50),
]

@router.get("/", response_model=List[Item])
async def read_items():
    return items_db

@router.get("/{item_id}", response_model=Item)
async def read_item(item_id: int):
    for item in items_db:
        if item.id == item_id:
            return item
    raise HTTPException(status_code=404, detail="Item not found")
