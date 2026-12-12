
from fastapi import APIRouter, Depends

from app.dependency.auth_dependency import get_current_user
from app.schemas.order_shcema import CheckoutRequest

from app.controllers.order_controller import (
    checkout_order,
    get_my_orders,
    get_order_by_id,
    cancel_order
)


router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post("/checkout")
async def create_order(
    data: CheckoutRequest,
    current_user: dict = Depends(get_current_user)
):
    return await checkout_order(
        str(current_user["_id"]),
        data
    )


@router.get("/")
async def get_orders(
    current_user: dict = Depends(get_current_user)
):
    return await get_my_orders(str(current_user["_id"]))


@router.get("/{order_id}")
async def get_single_order(
    order_id: str,
    current_user: dict = Depends(get_current_user)
):
    return await get_order_by_id(
        order_id,
        str(current_user["_id"])
    )


@router.patch("/{order_id}/cancel")
async def cancel_customer_order(
    order_id: str,
    current_user: dict = Depends(get_current_user)
):
    return await cancel_order(
        order_id,
        str(current_user["_id"])
    )
