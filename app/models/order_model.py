from pydantic import BaseModel, Field, ConfigDict
from bson import ObjectId
from datetime import datetime, timezone
from typing import Literal


class ShippingAddressModel(BaseModel):

    fullName: str
    phone: str
    address: str


class OrderItemModel(BaseModel):

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    productId: ObjectId

    pName: str
    mImage: str

    price: float = Field(
        ge=0
    )

    quantity: int = Field(
        ge=1
    )

    size: str
    color: str

    subtotal: float = Field(
        ge=0
    )


class OrderModel(BaseModel):

    model_config = ConfigDict(
        arbitrary_types_allowed=True
    )

    userId: ObjectId

    items: list[OrderItemModel]

    shippingAddress: ShippingAddressModel

    paymentMethod: Literal["COD"] = "COD"

    paymentStatus: Literal[
        "pending",
        "paid"
    ] = "pending"

    orderStatus: Literal[
        "pending",
        "confirmed",
        "cancelled"
    ] = "pending"

    subtotal: float = Field(
        ge=0
    )

    shippingCost: float = Field(
        ge=0
    )

    totalAmount: float = Field(
        ge=0
    )

    createdAt: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updatedAt: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )