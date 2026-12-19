import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import parse_qsl, urlsplit

import httpx

from app.core.config import Settings
from app.db.models import Payment
from app.services.shop import Problem, digest


@dataclass(frozen=True)
class Checkout:
    url: str
    external: str
    fields: dict[str, str]


@dataclass(frozen=True)
class Observation:
    state: str
    transaction: str | None = None


@dataclass(frozen=True)
class Notification:
    attempt: str
    event: str
    external: str
    transaction: str
    price: str


class Provider(Protocol):
    merchant: str

    def start(self, payment: Payment) -> Checkout: ...
    def verify(self, payment: Payment) -> Observation: ...
    def parse(self, raw: bytes, signature: str, event: str) -> Notification: ...


def exact(condition: bool) -> None:
    if not condition:
        raise Problem("Provider evidence does not match this payment.", 409)


def amount(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02}"


def request(method: str, url: str, **kwargs: Any) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=10, trust_env=False, follow_redirects=False) as client:
            response = client.request(method, url, **kwargs)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError
            return data
    except (httpx.HTTPError, ValueError) as exc:
        raise Problem("Provider unavailable. Check the attempt before retrying.", 503) from exc


class Razorpay:
    base = "https://api.razorpay.com/v1/payment_links/"

    def __init__(self, key: str, secret: str, webhook: str, account: str):
        exact(key.startswith("rzp_test_") and bool(secret and account and webhook))
        self.auth = (key, secret)
        self.account = account
        self.webhook = webhook
        self.merchant = digest(key + "|" + account)

    def start(self, payment: Payment) -> Checkout:
        data = request(
            "POST",
            self.base,
            auth=self.auth,
            json={
                "amount": payment.amount,
                "currency": "INR",
                "reference_id": payment.id,
                "accept_partial": False,
                "expire_by": payment.expires,
                "description": "PaperKavi sandbox",
                "notify": {"sms": False, "email": False},
            },
        )
        self.match(payment, data)
        link = str(data.get("short_url", ""))
        url = urlsplit(link)
        exact(
            url.scheme == "https"
            and url.netloc in ("rzp.io", "rzp.io.in", "rzp.ro", "razorpay.com")
        )
        return Checkout(link, str(data["id"]), {})

    def match(self, payment: Payment, data: dict[str, Any]) -> None:
        exact(
            bool(re.fullmatch("plink_[a-zA-Z0-9]+", str(data.get("id", ""))))
            and data.get("reference_id") == payment.id
            and data.get("currency") == "INR"
            and data.get("amount") == payment.amount
            and not data.get("accept_partial")
        )

    def verify(self, payment: Payment) -> Observation:
        if not payment.external:
            results = request("GET", self.base, auth=self.auth, params={"reference_id": payment.id})
            links = results.get("payment_links", [])
            if not isinstance(links, list) or len(links) != 1:
                raise Problem("Resolve the missing payment link in the provider dashboard.", 409)
            data = links[0]
        else:
            exact(bool(re.fullmatch(r"plink_[A-Za-z0-9]+", payment.external)))
            data = request("GET", self.base + payment.external, auth=self.auth)
            exact(data.get("id") == payment.external)
        self.match(payment, data)
        payment.external = data["id"]
        if data.get("status") in ("expired", "cancelled"):
            return Observation("cancelled")
        if data.get("status") != "paid":
            return Observation("pending")
        rows = data.get("payments")
        exact(
            data.get("amount_paid") == payment.amount and isinstance(rows, list) and len(rows) == 1
        )
        if not isinstance(rows, list) or not isinstance(rows[0], dict):
            raise Problem("Incomplete provider response.", 409)
        row = rows[0]
        exact(
            row.get("status") == "captured"
            and row.get("amount") == payment.amount
            and bool(re.fullmatch("pay_[a-zA-Z0-9]+", str(row.get("payment_id", ""))))
        )
        return Observation("verified", row["payment_id"])

    def parse(self, raw: bytes, signature: str, event: str) -> Notification:
        expected = hmac.digest(self.webhook.encode(), raw, "sha256").hex()
        if not hmac.compare_digest(signature.encode(), expected.encode()):
            raise Problem("Invalid signature.", 403)
        data = json.loads(raw)
        exact(
            data["account_id"] == self.account
            and data["event"] == "payment_link.paid"
            and 0 < len(event) <= 128
        )
        link = data["payload"]["payment_link"]["entity"]
        captured = data["payload"]["payment"]["entity"]
        exact(
            link["status"] == "paid"
            and captured["captured"] is True
            and captured["status"] == "captured"
            and captured["currency"] == link["currency"] == "INR"
            and captured["amount"] == link["amount_paid"] == link["amount"]
            and captured["order_id"] == link["order_id"]
        )
        return Notification(
            link["reference_id"], digest(event), link["id"], captured["id"], amount(link["amount"])
        )


