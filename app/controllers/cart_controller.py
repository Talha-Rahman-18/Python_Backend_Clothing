from datetime import datetime, timezone

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.db import db
from app.models.cart_model import CartModel, CartItemModel
from app.schemas.cart_schema import (
    AddToCartRequest,
    UpdateCartItemRequest
)


# -----------------------------------------
# HELPERS
# -----------------------------------------

def serialize_cart_id(cart: dict) -> dict:
    """Convert MongoDB ObjectIds into strings."""

    cart["_id"] = str(cart["_id"])
    cart["userId"] = str(cart["userId"])

    for item in cart.get("items", []):
        item["itemId"] = str(item["itemId"])
        item["productId"] = str(item["productId"])

    return cart


async def get_or_create_cart(user_id: ObjectId) -> dict:
    """Find the user's cart or create one."""

    cart = await db.carts.find_one({
        "userId": user_id
    })

    if cart:
        return cart

    now = datetime.now(timezone.utc)

    cart_data = CartModel(
        userId=user_id,
        createdAt=now,
        updatedAt=now
    )

    try:
        result = await db.carts.insert_one(
            cart_data.model_dump()
        )

        return await db.carts.find_one({
            "_id": result.inserted_id
        })

    except DuplicateKeyError:
        # Another request may have created the cart simultaneously.
        return await db.carts.find_one({
            "userId": user_id
        })


async def get_valid_product(
    product_id: str,
    size: str,
    color: str
) -> dict:
    """Find product and validate its availability and variant."""

    if not ObjectId.is_valid(product_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid product ID"
        )

    product = await db.products.find_one({
        "_id": ObjectId(product_id)
    })

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    if not product.get("isPublished", False):
        raise HTTPException(
            status_code=400,
            detail="This product is not available"
        )

    # Validate requested size against available product sizes.
    available_sizes = product.get("sizes", [])

    if size not in available_sizes:
        raise HTTPException(
            status_code=400,
            detail=f"Size {size} is not available"
        )

    # Support either a list of colors or one color string.
    available_colors = product.get("colors")

    if available_colors is None:
        product_color = product.get("color")
        available_colors = (
            product_color
            if isinstance(product_color, list)
            else [product_color] if product_color else []
        )

    if available_colors:
        normalized_colors = [
            str(c).strip().lower()
            for c in available_colors
        ]

        if color not in normalized_colors:
            raise HTTPException(
                status_code=400,
                detail=f"Color {color} is not available"
            )

    return product


# -----------------------------------------
# ADD TO CART
# -----------------------------------------

async def add_to_cart_controller(
    user_id: str,
    data: AddToCartRequest
):

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user ID"
        )

    user_object_id = ObjectId(user_id)

    color = data.color.strip().lower()

    product = await get_valid_product(
        data.productId,
        data.size,
        color
    )

    cart = await get_or_create_cart(user_object_id)

    # Calculate existing quantity across all variants of this product.
    # Our current product model has one global stock value.
    existing_product_quantity = sum(
        item["quantity"]
        for item in cart.get("items", [])
        if item["productId"] == product["_id"]
    )

    if existing_product_quantity + data.quantity > product.get("stock", 0):
        raise HTTPException(
            status_code=400,
            detail="Insufficient product stock"
        )

    # Check whether the exact product + size + color already exists.
    existing_item = next(
        (
            item for item in cart.get("items", [])
            if (
                item["productId"] == product["_id"]
                and item["size"] == data.size
                and item["color"] == color
            )
        ),
        None
    )

    now = datetime.now(timezone.utc)

    if existing_item:
        # Increase the existing item's quantity.
        await db.carts.update_one(
            {
                "_id": cart["_id"],
                "items.itemId": existing_item["itemId"]
            },
            {
                "$inc": {
                    "items.$.quantity": data.quantity
                },
                "$set": {
                    "updatedAt": now
                }
            }
        )

    else:
        # Add a separate cart item for a different variant.
        new_item = CartItemModel(
            productId=product["_id"],
            quantity=data.quantity,
            size=data.size,
            color=color
        )

        await db.carts.update_one(
            {"_id": cart["_id"]},
            {
                "$push": {
                    "items": new_item.model_dump()
                },
                "$set": {
                    "updatedAt": now
                }
            }
        )

    updated_cart = await db.carts.find_one({
        "_id": cart["_id"]
    })

    return {
        "message": "Product added to cart successfully",
        "cart": serialize_cart_id(updated_cart)
    }


