import re
from typing import Literal, Optional

from fastapi import FastAPI, Header, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app import db

app = FastAPI()

KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,255}$")
SLUG_PATTERN = re.compile(r"^[a-z0-9-]{1,64}$")


class GenerateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usage_type: Literal["api_calls", "ai_tokens"]
    quantity: StrictInt = Field(gt=0, le=1_000_000)


def error(status: int, message: str, details=None) -> JSONResponse:
    content = {"error": message}
    if details is not None:
        content["details"] = details
    return JSONResponse(status_code=status, content=content)


@app.exception_handler(RequestValidationError)
async def invalid_body(request: Request, exc: RequestValidationError):
    # Pydantic's default is 422. The spec requires 400 for bad input.
    return error(400, "invalid request body", jsonable_encoder(exc.errors()))


@app.post("/generate", status_code=201)
def generate(
    body: GenerateBody,
    x_tenant: Optional[str] = Header(default=None),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    # Plain `def`: psycopg is synchronous, so FastAPI runs this in a threadpool.
    if not x_tenant or not SLUG_PATTERN.match(x_tenant):
        return error(400, "missing or malformed X-Tenant header")
    if not idempotency_key or not KEY_PATTERN.match(idempotency_key):
        return error(400, "missing or malformed Idempotency-Key header")

    # Stage 2 placeholder: cost is 0 until Stage 3 adds pinned pricing.
    cost_micros = 0
    response_body = {
        "status": "recorded",
        "tenant": x_tenant,
        "usage_type": body.usage_type,
        "quantity": body.quantity,
        "cost_micros": cost_micros,
    }

    with db.connect() as conn:
        with conn.transaction():
            tenant_id = db.find_tenant_id(conn, x_tenant)
            if tenant_id is None:
                return error(404, "unknown tenant")

            # Returns the stored body if this request created the row, else None.
            stored_body = db.insert_usage_event(
                conn,
                tenant_id=tenant_id,
                usage_type=body.usage_type,
                quantity=body.quantity,
                cost_micros=cost_micros,
                idempotency_key=idempotency_key,
                status=201,
                body=response_body,
            )
            if stored_body is not None:
                # First request: return exactly what Postgres stored.
                return JSONResponse(status_code=201, content=stored_body)

            # Duplicate: replay the stored response, record nothing new.
            replay = db.find_stored_response(conn, tenant_id, idempotency_key)
            if replay is None:
                # Should not happen after a conflict on a committed row.
                return error(409, "conflicting request, retry")
            status, stored = replay
            return JSONResponse(status_code=status, content=stored)