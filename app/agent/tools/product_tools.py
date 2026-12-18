from app.schemas.product_schema import ProductListQuery
from app.controllers.product_controller import (
    get_all_products_controller
)


async def search_products(
    pName: str | None = None,
    category: str | None = None,
    subCategory: str | None = None,
    gender: str | None = None,
    color: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    sort_by: str = "pName",
    sort_order: str = "asc",
):
    query = ProductListQuery(
        pName=pName,
        category=category,
        subCategory=subCategory,
        gender=gender,
        color=color,
        min_price=min_price,
        max_price=max_price,
        isPublished=True,
        page=1,
        limit=5,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    result = await get_all_products_controller(query)

    products = [
        {
            "id": product.id,
            "pName": product.pName,
            "description": product.description,
            "mImage": product.mImage,
            "price": product.price,
            "color": product.color,
            "sizes": [
                size.value if hasattr(size, "value") else size
                for size in product.sizes
            ],
            "stock": product.stock,
            "category": product.category,
            "subCategory": product.subCategory,
            "gender": (
                result_gender.value
                if hasattr((result_gender := product.gender), "value")
                else result_gender
            ),
        }
        for product in result.products
    ]

    if not products:
        return {
        "success": True,
        "found": False,
        "total": 0,
        "message": "No matching published products were found.",
        "products": []
    }

    return {
        "success": True,
        "found": True,
        "total": result.total,
        "products": products,
    }