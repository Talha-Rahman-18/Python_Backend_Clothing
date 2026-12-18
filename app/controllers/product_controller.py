from datetime import datetime, timezone
import math
from bson import ObjectId
from fastapi import HTTPException
from pymongo import ReturnDocument

from app.db import db
from app.schemas.product_schema import (
    ProductCreate,
    ProductResponse,
    ProductListQuery,
    ProductListResponse,
    ProductUpdate
)
import re


async def create_product_controller(
    product: ProductCreate,
) -> ProductResponse:

    product_data = product.model_dump()

    now = datetime.now(timezone.utc)

    product_data["createdAt"] = now
    product_data["updatedAt"] = now

    result = await db.products.insert_one(product_data)

    product_data["id"] = str(result.inserted_id)

    return ProductResponse(**product_data)

# get all products

async def get_all_products_controller(
    query: ProductListQuery,
) -> ProductListResponse:
    # 1. Build the MongoDB filter
    filters = {}

    filters["isPublished"]=True

    if query.pName:
        filters["pName"] = {
        "$regex": re.escape(query.pName.strip()),
        "$options": "i"
    }

    if query.isPublished is not None:
        filters["isPublished"] = query.isPublished

    if query.category:
        filters["category"] = query.category

    if query.subCategory:
        filters["subCategory"] = query.subCategory

    if query.gender:
        filters["gender"] = query.gender

    if query.color:
        filters["color"] = query.color


    if query.min_price is not None or query.max_price is not None:
        filters["price"] = {}

        if query.min_price is not None:
            filters["price"]["$gte"] = query.min_price

        if query.max_price is not None:
            filters["price"]["$lte"] = query.max_price

    # 2. Calculate pagination
    skip = (query.page - 1) * query.limit

    # 3. Fetch products and count matching documents
    total = await db.products.count_documents(filters)

    cursor = (
        db.products.find(filters)
        .sort(query.sort_by, 1 if query.sort_order == "asc" else -1)
        .skip(skip)
        .limit(query.limit)
    )

    documents = await cursor.to_list(length=query.limit)

    # 4. Convert MongoDB documents to API response objects
    products = []

    for document in documents:
        document["id"] = str(document.pop("_id"))
        products.append(ProductResponse(**document))

    # 5. Calculate total pages
    total_pages = math.ceil(total / query.limit)

    return ProductListResponse(
        products=products,
        total=total,
        page=query.page,
        limit=query.limit,
        total_pages=total_pages,
    )

# get by id

async def get_product_by_id_controller(product_id: str):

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

    product["id"] = str(product.pop("_id"))

    return ProductResponse(**product)

# update product 

async def update_product_controller(
    product_id: str,
    product: ProductUpdate
):
    if not ObjectId.is_valid(product_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid product ID"
        )

    update_data = product.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No update data provided"
        )

    updated_product = await db.products.find_one_and_update(
        {"_id": ObjectId(product_id)},
        {"$set": update_data},
        return_document=ReturnDocument.AFTER
    )

    if not updated_product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    updated_product["id"] = str(updated_product.pop("_id"))

    return ProductResponse(**updated_product)

# delete product 

async def delete_product_controller(product_id: str):


    if not ObjectId.is_valid(product_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid product ID"
        )

    result = await db.products.delete_one({
        "_id": ObjectId(product_id)
    })

    if result.deleted_count == 0:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return {
        "message": "Product deleted successfully"
    }

# toogle publish product 

async def toggle_product_publish_controller(product_id: str):

    if not ObjectId.is_valid(product_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid product ID"
        )

    updated_product = await db.products.find_one_and_update(
        {"_id": ObjectId(product_id)},
        [
            {
                "$set": {
                    "isPublished": {
                        "$not": [
                            {"$ifNull": ["$isPublished", False]}
                        ]
                    }
                }
            }
        ],
        return_document=ReturnDocument.AFTER
    )

    if not updated_product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    updated_product["id"] = str(updated_product.pop("_id"))

    return ProductResponse(**updated_product)