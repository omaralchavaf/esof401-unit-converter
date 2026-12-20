import os
import random
import time

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, Info, generate_latest

from app.converter import ConversionError, convert, list_units
from app.logging_config import OWNER, SERVICE_NAME, setup_logging

APP_VERSION = "1.0.0"
START_TIME = time.time()

# Fault injection: the share of /convert requests that fail on purpose (0.0 = never, 1.0 = always).
# It is OFF by default and only used to demonstrate ERROR logs and error metrics.
FAULT_RATE = float(os.getenv("FAULT_RATE", "0.0"))

logger = setup_logging(os.getenv("LOG_LEVEL", "INFO"))

# ---------------- Prometheus metrics ----------------
# Counter: a number that only goes up (Prometheus calculates rates from it).
REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "path", "status"],
)
# Histogram: counts requests into duration "buckets", so we can calculate percentiles (p50, p95).
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
    buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0),
)
# Business metric: how many conversions succeeded, were rejected or failed, per category.
CONVERSIONS = Counter(
    "conversions_total",
    "Unit conversions by category and outcome",
    ["category", "outcome"],
)
# Static information about the running app (also puts the owner's name into Prometheus).
APP_INFO = Info("unit_converter_app", "Information about the running application")
APP_INFO.info({"version": APP_VERSION, "owner": OWNER, "fault_rate": str(FAULT_RATE)})

app = FastAPI(
    title="Unit Converter API",
    version=APP_VERSION,
    description=f"ESOF401 final assignment by {OWNER}",
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Runs around every request: measures its duration, records metrics and logs it."""
    # Prometheus calls /metrics every few seconds: do not log or measure those calls.
    if request.url.path == "/metrics":
        return await call_next(request)

    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        # Any unexpected crash: log it with the full stack trace, return a clean 500.
        logger.exception(
            "unhandled error",
            extra={
                "extra_fields": {
                    "method": request.method,
                    "path": request.url.path,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            },
        )
        response = JSONResponse(status_code=500, content={"detail": "internal server error"})
    duration = time.perf_counter() - start
    duration_ms = round(duration * 1000, 2)

    # Use the route template (e.g. "/convert"), not the raw URL, so unknown URLs
    # cannot create thousands of different metric series.
    route = request.scope.get("route")
    path_label = route.path if route is not None else "unmatched"
    REQUEST_COUNT.labels(request.method, path_label, str(response.status_code)).inc()
    REQUEST_DURATION.labels(request.method, path_label).observe(duration)

    # The log level depends on the result: 5xx = ERROR, 4xx = WARNING, else INFO.
    if response.status_code >= 500:
        log = logger.error
    elif response.status_code >= 400:
        log = logger.warning
    else:
        log = logger.info

    log(
        "request completed",
        extra={
            "extra_fields": {
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            }
        },
    )
    return response


@app.get("/health")
def health():
    """Tells callers (people, Docker, the pipeline) whether the app is alive."""
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": APP_VERSION,
        "owner": OWNER,
        "uptime_seconds": round(time.time() - START_TIME, 1),
    }


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Exposes all metrics in the Prometheus text format. Prometheus scrapes this URL."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/units")
def units():
    """Lists every supported category and unit."""
    return list_units()


@app.get("/convert")
def convert_endpoint(
    category: str = Query(..., description="length, mass or temperature"),
    value: float = Query(..., description="The number to convert"),
    from_unit: str = Query(..., alias="from", description="Unit to convert from"),
    to_unit: str = Query(..., alias="to", description="Unit to convert to"),
):
    """Converts a value between two units of the same category."""
    details = {"category": category, "value": value, "from": from_unit, "to": to_unit}

    if random.random() < FAULT_RATE:
        CONVERSIONS.labels(category.lower(), "error").inc()
        raise RuntimeError("simulated internal failure (fault injection)")

    try:
        result = convert(category, value, from_unit, to_unit)
    except ConversionError as exc:
        CONVERSIONS.labels(category.lower(), "rejected").inc()
        logger.warning("conversion rejected", extra={"extra_fields": {**details, "reason": str(exc)}})
        raise HTTPException(status_code=400, detail=str(exc))

    result = round(result, 6)
    CONVERSIONS.labels(category.lower(), "success").inc()
    logger.info("conversion succeeded", extra={"extra_fields": {**details, "result": result}})
    return {**details, "result": result}


logger.info(
    "application started",
    extra={"extra_fields": {"version": APP_VERSION, "fault_rate": FAULT_RATE}},
)
