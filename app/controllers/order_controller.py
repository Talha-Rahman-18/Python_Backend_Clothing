
from bson import ObjectId
from fastapi import HTTPException
from pymongo import ReturnDocument

from app.db import db, client
from app.models.order_model import OrderModel, OrderItemModel, ShippingAddressModel


orders_collection = db.orders
carts_collection = db.carts
products_collection = db.products

SHIPPING_COST = 5.0


def serialize_order(order: dict) -> dict:
    """Convert MongoDB ObjectIds into strings for API responses."""
    order["id"] = str(order.pop("_id"))
    order["userId"] = str(order["userId"])

    for item in order["items"]:
        item["productId"] = str(item["productId"])

    return order


def get_product_colors(product: dict) -> list[str]:
    """Support either a colors array or a single color field."""
    colors = product.get("colors")

    if isinstance(colors, list):
        return [str(color).lower() for color in colors]

    color = product.get("color")
    return [str(color).lower()] if color else []


# make order 

async def checkout_order(user_id: str, data):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")

    user_object_id = ObjectId(user_id)

    async with client.start_session() as session:
        async with await session.start_transaction():

            order_items = []
            requested_stock = {}
            subtotal = 0.0

            # 1. Validate every requested item.
            for item in data.items:

                if not ObjectId.is_valid(item.productId):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid product ID"
                    )

                product_id = ObjectId(item.productId)
                quantity = item.quantity
                size = item.size
                color = item.color.strip().lower()

                product = await products_collection.find_one(
                    {
                        "_id": product_id,
                        "isPublished": True
                    },
                    session=session
                )

                if not product:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Product {item.productId} not found or unavailable"
                    )

                # Validate size.
                if size not in product.get("sizes", []):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Size {size} is unavailable for {product['pName']}"
                    )

                # Validate color.
                available_colors = product.get("colors")

                if isinstance(available_colors, list):
                    available_colors = [
                        str(c).lower() for c in available_colors
                    ]
                else:
                    available_colors = [
                        str(product.get("color", "")).lower()
                    ]

                if color not in available_colors:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Color {color} is unavailable for {product['pName']}"
                    )

                # Aggregate stock if the same product appears more than once.
                requested_stock[product_id] = (
                    requested_stock.get(product_id, 0) + quantity
                )

                # Always use the database price.
                price = float(product["price"])
                item_subtotal = round(price * quantity, 2)
                subtotal += item_subtotal

                order_items.append(
                    OrderItemModel(
                        productId=product_id,
                        pName=product["pName"],
                        mImage=product.get("mImage", ""),
                        price=price,
                        quantity=quantity,
                        size=size,
                        color=color,
                        subtotal=item_subtotal
                    )
                )

            # 2. Atomically decrease stock.
            # Stock will never become negative.
            for product_id, quantity in requested_stock.items():

                result = await products_collection.update_one(
                    {
                        "_id": product_id,
                        "isPublished": True,
                        "stock": {"$gte": quantity}
                    },
                    {
                        "$inc": {"stock": -quantity}
                    },
                    session=session
                )

                if result.modified_count != 1:
                    raise HTTPException(
                        status_code=400,
                        detail="Insufficient stock. Please check product availability."
                    )

            # 3. Calculate order amount on the backend.
            subtotal = round(subtotal, 2)
            total_amount = round(subtotal + SHIPPING_COST, 2)

            # 4. Create the order.
            order = OrderModel(
                userId=user_object_id,
                items=order_items,
                shippingAddress=ShippingAddressModel(
                    **data.shippingAddress.model_dump()
                ),
                paymentMethod="COD",
                paymentStatus="pending",
                orderStatus="pending",
                subtotal=subtotal,
                shippingCost=SHIPPING_COST,
                totalAmount=total_amount
            )

            order_data = order.model_dump()

            result = await orders_collection.insert_one(
                order_data,
                session=session
            )

            # 5. Optional cart cleanup.
            # If this is Buy Now and no matching cart item exists,
            # the cart is left unchanged.
            cart = await carts_collection.find_one(
                {"userId": user_object_id},
                session=session
            )

            if cart and cart.get("items"):

                remaining_items = list(cart["items"])

                # Subtract only the purchased quantity from matching
                # product + size + color cart lines.
                for purchased_item in data.items:

                    purchased_product_id = ObjectId(
                        purchased_item.productId
                    )
                    purchased_size = purchased_item.size
                    purchased_color = purchased_item.color.strip().lower()
                    quantity_to_remove = purchased_item.quantity

                    for cart_item in remaining_items[:]:

                        same_variant = (
                            cart_item["productId"] == purchased_product_id
                            and cart_item["size"] == purchased_size
                            and str(cart_item["color"]).lower() == purchased_color
                        )

                        if not same_variant:
                            continue

                        if quantity_to_remove <= 0:
                            break

                        cart_quantity = cart_item["quantity"]

                        if cart_quantity <= quantity_to_remove:
                            quantity_to_remove -= cart_quantity
                            remaining_items.remove(cart_item)
                        else:
                            cart_item["quantity"] -= quantity_to_remove
                            quantity_to_remove = 0

                await carts_collection.update_one(
                    {"_id": cart["_id"]},
                    {
                        "$set": {
                            "items": remaining_items,
                            "updatedAt": order.updatedAt
                        }
                    },
                    session=session
                )

            # 6. Return the created order.
            saved_order = await orders_collection.find_one(
                {"_id": result.inserted_id},
                session=session
            )

            return serialize_order(saved_order)


# get user order 
async def get_my_orders(user_id: str):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")

    cursor = orders_collection.find(
        {"userId": ObjectId(user_id)}
    ).sort("createdAt", -1)

    orders = await cursor.to_list(length=100)

    return [serialize_order(order) for order in orders]


# get order by id 
async def get_order_by_id(order_id: str, user_id: str):
    if not ObjectId.is_valid(order_id):
        raise HTTPException(status_code=400, detail="Invalid order ID")

    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")

    order = await orders_collection.find_one({
        "_id": ObjectId(order_id),
        "userId": ObjectId(user_id)
    })

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return serialize_order(order)


# cacel order 
async def cancel_order(order_id: str, user_id: str):
    if not ObjectId.is_valid(order_id):
        raise HTTPException(status_code=400, detail="Invalid order ID")

    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")

    order_object_id = ObjectId(order_id)
    user_object_id = ObjectId(user_id)

    async with client.start_session() as session:
        async with await session.start_transaction():

            # Only a pending order belonging to this user can be cancelled.
            # This conditional update also prevents double stock restoration.
            order = await orders_collection.find_one_and_update(
                {
                    "_id": order_object_id,
                    "userId": user_object_id,
                    "orderStatus": "pending"
                },
                {
                    "$set": {
                        "orderStatus": "cancelled"
                    },
                    "$currentDate": {
                        "updatedAt": True
                    }
                },
                return_document=ReturnDocument.AFTER,
                session=session
            )

            if not order:
                raise HTTPException(
                    status_code=400,
                    detail="Order not found or it can no longer be cancelled"
                )

            # Restore stock. Aggregate quantities in case the same product
            # appears in multiple order items.
            restore_stock = {}

            for item in order["items"]:
                product_id = item["productId"]
                restore_stock[product_id] = (
                    restore_stock.get(product_id, 0) + item["quantity"]
                )

            for product_id, quantity in restore_stock.items():
                await products_collection.update_one(
                    {"_id": product_id},
                    {
                        "$inc": {"stock": quantity}
                    },
                    session=session
                )

            return serialize_order(order)
