from __future__ import annotations

from evaluation.evaluator import EvaluationHarness
from evaluation.report import write_reports


def main() -> int:

    print(
        "\n"
        "============================================\n"
        " AI Evaluation Harness\n"
        "============================================\n"
    )

    print(
        "Running the triage and account brief cases...\n"
    )

    harness = EvaluationHarness()

    report = harness.run_all()

    json_path, markdown_path = (
        write_reports(
            report
        )
    )

    print(
        "\n"
        "============================================"
    )

    print(
        " Evaluation Summary"
    )

    print(
        "============================================"
    )

    print(
        f"Total tests:       "
        f"{report.summary.total_tests}"
    )

    print(
        f"Passed:            "
        f"{report.summary.passed_tests}"
    )

    print(
        f"Failed:            "
        f"{report.summary.failed_tests}"
    )

    print(
        f"Errors:            "
        f"{report.summary.error_tests}"
    )

    print(
        f"Overall score:     "
        f"{report.summary.average_quality_score:.3f}"
    )

    print(
        f"Triage score:      "
        f"{report.summary.triage_average_score:.3f}"
    )

    print(
        f"Briefs score:      "
        f"{report.summary.briefs_average_score:.3f}"
    )

    print(
        f"Pass rate:         "
        f"{report.summary.pass_rate:.1%}"
    )

    print(
        f"Quality gate:      "
        f"{'PASS' if report.summary.quality_gate_passed else 'FAIL'}"
    )

    print("")

    print(
        f"JSON report:       {json_path}"
    )

    print(
        f"Markdown report:   {markdown_path}"
    )

    print("")

    return (
        0
        if report.summary.quality_gate_passed
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(
        main()
    )