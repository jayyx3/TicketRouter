from __future__ import annotations

from datetime import date
from typing import Any

from account_briefs.summary import summarize_account


def run_briefs_case(
    input_data: dict[str, Any],
):
    """
    Write an account brief through the same Python function used by the application.
    """

    account_id = input_data["account_id"]

    days = int(
        input_data.get(
            "days",
            90,
        )
    )

    analysis_date = input_data.get(
        "analysis_date"
    )

    if isinstance(
        analysis_date,
        str,
    ):
        analysis_date = date.fromisoformat(
            analysis_date
        )

    return summarize_account(
        account_id=account_id,
        days=days,
        analysis_date=analysis_date,
    )