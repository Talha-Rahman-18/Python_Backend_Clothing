from pydantic import BaseModel, Field, ConfigDict
from bson import ObjectId
from datetime import datetime, timezone
from typing import Literal


ClothingSize = Literal["S", "M", "L", "XL", "XXL"]


class CartItemModel(BaseModel):

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    itemId: ObjectId = Field(
        default_factory=ObjectId
    )

    productId: ObjectId

    quantity: int = Field(
        ge=1
    )

    size: ClothingSize

    color: str = Field(
        min_length=1,
        max_length=50
    )


class CartModel(BaseModel):

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    userId: ObjectId

    items: list[CartItemModel] = Field(
        default_factory=list
    )

    createdAt: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updatedAt: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )