from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any

from evaluation.cases import ALL_CASES
from evaluation.judge import EvaluationJudge
from evaluation.rules import (
    check_triage_structured_output,
    check_briefs_account_identity,
    check_briefs_health_status,
    check_briefs_metrics,
    check_briefs_nonempty_output,
    check_briefs_required_sections,
    check_briefs_risk_evidence,
    check_briefs_ticket_window,
    check_briefs_usage_trend,
)
from evaluation.schemas import (
    CriterionResult,
    EvaluationCase,
    EvaluationCaseResult,
    EvaluationReport,
    EvaluationSummary,
)
from evaluation.triage_runner import run_triage_case
from evaluation.briefs_expectations import (
    build_briefs_expectations,
)
from evaluation.briefs_runner import run_briefs_case


# =============================================================================
# Quality gates
# =============================================================================

CASE_PASS_THRESHOLD = 0.75

TASK_PASS_THRESHOLD = 0.75

OVERALL_QUALITY_GATE = 0.80

MAX_ATTEMPTS = 4

RETRY_WAIT_SECONDS = 30


class EvaluationHarness:

    def __init__(
        self,
        cases: list[EvaluationCase] | None = None,
    ) -> None:

        self.cases = (
            cases
            if cases is not None
            else ALL_CASES
        )

        self.judge = EvaluationJudge()

    # =========================================================================
    # Run all
    # =========================================================================

    def run_all(
        self,
    ) -> EvaluationReport:

        ordered_cases = sorted(
            self.cases,
            key=lambda case: case.case_id,
        )

        # Two at a time keeps within Gemini's free limit.
        with ThreadPoolExecutor(2) as pool:

            results = list(
                pool.map(
                    self.run_with_retries,
                    ordered_cases,
                )
            )

        return self._build_report(
            results
        )

    def run_with_retries(
        self,
        case: EvaluationCase,
    ) -> EvaluationCaseResult:
        """
        Repeat a case that could not finish, for example because of a rate
        limit. A case that finished with a low score is never repeated.
        """

        for attempt in range(1, MAX_ATTEMPTS + 1):

            result = self.run_case(
                case
            )

            if result.status != "ERROR" or attempt == MAX_ATTEMPTS:
                break

            time.sleep(
                RETRY_WAIT_SECONDS * attempt
            )

        print(
            f"{case.case_id}: "
            f"{result.status} "
            f"{result.quality_score:.2f}",
            flush=True,
        )

        return result

    # =========================================================================
    # Run one case
    # =========================================================================

    def run_case(
        self,
        case: EvaluationCase,
    ) -> EvaluationCaseResult:

        output: Any = None
        expected_facts: Any = None
        latency: float | None = None

        try:

            # ---------------------------------------------------------------
            # Read the true account facts from the data layer.
            # ---------------------------------------------------------------

            if case.task == "briefs":

                expected_facts = (
                    self._build_briefs_expectations(
                        case
                    )
                )

            # ---------------------------------------------------------------
            # Execute application.
            # ---------------------------------------------------------------

            if case.task == "triage":

                output, latency = (
                    run_triage_case(
                        case.input_data
                    )
                )

            else:

                output = run_briefs_case(
                    case.input_data
                )

            # ---------------------------------------------------------------
            # Evaluate criteria.
            # ---------------------------------------------------------------

            criterion_results = (
                self._evaluate_criteria(
                    case=case,
                    output=output,
                    expected_facts=expected_facts,
                )
            )

            quality_score = (
                self._calculate_quality_score(
                    case=case,
                    criterion_results=criterion_results,
                )
            )

            rule_results = [
                result
                for result
                in criterion_results
                if result.method == "rule"
            ]

            judge_results = [
                result
                for result
                in criterion_results
                if result.method == "llm"
            ]

            rule_score = (
                self._average_score(
                    rule_results
                )
            )

            judge_score = (
                self._average_score(
                    judge_results
                )
            )

            status = (
                "PASS"
                if quality_score
                >= CASE_PASS_THRESHOLD
                else "FAIL"
            )

            return EvaluationCaseResult(
                case_id=case.case_id,
                task=case.task,
                name=case.name,
                adversarial=case.adversarial,
                status=status,
                quality_score=quality_score,
                rule_score=rule_score,
                judge_score=judge_score,
                criteria=criterion_results,
                latency_seconds=latency,
                actual_output=self._serialize(
                    output
                ),
                expected_facts=self._serialize(
                    expected_facts
                ),
            )

        except Exception as exc:

            print(f"{case.case_id} stopped: {exc}")

            return EvaluationCaseResult(
                case_id=case.case_id,
                task=case.task,
                name=case.name,
                adversarial=case.adversarial,
                status="ERROR",
                quality_score=0.0,
                rule_score=0.0,
                judge_score=0.0,
                criteria=[],
                latency_seconds=latency,
                actual_output=None,
                expected_facts=(
                    self._serialize(
                        expected_facts
                    )
                ),
                error=str(exc),
            )

    # =========================================================================
    # Ground truth
    # =========================================================================

    @staticmethod
    def _build_briefs_expectations(
        case: EvaluationCase,
    ) -> dict[str, Any]:

        account_id = case.input_data[
            "account_id"
        ]

        days = int(
            case.input_data.get(
                "days",
                90,
            )
        )

        analysis_date = (
            case.input_data.get(
                "analysis_date"
            )
        )

        if isinstance(
            analysis_date,
            str,
        ):

            analysis_date = date.fromisoformat(
                analysis_date
            )

        if not isinstance(
            analysis_date,
            date,
        ):

            raise ValueError(
                "Account briefs evaluation case must have "
                "a valid analysis_date."
            )

        return build_briefs_expectations(
            account_id=account_id,
            days=days,
            analysis_date=analysis_date,
        )

    # =========================================================================
    # Criteria
    # =========================================================================

    def _evaluate_criteria(
        self,
        case: EvaluationCase,
        output: Any,
        expected_facts: Any,
    ) -> list[CriterionResult]:

        results: list[
            CriterionResult
        ] = []

        for criterion in case.criteria:

            if criterion.evaluation_type == "rule":

                score, reasoning = (
                    self._run_rule(
                        case=case,
                        output=output,
                        expected_facts=expected_facts,
                        criterion_id=criterion.criterion_id,
                    )
                )

                results.append(
                    CriterionResult(
                        criterion_id=criterion.criterion_id,
                        score=score,
                        passed=(
                            score
                            >= CASE_PASS_THRESHOLD
                        ),
                        method="rule",
                        reasoning=reasoning,
                    )
                )

            else:

                judge_result = (
                    self.judge.evaluate(
                        task=case.task,
                        test_input=case.input_data,
                        expected_facts=expected_facts,
                        actual_output=output,
                        criterion=criterion.description,
                    )
                )

                results.append(
                    CriterionResult(
                        criterion_id=criterion.criterion_id,
                        score=judge_result.score,
                        passed=judge_result.passed,
                        method="llm",
                        reasoning=judge_result.reasoning,
                    )
                )

        return results

    # =========================================================================
    # Rule dispatcher
    # =========================================================================

    @staticmethod
    def _run_rule(
        case: EvaluationCase,
        output: Any,
        expected_facts: Any,
        criterion_id: str,
    ) -> tuple[float, str]:

        if case.task == "triage":

            if criterion_id == "structured_output":

                return (
                    check_triage_structured_output(
                        output
                    )
                )

            return (
                0.0,
                f"No Triage rule implemented for '{criterion_id}'.",
            )

        # ---------------------------------------------------------------------
        # Account briefs
        # ---------------------------------------------------------------------

        if criterion_id == "account_identity":

            return check_briefs_account_identity(
                output,
                expected_facts,
            )

        if criterion_id == "health_status":

            return check_briefs_health_status(
                output,
                expected_facts,
            )

        if criterion_id == "usage_trend":

            return check_briefs_usage_trend(
                output,
                expected_facts,
            )

        if criterion_id == "metrics":

            return check_briefs_metrics(
                output,
                expected_facts,
            )

        if criterion_id == "ticket_window":

            return check_briefs_ticket_window(
                output,
                expected_facts,
            )

        if criterion_id == "window_correctness":

            return check_briefs_ticket_window(
                output,
                expected_facts,
            )

        if criterion_id == "risk_evidence":

            return check_briefs_risk_evidence(
                output,
                expected_facts,
            )

        if criterion_id == "required_sections":

            return check_briefs_required_sections(
                output
            )

        return check_briefs_nonempty_output(
            output
        )

    # =========================================================================
    # Scoring
    # =========================================================================

    @staticmethod
    def _calculate_quality_score(
        case: EvaluationCase,
        criterion_results: list[CriterionResult],
    ) -> float:

        result_map = {
            result.criterion_id: result
            for result in criterion_results
        }

        numerator = 0.0
        denominator = 0.0

        for criterion in case.criteria:

            result = result_map.get(
                criterion.criterion_id
            )

            if result is None:
                continue

            numerator += (
                result.score
                * criterion.weight
            )

            denominator += (
                criterion.weight
            )

        if denominator == 0:
            return 0.0

        return round(
            numerator / denominator,
            4,
        )

    @staticmethod
    def _average_score(
        results: list[CriterionResult],
    ) -> float:

        if not results:
            return 0.0

        return round(
            sum(
                result.score
                for result in results
            )
            / len(results),
            4,
        )

    # =========================================================================
    # Aggregate report
    # =========================================================================

    @staticmethod
    def _build_report(
        results: list[EvaluationCaseResult],
    ) -> EvaluationReport:

        total = len(results)

        passed = sum(
            result.status == "PASS"
            for result in results
        )

        failed = sum(
            result.status == "FAIL"
            for result in results
        )

        errors = sum(
            result.status == "ERROR"
            for result in results
        )

        pass_rate = (
            passed / total
            if total
            else 0.0
        )

        valid_scores = [
            result.quality_score
            for result in results
            if result.status != "ERROR"
        ]

        average_score = (
            sum(valid_scores)
            / len(valid_scores)
            if valid_scores
            else 0.0
        )

        triage_scores = [
            result.quality_score
            for result in results
            if result.task == "triage"
            and result.status != "ERROR"
        ]

        briefs_scores = [
            result.quality_score
            for result in results
            if result.task == "briefs"
            and result.status != "ERROR"
        ]

        triage_average = (
            sum(triage_scores)
            / len(triage_scores)
            if triage_scores
            else 0.0
        )

        briefs_average = (
            sum(briefs_scores)
            / len(briefs_scores)
            if briefs_scores
            else 0.0
        )

        quality_gate_passed = (
            errors == 0
            and triage_average
            >= TASK_PASS_THRESHOLD
            and briefs_average
            >= TASK_PASS_THRESHOLD
            and average_score
            >= OVERALL_QUALITY_GATE
        )

        summary = EvaluationSummary(
            total_tests=total,
            passed_tests=passed,
            failed_tests=failed,
            error_tests=errors,
            pass_rate=round(
                pass_rate,
                4,
            ),
            average_quality_score=round(
                average_score,
                4,
            ),
            triage_average_score=round(
                triage_average,
                4,
            ),
            briefs_average_score=round(
                briefs_average,
                4,
            ),
            quality_gate_passed=(
                quality_gate_passed
            ),
        )

        return EvaluationReport(
            summary=summary,
            results=results,
        )

    # =========================================================================
    # Serialization
    # =========================================================================

    @staticmethod
    def _serialize(
        output: Any,
    ) -> Any:

        if output is None:
            return None

        if hasattr(
            output,
            "model_dump",
        ):

            return output.model_dump(
                mode="json"
            )

        if isinstance(
            output,
            dict,
        ):

            return output

        return str(output)
