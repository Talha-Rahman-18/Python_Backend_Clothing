from pydantic import BaseModel, Field
from typing import Literal


ClothingSize = Literal["S", "M", "L", "XL", "XXL"]


class AddToCartRequest(BaseModel):
    productId: str

    quantity: int = Field(
        default=1,
        ge=1
    )

    size: ClothingSize

    color: str = Field(
        min_length=1,
        max_length=50
    )


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(
        ge=1
    )