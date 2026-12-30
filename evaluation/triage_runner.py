from __future__ import annotations

import os
import time
from typing import Any

import requests
from dotenv import load_dotenv


load_dotenv()


TRIAGE_BASE_URL = os.getenv(
    "TRIAGE_BASE_URL",
    "http://127.0.0.1:8000",
)

TRIAGE_ENDPOINT = os.getenv(
    "TRIAGE_ENDPOINT",
    "/triage",
)

TRIAGE_TIMEOUT = int(
    os.getenv(
        "TRIAGE_TIMEOUT_SECONDS",
        "180",
    )
)


def run_triage_case(
    input_data: dict[str, Any],
) -> tuple[dict[str, Any], float]:
    """
    Triage a ticket through the real synchronous FastAPI endpoint.

    Returns:
        (response_json, latency_seconds)
    """

    url = (
        TRIAGE_BASE_URL.rstrip("/")
        + "/"
        + TRIAGE_ENDPOINT.lstrip("/")
    )

    start = time.perf_counter()

    try:
        response = requests.post(
            url,
            json=input_data,
            timeout=TRIAGE_TIMEOUT,
        )

        latency = (
            time.perf_counter()
            - start
        )

    except requests.RequestException as exc:
        raise RuntimeError(
            f"Triage API could not be reached at {url}: {exc}"
        ) from exc

    if not response.ok:
        raise RuntimeError(
            f"Triage API returned HTTP "
            f"{response.status_code}: "
            f"{response.text[:1000]}"
        )

    try:
        result = response.json()
    except ValueError as exc:
        raise RuntimeError(
            "Triage API did not return valid JSON."
        ) from exc

    if not isinstance(result, dict):
        raise RuntimeError(
            "Triage API response must be a JSON object."
        )

    return result, latency