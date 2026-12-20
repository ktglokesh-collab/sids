"""Structured logging, Request-ID correlation, and runtime telemetry for ResolveIQ."""

import json
import logging
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("resolveiq")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)


def log_event(event: str, level: str = "INFO", **fields) -> None:
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        **fields,
    }
    msg = json.dumps(payload, default=str)
    if level == "ERROR":
        logger.error(msg)
    elif level == "WARNING":
        logger.warning(msg)
    else:
        logger.info(msg)


class RuntimeMetrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at_utc = datetime.now(timezone.utc).isoformat()
        self.requests_total = 0
        self.errors_4xx = 0
        self.errors_5xx = 0
        self.latencies_ms: deque[float] = deque(maxlen=500)

    def record(self, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self.requests_total += 1
            if 400 <= status_code < 500:
                self.errors_4xx += 1
            elif status_code >= 500:
                self.errors_5xx += 1
            self.latencies_ms.append(round(duration_ms, 2))

    def snapshot(self) -> dict:
        with self._lock:
            lats = sorted(self.latencies_ms)
            n = len(lats)
            avg = round(sum(lats) / n, 2) if n else 0.0
            p95 = lats[min(n - 1, int(n * 0.95))] if n else 0.0
            return {
                "started_at_utc": self.started_at_utc,
                "requests_total": self.requests_total,
                "errors_4xx": self.errors_4xx,
                "errors_5xx": self.errors_5xx,
                "avg_latency_ms": avg,
                "p95_latency_ms": p95,
            }


runtime_metrics = RuntimeMetrics()


def install_observability(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_and_timing(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.state.request_id = req_id
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            dur_ms = (time.perf_counter() - t0) * 1000.0
            runtime_metrics.record(500, dur_ms)
            log_event(
                "http_unhandled_error",
                level="ERROR",
                request_id=req_id,
                method=request.method,
                path=request.url.path,
                error=str(exc),
                duration_ms=round(dur_ms, 2),
            )
            return JSONResponse(
                status_code=500,
                content={
                    "detail": "Internal Server Error",
                    "error": {
                        "code": "INTERNAL_ERROR",
                        "message": "Unexpected server error.",
                        "request_id": req_id,
                    },
                },
                headers={"X-Request-ID": req_id},
            )
        dur_ms = (time.perf_counter() - t0) * 1000.0
        runtime_metrics.record(response.status_code, dur_ms)
        response.headers["X-Request-ID"] = req_id
        return response

    @app.exception_handler(HTTPException)
    async def canonical_http_error(request: Request, exc: HTTPException):
        req_id = getattr(request.state, "request_id", uuid.uuid4().hex[:16])
        code_map = {
            400: "VALIDATION_ERROR",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
        }
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": exc.detail,
                "error": {
                    "code": code_map.get(exc.status_code, f"HTTP_{exc.status_code}"),
                    "message": str(exc.detail),
                    "request_id": req_id,
                },
            },
            headers={"X-Request-ID": req_id},
        )
