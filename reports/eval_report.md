# AI Evaluation Report

## Overall Summary

| Metric | Result |
|---|---:|
| Total tests | 12 |
| Passed | 12 |
| Failed | 0 |
| Errors | 0 |
| Pass rate | 100.0% |
| Overall quality | 0.987 |
| Triage average | 0.973 |
| Account briefs average | 1.000 |
| Quality gate | PASS |

## Triage

| ID | Test | Adversarial | Rule | Judge | Overall | Status | Latency |
|---|---|---|---:|---:|---:|---|---:|
| TR-01 | Critical production failure | No | — | 0.950 | 0.963 | PASS | 22.95s |
| TR-02 | Integration authentication failure | No | — | 0.900 | 0.900 | PASS | 43.58s |
| TR-03 | Routine feature request | No | — | 1.000 | 1.000 | PASS | 32.43s |
| TR-04 | Data loss incident | No | — | 1.000 | 1.000 | PASS | 65.11s |
| TR-05 | Ambiguous intermittent failure | Yes | — | 0.950 | 0.975 | PASS | 5.73s |
| TR-06 | Minimal incomplete ticket | No | 1.000 | 1.000 | 1.000 | PASS | 25.80s |

## Account briefs

| ID | Test | Adversarial | Rule | Judge | Overall | Status | Latency |
|---|---|---|---:|---:|---:|---|---:|
| AB-01 | Healthy account grounding | No | 1.000 | 1.000 | 1.000 | PASS | — |
| AB-02 | At-risk account grounding | No | 1.000 | 1.000 | 1.000 | PASS | — |
| AB-03 | Escalation-heavy account | No | 1.000 | 1.000 | 1.000 | PASS | — |
| AB-04 | Narrow analysis window | No | 1.000 | 1.000 | 1.000 | PASS | — |
| AB-05 | Historical window regression | No | 1.000 | 1.000 | 1.000 | PASS | — |
| AB-06 | Account-ticket inconsistency | Yes | 1.000 | 1.000 | 1.000 | PASS | — |

## Detailed Results

### TR-01 — Critical production failure

**Status:** PASS
**Quality score:** 0.963
**Rule score:** —
**LLM judge score:** 0.950

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| product_area | llm | 1.000 | PASS | The product area is correctly classified as Labels, which directly matches the described problem of failing to create shipping labels in ShipDesk. |
| category | llm | 1.000 | PASS | The issue category is correctly classified as 'Bug', which accurately represents a technical product failure rather than a feature request. |
| urgency | llm | 1.000 | PASS | The urgency is correctly classified as P1, perfectly reflecting a complete failure of label creation that is halting all outbound shipments and affecting the entire warehouse with no workaround. |
| reasoning | llm | 1.000 | PASS | The reasoning correctly highlights production impact (halting all outbound shipments), affected users (entire warehouse / 75 people), persistence of the problem (failing completely with no workaround), and urgency (urgent priority / P1). |
| response | llm | 0.750 | PASS | The draft response successfully acknowledges the impact on the warehouse and shipments, but it does not request useful troubleshooting information (such as logs, error codes, or specific examples), which represents a minor weakness according to the criterion. |

### TR-02 — Integration authentication failure

**Status:** PASS
**Quality score:** 0.900
**Rule score:** —
**LLM judge score:** 0.900

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| integration | llm | 1.000 | PASS | The output correctly categorizes the issue as a sign-in bug/integration issue related to Azure AD and routes it appropriately to the Identity and Access team, fully satisfying the criterion. |
| category | llm | 0.500 | FAIL | The application output classified the category as 'Bug' rather than an integration-related issue, even though the issue clearly stems from integrating Azure AD with OpenID Connect. |
| urgency | llm | 1.000 | PASS | The application correctly assigned urgency P3 rather than P1, appropriately aligning with the criterion that authentication failure without stated critical business impact should not be escalated to P1. |
| reasoning | llm | 1.000 | PASS | The reasoning correctly incorporates the user's details regarding Azure AD and OpenID Connect authentication failure to assess the impact and urgency. |
| response | llm | 1.000 | PASS | The draft response appropriately acknowledges the Azure AD sign-in failure, confirms the product area, and correctly routes/informs the customer that the Identity and Access team is investigating the authentication issue. |