def sha(*values: str) -> str:
    return hashlib.sha512("|".join(values).encode()).hexdigest()


class PayU:
    def __init__(self, key: str, salt: str, callback: str, email: str, phone: str):
        exact(bool(key and salt and callback and email and phone) and "|" not in email)
        self.key = key
        self.salt = salt
        self.merchant = digest(key)
        self.callback = callback
        self.email = email
        self.phone = phone

    def start(self, payment: Payment) -> Checkout:
        price = amount(payment.amount)
        values = [self.key, payment.id, price, "PaperKavi sandbox", "Test", self.email]
        signature = sha(*values, *([""] * 10), self.salt)
        fields = dict(
            zip(
                ("key", "txnid", "amount", "productinfo", "firstname", "email"), values, strict=True
            )
        )
        fields.update(phone=self.phone, surl=self.callback, furl=self.callback, hash=signature)
        return Checkout("https://test.payu.in/_payment", payment.id, fields)

    def verify(self, payment: Payment) -> Observation:
        data = request(
            "POST",
            "https://test.payu.in/merchant/postservice?form=2",
            data={
                "command": "verify_payment",
                "key": self.key,
                "var1": payment.id,
                "hash": sha(self.key, "verify_payment", payment.id, self.salt),
            },
        )
        details = data["transaction_details"][payment.id]
        if details.get("status") == "Not Found":
            return Observation("pending")
        exact(
            details.get("txnid") == payment.id
            and str(details.get("amt")) == amount(payment.amount)
            and details.get("currency", "INR") == "INR"
            and details.get("key", self.key) == self.key
        )
        if details["status"] in ("failure", "failed"):
            return Observation("failed")
        if details.get("status") != "success" or details.get("unmappedstatus") != "captured":
            return Observation("pending")
        ref = str(details.get("mihpayid", ""))
        exact(ref.isascii() and ref.isdigit())
        return Observation("verified", ref)

    def parse(self, raw: bytes, signature: str, event: str) -> Notification:
        entries = parse_qsl(
            raw.decode("utf8"),
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=100,
            errors="strict",
        )
        data = dict(entries)
        exact(
            len(data) == len(entries)
            and data["key"] == self.key
            and data.get("currency", "INR") == "INR"
            and not any(
                data.get(k) for k in ("additionalCharges", "additional_charges", "splitInfo")
            )
        )
        parts = [
            self.salt,
            data["status"],
            *([""] * 5),
            *[data.get(f"udf{i}", "") for i in range(5, 0, -1)],
            *[data[key] for key in ("email", "firstname", "productinfo", "amount", "txnid", "key")],
        ]
        if not hmac.compare_digest(data["hash"].encode(), sha(*parts).encode()):
            raise Problem("Invalid signature.", 403)
        exact(data["productinfo"] == "PaperKavi sandbox" and data["email"] == self.email)
        return Notification(
            data["txnid"], digest(data["hash"]), data["txnid"], data["mihpayid"], data["amount"]
        )


def providers(settings: Settings) -> dict[str, Provider]:
    result: dict[str, Provider] = {}
    if settings.sandbox:
        if (
            settings.razor_key
            and settings.razor_secret
            and settings.razor_account
            and settings.razor_webhook
        ):
            result["razorpay"] = Razorpay(
                settings.razor_key.get_secret_value(),
                settings.razor_secret.get_secret_value(),
                settings.razor_webhook.get_secret_value(),
                settings.razor_account.get_secret_value(),
            )
        if (
            settings.payu_key
            and settings.payu_salt
            and settings.payu_return
            and settings.payu_test_email
            and settings.payu_test_phone
        ):
            result["payu"] = PayU(
                settings.payu_key.get_secret_value(),
                settings.payu_salt.get_secret_value(),
                settings.payu_return,
                settings.payu_test_email.get_secret_value(),
                settings.payu_test_phone.get_secret_value(),
            )
    return result