# -----------------------------------------
# GET CURRENT USER CART
# -----------------------------------------

async def get_cart_controller(user_id: str):

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user ID"
        )

    cart = await db.carts.find_one({
        "userId": ObjectId(user_id)
    })

    if not cart:
        return {
            "items": [],
            "totalItems": 0,
            "totalPrice": 0
        }

    # Fetch current product details for every cart item.
    product_ids = list({
        item["productId"]
        for item in cart.get("items", [])
    })

    products_cursor = db.products.find({
        "_id": {"$in": product_ids}
    })

    products = await products_cursor.to_list(
        length=None
    )

    product_map = {
        product["_id"]: product
        for product in products
    }

    populated_items = []
    total_items = 0
    total_price = 0

    for item in cart.get("items", []):

        product = product_map.get(item["productId"])

        if not product:
            # Product may have been deleted after being added.
            continue

        quantity = item["quantity"]
        price = product["price"]
        line_total = price * quantity

        total_items += quantity
        total_price += line_total

        populated_items.append({
            "itemId": str(item["itemId"]),
            "productId": str(item["productId"]),
            "pName": product.get("pName"),
            "mImage": product.get("mImage"),
            "price": price,
            "quantity": quantity,
            "size": item["size"],
            "color": item["color"],
            "lineTotal": line_total
        })

    return {
        "cartId": str(cart["_id"]),
        "items": populated_items,
        "totalItems": total_items,
        "totalPrice": total_price
    }


# -----------------------------------------
# UPDATE CART ITEM QUANTITY
# -----------------------------------------

async def update_cart_item_controller(
    user_id: str,
    item_id: str,
    data: UpdateCartItemRequest
):

    if not ObjectId.is_valid(user_id) or not ObjectId.is_valid(item_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user or cart item ID"
        )

    user_object_id = ObjectId(user_id)
    item_object_id = ObjectId(item_id)

    cart = await db.carts.find_one({
        "userId": user_object_id,
        "items.itemId": item_object_id
    })

    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    item = next(
        item for item in cart["items"]
        if item["itemId"] == item_object_id
    )

    product = await db.products.find_one({
        "_id": item["productId"]
    })

    if not product or not product.get("isPublished", False):
        raise HTTPException(
            status_code=400,
            detail="Product is no longer available"
        )

    # Check total quantity across all variants of this product.
    other_variant_quantity = sum(
        cart_item["quantity"]
        for cart_item in cart["items"]
        if (
            cart_item["productId"] == item["productId"]
            and cart_item["itemId"] != item_object_id
        )
    )

    if other_variant_quantity + data.quantity > product.get("stock", 0):
        raise HTTPException(
            status_code=400,
            detail="Insufficient product stock"
        )

    await db.carts.update_one(
        {
            "_id": cart["_id"],
            "items.itemId": item_object_id
        },
        {
            "$set": {
                "items.$.quantity": data.quantity,
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )

    return {
        "message": "Cart quantity updated successfully"
    }


# -----------------------------------------
# REMOVE CART ITEM
# -----------------------------------------

async def remove_cart_item_controller(
    user_id: str,
    item_id: str
):

    if not ObjectId.is_valid(user_id) or not ObjectId.is_valid(item_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user or cart item ID"
        )

    result = await db.carts.update_one(
        {
            "userId": ObjectId(user_id),
            "items.itemId": ObjectId(item_id)
        },
        {
            "$pull": {
                "items": {
                    "itemId": ObjectId(item_id)
                }
            },
            "$set": {
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    return {
        "message": "Product removed from cart successfully"
    }


# -----------------------------------------
# CLEAR CART
# -----------------------------------------

async def clear_cart_controller(user_id: str):

    if not ObjectId.is_valid(user_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid user ID"
        )

    result = await db.carts.update_one(
        {
            "userId": ObjectId(user_id)
        },
        {
            "$set": {
                "items": [],
                "updatedAt": datetime.now(timezone.utc)
            }
        }
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Cart not found"
        )

    return {
        "message": "Cart cleared successfully"
    }