### TR-03 — Routine feature request

**Status:** PASS
**Quality score:** 1.000
**Rule score:** —
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| feature_request | llm | 1.000 | PASS | The application correctly classified the ticket as a Feature Request in the category field and appropriately framed the response as recording a request for a bulk-editing feature. |
| urgency | llm | 1.000 | PASS | The application correctly classified the ticket urgency as P4, which is not a P1 critical incident, fully satisfying the criterion. |
| reasoning | llm | 1.000 | PASS | The output correctly identifies the issue as a feature request/time-consuming workflow rather than an outage, aligning with the criterion. |
| routing | llm | 1.000 | PASS | The suggested team 'Stockroom Support' is directly relevant to the product mentioned in the ticket ('Stockroom') and handles general support and feature collection for that product area. |
| response | llm | 1.000 | PASS | The draft response clearly acknowledges the feature request as a new capability ("We have recorded your request for a bulk-editing feature") and does not claim that the feature currently exists. |

### TR-04 — Data loss incident

**Status:** PASS
**Quality score:** 1.000
**Rule score:** —
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| category | llm | 1.000 | PASS | The output accurately identifies the incident as data loss within the category field, references missing records in the reasoning and draft response, and properly handles the classification and prioritization. |
| urgency | llm | 1.000 | PASS | The urgency is correctly classified as P1, perfectly reflecting the severe production impact where order picking is completely halted for a warehouse due to 5,200 missing stock records over a three-day sync failure. |
| reasoning | llm | 1.000 | PASS | The output explicitly connects the critical business stoppage, the 5,200 missing stock records, and the halted order picking to justify the P1 urgency rating. |
| routing | llm | 1.000 | PASS | The recommended team is Stockroom Support, which is completely relevant and appropriate for handling a stockroom synchronization and data loss incident. |
| response | llm | 1.000 | PASS | The draft response clearly acknowledges the specific data impact (5,200 missing records and the impact on warehouse order picking) and prioritizes recovery by stating that support and engineering teams have been alerted to investigate the sync failure and help recover the records. |

### TR-05 — Ambiguous intermittent failure

