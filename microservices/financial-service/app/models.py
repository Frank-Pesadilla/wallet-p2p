from decimal import Decimal

from pydantic import BaseModel, Field, field_validator


class TransferRequest(BaseModel):
    sender_id: int = Field(..., gt=0)
    receiver_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0)

    @field_validator("amount")
    @classmethod
    def validate_amount_precision(cls, value: Decimal) -> Decimal:
        return value.quantize(Decimal("0.000001"))


class TransferResponse(BaseModel):
    transaction_id: str
    sender_id: int
    receiver_id: int
    amount: str
    status: str
