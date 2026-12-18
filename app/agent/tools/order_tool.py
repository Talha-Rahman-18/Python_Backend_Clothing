from app.controllers.order_controller import (
    checkout_order,
    get_my_orders as get_my_orders_controller,
    get_order_by_id as get_order_by_id_controller,
    cancel_order as cancel_order_controller
)

from app.schemas.order_shcema import CheckoutRequest


# 1. Place order
async def place_order(
    user_id: str,
    items: list[dict],
    shippingAddress: dict
):
    checkout_data = CheckoutRequest.model_validate({
        "items": items,
        "shippingAddress": shippingAddress
    })

    return await checkout_order(
        user_id=user_id,
        data=checkout_data
    )


# 2. Get all authenticated customer's orders
async def get_my_orders(user_id: str):
    return await get_my_orders_controller(
        user_id=user_id
    )


# 3. Get one specific order
async def get_order_details(
    user_id: str,
    order_id: str
):
    return await get_order_by_id_controller(
        order_id=order_id,
        user_id=user_id
    )


# 4. Cancel one specific order
async def cancel_order(
    user_id: str,
    order_id: str
):
    return await cancel_order_controller(
        order_id=order_id,
        user_id=user_id
    )