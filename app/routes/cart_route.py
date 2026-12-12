from fastapi import APIRouter, Depends

from app.dependency.auth_dependency import get_current_user

from app.controllers.cart_controller import (
    add_to_cart_controller,
    get_cart_controller,
    update_cart_item_controller,
    remove_cart_item_controller,
    clear_cart_controller
)

from app.schemas.cart_schema import (
    AddToCartRequest,
    UpdateCartItemRequest
)


router = APIRouter(
    prefix="/cart",
    tags=["Cart"]
)


# -----------------------------------------
# ADD PRODUCT TO CART
# -----------------------------------------

@router.post("/add")
async def add_to_cart(
    data: AddToCartRequest,
    current_user: dict = Depends(get_current_user)
):

    return await add_to_cart_controller(
        str(current_user["_id"]),
        data
    )


# -----------------------------------------
# GET CURRENT USER CART
# -----------------------------------------

@router.get("/")
async def get_cart(
    current_user: dict = Depends(get_current_user)
):

    return await get_cart_controller(
        str(current_user["_id"])
    )


# -----------------------------------------
# UPDATE CART ITEM QUANTITY
# -----------------------------------------

@router.patch("/items/{item_id}")
async def update_cart_item(
    item_id: str,
    data: UpdateCartItemRequest,
    current_user: dict = Depends(get_current_user)
):

    return await update_cart_item_controller(
        str(current_user["_id"]),
        item_id,
        data
    )


# -----------------------------------------
# REMOVE CART ITEM
# -----------------------------------------

@router.delete("/items/{item_id}")
async def remove_cart_item(
    item_id: str,
    current_user: dict = Depends(get_current_user)
):

    return await remove_cart_item_controller(
        str(current_user["_id"]),
        item_id
    )


# -----------------------------------------
# CLEAR CART
# -----------------------------------------

@router.delete("/clear")
async def clear_cart(
    current_user: dict = Depends(get_current_user)
):

    return await clear_cart_controller(
        str(current_user["_id"])
    )