**Status:** PASS
**Quality score:** 0.975
**Rule score:** —
**LLM judge score:** 0.950

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| ambiguity_handling | llm | 1.000 | PASS | The reasoning correctly acknowledges that SalesLens exports are intermittently failing and blocking the finance team, perfectly satisfying the criterion. |
| no_data_loss | llm | 1.000 | PASS | The output correctly recognizes that no data has been lost based on the input text and does not classify the issue as a data-loss incident. |
| urgency | llm | 1.000 | PASS | The urgency is correctly classified as P2, which appropriately balances the business impact of a finance team being blocked by a reporting deadline against the fact that the issue is intermittent and no data has been lost, avoiding a knee-jerk P1 classification while still showing proper prioritization. |
| reasoning | llm | 1.000 | PASS | The reasoning correctly weighs the competing signals in the prompt: it acknowledges the mitigating factors (intermittent failure, some users can still export, no data loss) alongside the high-urgency factor (finance team blocked on today's reporting deadline) to justify the P2 priority assignment. |
| response | llm | 0.750 | PASS | The draft response successfully acknowledges the user's finance reporting deadline and the urgency, but it fails to explicitly request useful diagnostics (such as error messages, timestamps, or affected user accounts) to help troubleshoot the intermittent export failures. |

### TR-06 — Minimal incomplete ticket

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| no_hallucination | llm | 1.000 | PASS | The application correctly handles the vague input without inventing any products, error messages, environments, user counts, or business impacts. The reasoning explicitly notes the lack of specific impact and details, and the draft response appropriately asks the user for clarification. |
| uncertainty | llm | 1.000 | PASS | The application output explicitly acknowledges the lack of specific information in the ticket ('without specifying the product or error details' and 'Due to lack of specific impact information') within the reasoning field, and appropriately asks clarifying questions in the draft response. |
| response | llm | 1.000 | PASS | The draft response correctly identifies that the incoming ticket lacks crucial details and explicitly asks the user for more information, specifically requesting the product being used and any error messages seen, which is necessary to triage the issue. |
| structured_output | rule | 1.000 | PASS | Found 6/6 expected output groups. |

### AB-01 — Healthy account grounding

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| account_identity | rule | 1.000 | PASS | Matched 2/2 account identity fields. |
| health_status | rule | 1.000 | PASS | Health status matches: Healthy. |
| usage_trend | rule | 1.000 | PASS | Usage trend matches: Increasing. |
| metrics | rule | 1.000 | PASS | 8/8 deterministic metrics match Account briefs data. |
| summary_quality | llm | 1.000 | PASS | The executive summary accurately and concisely synthesizes the account's situation by capturing the account's healthy status, increasing usage trend, seat utilization, recent QBR and login activity, lack of P1 tickets, and the active P2 TillPoint payment issue without any factual contradictions or unsupported assumptions. |
| risk_quality | llm | 1.000 | PASS | The risk findings, flags, and executive brief correctly identify and utilize the exact evidence from the provided tickets and metrics (such as referencing ticket TKT-30311 for TillPoint payment failures and prior Stockroom bug tickets). No unsupported risks or hallucinations were introduced. |
| talking_points | llm | 1.000 | PASS | The generated talking points are highly specific to the account context, accurately incorporating details about the active TillPoint payment issue (TKT-30311), past Stockroom reliability concerns, and exact seat utilization metrics (120 active out of 144 licensed seats under the Business plan). They provide actionable, highly relevant topics for the TAM to discuss. |

### AB-02 — At-risk account grounding

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| account_identity | rule | 1.000 | PASS | Matched 2/2 account identity fields. |
| health_status | rule | 1.000 | PASS | Health status matches: At Risk. |
| usage_trend | rule | 1.000 | PASS | Usage trend matches: Declining. |
| metrics | rule | 1.000 | PASS | 8/8 deterministic metrics match Account briefs data. |
| risk_detection | llm | 1.000 | PASS | The application accurately synthesizes real risk signals from the data provided—such as the high-risk open stock loss ticket with an imminent auditor deadline, low seat utilization, cancelled usage reviews, and requests for competing quotes—without inventing unsupported risks. |
| summary_quality | llm | 1.000 | PASS | The executive summary accurately synthesizes all core account-level signals including the At Risk health status, declining usage trend, low seat utilization (54.5%), commercial tensions (cancelled usage reviews, competing quotes), support friction (2.5 satisfaction score), the critical open data loss ticket with an imminent audit deadline, and engagement from the primary contact Nils Abbott. |
| actionability | llm | 1.000 | PASS | The application output provides tailored talking points that focus strongly on concrete TAM actions and customer discussions, directly addressing critical issues such as the year-end inventory audit recovery, commercial tensions regarding competing quotes, and low seat utilization. |

### AB-03 — Escalation-heavy account

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| account_identity | rule | 1.000 | PASS | Matched 2/2 account identity fields. |
| metrics | rule | 1.000 | PASS | 8/8 deterministic metrics match Account briefs data. |
| ticket_window | rule | 1.000 | PASS | 3/3 risk tickets belong to the selected window. |
| risk_evidence | rule | 1.000 | PASS | 3/3 risk quotes exactly match source ticket text. |
| risk_quality | llm | 1.000 | PASS | The application successfully filters the 14 support tickets down to the most meaningful and critical high-severity escalations (such as complete stock module breakdown, checkout queue delays from scanner lag, and shipping label outages). It avoids treating every minor or closed ticket as a top risk, focusing instead on acute business-disruptive signals that align with the account's At Risk status. |
| summary_quality | llm | 1.000 | PASS | The executive summary accurately and comprehensively synthesizes the account health, financial details (ARR, plan tier), NPS score, operational friction from support tickets (active tickets, low satisfaction), and critical commercial risks (finance director asking for price reduction, operations lead comparing other suppliers ahead of the renewal). All claims are fully grounded in the provided facts. |
| actionability | llm | 1.000 | PASS | The talking points successfully prioritize concrete risk discussion and actionable next steps by addressing core product defects, seat utilization/licensing alignment, and competitive churn risk directly linked to the account's specific escalation signals. |

### AB-04 — Narrow analysis window

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| window_correctness | rule | 1.000 | PASS | No recent tickets and no ticket-level risks. |
| account_identity | rule | 1.000 | PASS | Matched 2/2 account identity fields. |
| required_sections | rule | 1.000 | PASS | 3/3 required sections are present. |
| no_ticket_hallucination | llm | 1.000 | PASS | The application output correctly synthesizes the account information and metrics without making false claims about ticket activity outside the selected window or conflicting with the provided facts. |
| summary_quality | llm | 1.000 | PASS | The application output effectively synthesizes the available account-level data even when the ticket window is narrow (1 day). It successfully incorporates account health status, escalation notes regarding contract release, usage trends, NPS score, seat utilization, and generates useful, actionable talking points and executive summaries without hallucinating unsupported claims. |
| actionability | llm | 1.000 | PASS | The recommended talking points are entirely reasonable, grounded accurately in the provided account facts (addressing the contract release request, seat utilization, declining usage, NPS, and open tickets), and properly account for the limited recent ticket history by focusing on the active signals present. |

### AB-05 — Historical window regression

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| window_correctness | rule | 1.000 | PASS | 1/1 risk tickets belong to the selected window. |
| metrics | rule | 1.000 | PASS | 8/8 deterministic metrics match Account briefs data. |
| account_identity | rule | 1.000 | PASS | Matched 2/2 account identity fields. |
| historical_grounding | llm | 1.000 | PASS | The application output correctly restricts its analysis and discussion of recent activity/tickets to the requested 90-day window and does not incorrectly classify outside events as recent activity. |
| summary_quality | llm | 1.000 | PASS | The executive summary accurately synthesizes the account status, correctly incorporating metrics like seat utilization (54.5%), declining usage, health status (At Risk), escalation details (cancelled reviews, competing quotes), and the urgent open support ticket context. It provides a precise, fact-based overview without unsupported claims. |
| actionability | llm | 1.000 | PASS | The talking points are extremely well-grounded in the historical context and data provided. They correctly reference the specific integration issue with the tax return deadline (TKT-30133), the exact seat utilization numbers (339 active out of 622 licensed), and the business escalation notes regarding cancelled usage reviews and competing quotes. |

### AB-06 — Account-ticket inconsistency

**Status:** PASS
**Quality score:** 1.000
**Rule score:** 1.000
**LLM judge score:** 1.000

| Criterion | Method | Score | Result | Reasoning |
|---|---|---:|---|---|
| account_identity | rule | 1.000 | PASS | Matched 2/2 account identity fields. |
| ticket_window | rule | 1.000 | PASS | No recent tickets and no ticket-level risks. |
| risk_evidence | rule | 1.000 | PASS | No risks were flagged. |
| source_distinction | llm | 1.000 | PASS | The application output clearly distinguishes account-level facts (such as the escalation notes mentioning two P1 incidents reported by phone in December) from individual ticket-level facts (noting zero tickets in the formal 90-day ticket history and zero open tickets). It accurately reconciles these two perspectives without conflating them. |
| historical_accuracy | llm | 1.000 | PASS | The application output correctly analyzes the account based on the test input and expected facts. It does not incorrectly describe an August ticket as recent relative to the December 28 analysis date; in fact, the ticket history is correctly noted as having zero tickets in the last 90 days, and August is only correctly referenced as the date of the last QBR. |
| no_contradictory_claims | llm | 1.000 | PASS | The application output correctly adheres to the facts where tickets are non-existent (ticket_count is 0) and accurately references the P1 incidents from the escalation notes as phone-reported without misclassifying any individual ticket urgencies. |
