from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlmodel import Session

from app.db import engine
from app.models import Customer
from app.serialize import customer_detail, list_customers

router = APIRouter(tags=["customers"])


@router.get("/customers")
def get_customers() -> list[dict]:
    with Session(engine) as session:
        return list_customers(session)


@router.get("/customers/{customer_id}")
def get_customer(customer_id: int) -> dict:
    with Session(engine) as session:
        customer = session.get(Customer, customer_id)
        if customer is None:
            raise HTTPException(status_code=404, detail="customer not found")
        return customer_detail(session, customer)
