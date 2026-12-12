from pydantic import BaseModel, Field
from typing import Literal


class ShippingAddress(BaseModel):

    fullName: str = Field(
        min_length=2,
        max_length=100
    )

    phone: str = Field(
        min_length=8,
        max_length=20
    )

    address: str = Field(
        min_length=2,
        max_length=500
    )

class CheckoutItem(BaseModel):
    productId: str
    quantity: int = Field(default=1, ge=1)
    size: Literal["S", "M", "L", "XL", "XXL"]
    color: str = Field(min_length=1, max_length=50)


class CheckoutRequest(BaseModel):
    items: list[CheckoutItem] = Field(min_length=1)
    shippingAddress: ShippingAddress


class OrderItemResponse(BaseModel):

    productId: str
    pName: str
    mImage: str
    price: float
    quantity: int
    size: str
    color: str
    subtotal: float


class OrderResponse(BaseModel):

    id: str
    userId: str

    items: list[OrderItemResponse]

    shippingAddress: ShippingAddress

    paymentMethod: Literal["COD"] = "COD"

    paymentStatus: Literal["pending", "paid"] = "pending"

    orderStatus: Literal[
        "pending",
        "confirmed",
        "cancelled"
    ] = "pending"

    subtotal: float
    shippingCost: float
    totalAmount: float