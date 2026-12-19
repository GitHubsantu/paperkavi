import io
import secrets
from collections.abc import AsyncIterator, Callable
from typing import Annotated, Any
from urllib.parse import quote, urlencode

import qrcode
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import Engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData

from app.core.config import Settings
from app.db.models import Order, Payment, Quote, Receipt, Shop
from app.payments import ledger
from app.payments.providers import Provider, amount
from app.portal import fields, go
from app.services import orders, shop
from app.services.shop import Problem


def context(db: Session, order: Order) -> dict[str, Any]:
    payment = ledger.find(db, order)
    receipt = (
        db.scalar(select(Receipt).where(Receipt.payment_id == payment.id)) if payment else None
    )
    return {
        "payment": payment,
        "receipt": receipt,
        "refund_key": secrets.token_hex(16),
        "manual": bool(payment and payment.provider in ledger.MANUAL),
    }


def mount(
    app: FastAPI,
    engine: Engine,
    settings: Settings,
    owner: bool,
    view: Callable[..., Response],
    holder: Callable[[Request], str],
    posted: Callable[[Request], AsyncIterator[FormData]],
    adapters: dict[str, Provider],
) -> None:
    Form = Annotated[FormData, Depends(posted)]
    write = engine.execution_options(write=True)

    if owner:

        @app.post("/admin/payments/{key}/refund")
        def refund(request: Request, key: str, form: Form) -> Response:
            data = fields(form)
            value = data.get("paise", "")
            if (
                not value.isascii()
                or not value.isdecimal()
                or len(value) > 12
                or data.get("confirm") != "yes"
            ):
                raise Problem("Confirm the completed refund and enter paise.", 422)
            with Session(write) as db, db.begin():
                shop.require(db, holder(request), True, "refund")
                order_id = ledger.refund(db, key, data.get("request", ""), int(value))
            return go("/admin/orders/" + order_id)

        @app.post("/admin/payments/{key}/reconcile")
        def verify(request: Request, key: str, form: Form) -> Response:
            with Session(engine) as db:
                shop.require(db, holder(request), True, "refund")
                payment = db.get(Payment, key)
                if not payment or payment.provider not in adapters:
                    raise Problem()
                name = payment.provider
            try:
                order_id = ledger.reconcile(engine, key, name, adapters[name])
            except (KeyError, ValueError, TypeError, AttributeError) as exc:
                raise Problem("Incomplete provider evidence.", 503) from exc
            return go("/admin/orders/" + order_id)

        @app.get("/admin/receipts/{key}")
        def receipt(request: Request, key: str) -> Response:
            with Session(engine) as db:
                shop.require(db, holder(request), True, "cash")
                record = db.get(Receipt, key)
                if not record:
                    raise Problem()
                payment = db.get_one(Payment, record.payment_id)
                order = db.get_one(Order, payment.order_id)
                return view(
                    request,
                    "receipt",
                    record=record,
                    payment=payment,
                    purchase=order,
                    shop=db.get(Shop, 1),
                    lines=orders.lines_for(db, order.quote_id),
                    quote=db.get(Quote, order.quote_id),
                    manual=payment.provider in ledger.MANUAL,
                )

        return

    @app.get("/track/{tracking}/qr")
    def qr(tracking: str) -> Response:
        with Session(engine) as db:
            order = db.scalar(
                select(Order).where(
                    Order.tracking == shop.digest(tracking), Order.expires > shop.now()
                )
            )
            current = db.get(Shop, 1)
            if (
                not settings.upi_address
                or not current
                or not current.upi
                or not order
                or order.resolution
                or order.method != "upi"
                or order.confirmed
                or order.walk_in
                or ledger.find(db, order)
            ):
                raise Problem()
            total = db.get_one(Quote, order.quote_id).total
            uri = "upi://pay?" + urlencode(
                {
                    "pa": settings.upi_address,
                    "pn": current.name,
                    "am": amount(total),
                    "cu": "INR",
                    "tn": order.pickup,
                },
                quote_via=quote,
            )
            output = io.BytesIO()
            qrcode.make(uri).save(output, format="PNG")
            return Response(output.getvalue(), media_type="image/png")

    @app.post("/orders/{key}/payments")
    def checkout(request: Request, key: str, form: Form) -> Response:
        data = fields(form)
        name = data.get("provider", "")
        if name not in adapters or data.get("sandbox") != "yes":
            raise Problem()
        result = ledger.begin(
            engine, holder(request), key, data.get("tracking", ""), name, adapters[name]
        )
        return view(request, "checkout", result=result, provider=name)

    @app.post("/api/v1/webhooks/{provider}")
    async def webhook(request: Request, provider: str) -> Response:
        if provider not in adapters:
            return JSONResponse({"error": "disabled"}, 404)
        try:
            adapter = adapters[provider]
            notice = adapter.parse(
                await request.body(),
                request.headers.get("x-razorpay-signature", ""),
                request.headers.get("x-razorpay-event-id", ""),
            )
            await run_in_threadpool(
                ledger.reconcile, engine, notice.attempt, provider, adapter, notice
            )
        except SQLAlchemyError:
            return JSONResponse({"error": "storage_unavailable"}, 503)
        except Problem as exc:
            return JSONResponse({"error": "unverified"}, exc.status)
        except (KeyError, ValueError, TypeError, AttributeError, IndexError, RecursionError):
            return JSONResponse({"error": "invalid"}, 400)
        return JSONResponse({"status": "recorded"})
