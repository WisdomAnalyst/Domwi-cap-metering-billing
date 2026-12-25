import hashlib
import json
import re
from typing import Optional

from fastapi import FastAPI, Header, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app import db

app = FastAPI()

KEY_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,255}$")
SLUG_PATTERN = re.compile(r"^[a-z0-9-]{1,64}$")
COUNTER_FIELDS = ("api_calls", "input_tokens", "cached_input_tokens",
                  "output_tokens", "reasoning_tokens")


class GenerateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant_id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    api_calls: StrictInt = Field(ge=0, le=1_000_000_000)
    input_tokens: StrictInt = Field(ge=0, le=1_000_000_000)
    cached_input_tokens: StrictInt = Field(ge=0, le=1_000_000_000)
    output_tokens: StrictInt = Field(ge=0, le=1_000_000_000)
    reasoning_tokens: StrictInt = Field(ge=0, le=1_000_000_000)


def error(status: int, message: str, details=None) -> JSONResponse:
    content = {"error": message}
    if details is not None:
        content["details"] = details
    return JSONResponse(status_code=status, content=content)


@app.exception_handler(RequestValidationError)
async def invalid_body(request: Request, exc: RequestValidationError):
    # Pydantic's default is 422. The spec requires 400 for bad input.
    return error(400, "invalid request body", jsonable_encoder(exc.errors()))


def request_hash_of(body: GenerateBody) -> str:
    # Canonical form: sorted keys, no whitespace. Same logical body, same hash.
    canonical = json.dumps(body.model_dump(mode="json"),
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@app.post("/generate", status_code=201)
def generate(
    body: GenerateBody,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    # Plain `def`: psycopg is synchronous, so FastAPI runs this in a threadpool.
    if not idempotency_key or not KEY_PATTERN.match(idempotency_key):
        return error(400, "missing or malformed Idempotency-Key header")

    # Stage 2 placeholder: cost is 0 until Stage 3 adds pinned pricing.
    cost_micros = 0
    counters = {name: getattr(body, name) for name in COUNTER_FIELDS}
    request_hash = request_hash_of(body)
    snapshot = {
        "status": "recorded",
        "tenant_id": body.tenant_id,
        "counters": counters,
        "cost_micros": cost_micros,
    }

    with db.connect() as conn:
        with conn.transaction():
            tenant_id = db.find_tenant_id(conn, body.tenant_id)
            if tenant_id is None:
                return error(404, "unknown tenant")

            stored = db.insert_usage_event(
                conn,
                tenant_id=tenant_id,
                counters=counters,
                cost_micros=cost_micros,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
                status=201,
                snapshot=snapshot,
            )
            if stored is not None:
                # First request: return exactly what Postgres stored.
                return JSONResponse(status_code=201, content=stored)

            # Key already exists for this tenant. Compare the request body.
            existing = db.find_stored_request(conn, tenant_id, idempotency_key)
            if existing is None:
                return error(409, "conflicting request, retry")
            status, existing_snapshot, existing_hash = existing

            if existing_hash != request_hash:
                return error(422, "Idempotency-Key was already used with a different request body")

            # Same key, same body: replay, record nothing new.
            return JSONResponse(status_code=status, content=existing_snapshot)