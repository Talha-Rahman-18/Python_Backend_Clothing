from fastapi import APIRouter, status ,Depends,Body

from app.controllers.product_controller import (
    create_product_controller,
    get_all_products_controller,
    get_product_by_id_controller,
    update_product_controller,
    delete_product_controller,
    toggle_product_publish_controller
)
from app.schemas.product_schema import (
    ProductCreate,
    ProductResponse,
    ProductListQuery,
    ProductListResponse,
    ProductUpdate
)

router = APIRouter(prefix="/products", tags=["Products"])


@router.post(
    "/",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(product: ProductCreate):
    return await create_product_controller(product)

# Get all products
@router.get(
    "/",
    response_model=ProductListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_all_products(query: ProductListQuery = Depends()):
    return await get_all_products_controller(query)

# get by id 
@router.get("/{product_id}", response_model=ProductResponse)
async def get_product_by_id(product_id: str):
    return await get_product_by_id_controller(product_id)

# update product 
@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    product: ProductUpdate
):
    return await update_product_controller(product_id, product)

# delete 
@router.delete("/{product_id}")
async def delete_product(product_id: str):
    return await delete_product_controller(product_id)

# toogle publish 
@router.patch("/{product_id}/toggle-publish", response_model=ProductResponse)
async def toggle_product_publish(product_id: str):
    return await toggle_product_publish_controller(product_id)