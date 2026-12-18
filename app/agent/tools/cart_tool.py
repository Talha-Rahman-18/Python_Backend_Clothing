from app.controllers.cart_controller import (
    get_cart_controller,add_to_cart_controller,remove_cart_item_controller
)

from app.schemas.cart_schema import AddToCartRequest


async def get_cart(user_id: str):

    cart = await get_cart_controller(user_id)

    return cart

async def add_to_cart(
    user_id: str,
    productId: str,
    size: str,
    color: str,
    quantity: int = 1
):
    data = AddToCartRequest(
        productId=productId,
        quantity=quantity,
        size=size,
        color=color
    )

    return await add_to_cart_controller(
        user_id,
        data
    )


async def remove_cart_item(
    user_id: str,
    item_id: str
):
    return await remove_cart_item_controller(
        user_id=user_id,
        item_id=item_id
    )
