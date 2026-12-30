"""The LangGraph triage agent: its state, steps, graph and streaming API."""

from __future__ import annotations

import os
from typing import AsyncIterator, Literal, TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from utils.rate_limit import gemini_limiter

from .prompts.prompt_final_triage import FINAL_TRIAGE_PROMPT
from .prompts.prompt_retrieval_assessment import RETRIEVAL_ASSESSMENT_PROMPT
from .ranking import ticket_to_query
from .retrieval import (
    RERANK_TOP_K,
    hybrid_retrieve_and_rerank,
    knowledge_bm25,
    knowledge_vectorstore,
    merge_results,
    ticket_bm25,
    tickets_vectorstore,
)
from .schemas import (
    IssueCategory,
    KnowledgeBaseMatch,
    SimilarTicket,
    TicketInput,
    TicketStatus,
    TriageResult,
    Urgency,
)

MAX_HOPS = 3

llm = ChatGoogleGenerativeAI(
    model=os.environ.get(
        "GEMINI_LLM_MODEL"
    ),
    temperature=0,
    rate_limiter=gemini_limiter,
)

# ============================================================
# STATE
# ============================================================

class AgentState(
    TypedDict,
    total=False,
):

    ticket: TicketInput

    hop: int

    ticket_query: str

    knowledge_query: str

    historical_results: list[dict]

    knowledge_results: list[dict]

    retrieval_sufficient: bool

    missing_information: list[str]

    refined_ticket_query: str

    refined_knowledge_query: str

    retrieval_target: list[str]

    reviewed_examples: str

    final_result: TriageResult

# ============================================================
# RETRIEVAL ASSESSMENT
# ============================================================

class RetrievalAssessment(
    BaseModel
):

    sufficient: bool

    missing_information: list[str]

    refined_ticket_query: str

    refined_knowledge_query: str

    retrieval_target: list[
        Literal[
            "historical_tickets",
            "knowledge_base",
            "both",
        ]
    ]

# ============================================================
# PREPARE TICKET
# ============================================================

def prepare_ticket(
    state: AgentState,
) -> AgentState:

    ticket = state[
        "ticket"
    ]

    query = ticket_to_query(
        ticket
    )

    print(
        "\nPreparing ticket..."
    )

    return {
        "hop": 1,

        "ticket_query":
            query,

        "knowledge_query":
            query,
    }


# ============================================================
# RETRIEVE
# ============================================================

def retrieve(
    state: AgentState,
) -> AgentState:

    hop = state.get(
        "hop",
        1,
    )

    ticket_query = state.get(
        "ticket_query",
        "",
    )

    knowledge_query = state.get(
        "knowledge_query",
        "",
    )

    print(
        f"\n{'=' * 60}"
    )

    print(
        f"RETRIEVAL HOP "
        f"{hop}/{MAX_HOPS}"
    )

    print(
        f"{'=' * 60}"
    )


    # --------------------------------------------------------
    # Historical tickets
    # --------------------------------------------------------

    print(
        "\nSearching historical tickets..."
    )

    current_historical = (
        hybrid_retrieve_and_rerank(
            query=ticket_query,

            vectorstore=
                tickets_vectorstore,

            bm25_retriever=
                ticket_bm25,
        )
    )


    # --------------------------------------------------------
    # Knowledge base
    # --------------------------------------------------------

    print(
        "Searching knowledge base..."
    )

    current_knowledge = (
        hybrid_retrieve_and_rerank(
            query=knowledge_query,

            vectorstore=
                knowledge_vectorstore,

            bm25_retriever=
                knowledge_bm25,
        )
    )


    # --------------------------------------------------------
    # Previous evidence
    # --------------------------------------------------------

    # A ticket already in the history must not be evidence for itself.
    current_historical = [
        item
        for item in current_historical
        if item["metadata"].get("ticket_id") != state["ticket"].ticket_id
    ]


    previous_historical = (
        state.get(
            "historical_results",
            [],
        )
    )

    previous_knowledge = (
        state.get(
            "knowledge_results",
            [],
        )
    )


    # --------------------------------------------------------
    # IMPORTANT:
    #
    # We do NOT simply append old top-5 to new top-5.
    #
    # We merge and rerank again.
    # --------------------------------------------------------

    historical_results = (
        merge_results(
            ticket_query,

            previous_historical,

            current_historical,
        )
    )

    knowledge_results = (
        merge_results(
            knowledge_query,

            previous_knowledge,

            current_knowledge,
        )
    )


    print(
        f"Historical results: "
        f"{len(historical_results)}"
    )

    print(
        f"Knowledge results: "
        f"{len(knowledge_results)}"
    )


    # --------------------------------------------------------
    # Debug ranking
    # --------------------------------------------------------

    print(
        "\nTop historical results:"
    )

    for index, item in enumerate(
        historical_results,
        start=1,
    ):

        metadata = item[
            "metadata"
        ]

        print(
            f"{index}. "
            f"{metadata.get('ticket_id')} | "
            f"{metadata.get('product')} | "
            f"{metadata.get('product_area')} | "
            f"rerank="
            f"{item.get('rerank_score'):.4f} | "
            f"metadata="
            f"{item.get('metadata_score'):.4f} | "
            f"final="
            f"{item.get('relevance_score'):.4f}"
        )


    print(
        "\nTop knowledge-base results:"
    )

    for index, item in enumerate(
        knowledge_results,
        start=1,
    ):

        metadata = item[
            "metadata"
        ]

        print(
            f"{index}. "
            f"{metadata.get('section') or metadata.get('section_title')} | "
            f"rerank="
            f"{item.get('rerank_score'):.4f} | "
            f"metadata="
            f"{item.get('metadata_score'):.4f} | "
            f"final="
            f"{item.get('relevance_score'):.4f}"
        )


    return {
        "historical_results":
            historical_results,

        "knowledge_results":
            knowledge_results,
    }


# ============================================================
# EVIDENCE CONTEXT
# ============================================================

def build_evidence_context(
    results: list[dict],
    max_chars: int = 3000,
) -> str:

    chunks = []

    for index, result in enumerate(
        results[:RERANK_TOP_K],
        start=1,
    ):

        metadata = (
            result.get(
                "metadata",
                {},
            )
        )

        chunks.append(
            f"""
--- Evidence {index} ---

Content:
{result.get("content", "")[:max_chars]}

Metadata:
{metadata}

Relevance score:
{result.get("relevance_score")}
""".strip()
        )

    return "\n\n".join(
        chunks
    )


# ============================================================
# ASSESS EVIDENCE
# ============================================================

def assess_evidence(
    state: AgentState,
) -> AgentState:

    ticket = state[
        "ticket"
    ]

    hop = state.get(
        "hop",
        1,
    )

    historical_context = (
        build_evidence_context(
            state.get(
                "historical_results",
                [],
            )
        )
        or "No relevant historical tickets found."
    )

    knowledge_context = (
        build_evidence_context(
            state.get(
                "knowledge_results",
                [],
            )
        )
        or "No relevant knowledge-base sections found."
    )


    prompt = (
        RETRIEVAL_ASSESSMENT_PROMPT.format(
            ticket_id=
                ticket.ticket_id,

            product=
                ticket.product,

            subject=
                ticket.subject,

            body=
                ticket.body,

            historical_context=
                historical_context,

            knowledge_context=
                knowledge_context,

            hop=
                hop,

            max_hops=
                MAX_HOPS,
        )
    )


    structured_llm = (
        llm.with_structured_output(
            RetrievalAssessment
        )
    )


    assessment = (
        structured_llm.invoke(
            prompt
        )
    )


    print(
        f"\nEvidence sufficient: "
        f"{assessment.sufficient}"
    )


    return {
        "retrieval_sufficient":
            assessment.sufficient,

        "missing_information":
            assessment.missing_information,

        "refined_ticket_query":
            assessment.refined_ticket_query,

        "refined_knowledge_query":
            assessment.refined_knowledge_query,

        "retrieval_target":
            assessment.retrieval_target,
    }


# ============================================================
# CONTINUE?
# ============================================================

def should_continue(
    state: AgentState,
) -> str:

    hop = state.get(
        "hop",
        1,
    )

    sufficient = state.get(
        "retrieval_sufficient",
        False,
    )


    if sufficient:

        return "reason"


    if hop >= MAX_HOPS:

        return "reason"


    return "refine"


# ============================================================
# REFINE QUERY
# ============================================================

def refine_query(
    state: AgentState,
) -> AgentState:

    next_hop = (
        state.get(
            "hop",
            1,
        )
        + 1
    )

    print(
        f"\nPreparing retrieval hop "
        f"{next_hop}/{MAX_HOPS}..."
    )


    return {
        "hop":
            next_hop,

        "ticket_query":
            state.get(
                "refined_ticket_query",
                state.get(
                    "ticket_query",
                    "",
                ),
            ),

        "knowledge_query":
            state.get(
                "refined_knowledge_query",
                state.get(
                    "knowledge_query",
                    "",
                ),
            ),
    }


# ============================================================
# FINAL REASONING
# ============================================================

def final_reasoning(
    state: AgentState,
) -> AgentState:

    ticket = state[
        "ticket"
    ]

    hop = state.get(
        "hop",
        1,
    )


    historical_results = (
        state.get(
            "historical_results",
            [],
        )
    )

    knowledge_results = (
        state.get(
            "knowledge_results",
            [],
        )
    )


    historical_context = (
        build_evidence_context(
            historical_results,
            max_chars=2500,
        )
        or
        "No relevant historical tickets found."
    )


    knowledge_context = (
        build_evidence_context(
            knowledge_results,
            max_chars=3000,
        )
        or
        "No relevant knowledge-base sections found."
    )


    prompt = (
        FINAL_TRIAGE_PROMPT.format(
            ticket_id=
                ticket.ticket_id,

            account_id=
                ticket.account_id,

            company=
                ticket.company,

            subject=
                ticket.subject,

            body=
                ticket.body,

            product=
                ticket.product,

            plan=
                ticket.plan_tier,

            channel=
                ticket.channel,

            tags=
                ticket.tags,

            historical_context=
                historical_context,

            knowledge_context=
                knowledge_context,

            reviewed_examples=
                state.get("reviewed_examples")
                or "None yet.",

            hop=
                hop,
        )
    )


    print(
        "\nRunning final triage reasoning..."
    )


    structured_llm = (
        llm.with_structured_output(
            TriageResult
        )
    )


    result = (
        structured_llm.invoke(
            prompt
        )
    )


    # ========================================================
    # HISTORICAL TICKETS
    # ========================================================

    similar_tickets = []


    for item in historical_results[
        :RERANK_TOP_K
    ]:

        metadata = (
            item.get(
                "metadata",
                {},
            )
        )


        ticket_id = metadata.get(
            "ticket_id"
        )


        if not ticket_id:

            continue


        category = metadata.get(
            "category"
        )

        urgency = metadata.get(
            "urgency"
        )

        status = metadata.get(
            "status"
        )


        try:

            parsed_category = (
                IssueCategory(
                    category
                )
                if category
                else None
            )

        except ValueError:

            parsed_category = None


        try:

            parsed_urgency = (
                Urgency(
                    urgency
                )
                if urgency
                else None
            )

        except ValueError:

            parsed_urgency = None


        try:

            parsed_status = (
                TicketStatus(
                    status
                )
                if status
                else None
            )

        except ValueError:

            parsed_status = None


        similar_tickets.append(
            SimilarTicket(
                ticket_id=str(
                    ticket_id
                ),

                similarity_score=float(
                    item.get(
                        "relevance_score",
                        0.0,
                    )
                ),

                product=metadata.get(
                    "product"
                ),

                product_area=metadata.get(
                    "product_area"
                ),

                category=parsed_category,

                urgency=parsed_urgency,

                status=parsed_status,
            )
        )


    # ========================================================
    # KNOWLEDGE BASE
    # ========================================================

    kb_match = None


    # IMPORTANT:
    #
    # Do not allow the LLM's boolean alone to determine
    # whether a document exists.
    #
    # We select the actual top retrieved document
    # deterministically.

    if (
        result.known_issue
        and knowledge_results
    ):

        best = knowledge_results[
            0
        ]

        metadata = (
            best.get(
                "metadata",
                {},
            )
        )


        kb_match = (
            KnowledgeBaseMatch(
                source=(
                    metadata.get(
                        "source"
                    )
                    or
                    metadata.get(
                        "file_path"
                    )
                    or
                    "unknown"
                ),

                section=(
                    metadata.get(
                        "section"
                    )
                    or
                    metadata.get(
                        "section_title"
                    )
                ),

                category=metadata.get(
                    "category"
                ),

                product=metadata.get(
                    "product"
                ),

                relevance_score=float(
                    best.get(
                        "relevance_score",
                        0.0,
                    )
                ),

                excerpt=best.get(
                    "content",
                    "",
                )[:1000],
            )
        )


    # ========================================================
    # DETERMINISTIC EVIDENCE
    # ========================================================

    result = result.model_copy(
        update={
            "similar_tickets":
                similar_tickets,

            "knowledge_base_match":
                kb_match,
        }
    )


    return {
        "final_result": result,
        "retrieval_sufficient": state.get("retrieval_sufficient", False),
    }


# ============================================================
# LANGGRAPH
# ============================================================

def build_graph():

    graph = StateGraph(
        AgentState
    )


    graph.add_node(
        "prepare_ticket",
        prepare_ticket,
    )

    graph.add_node(
        "retrieve",
        retrieve,
    )

    graph.add_node(
        "assess_evidence",
        assess_evidence,
    )

    graph.add_node(
        "refine_query",
        refine_query,
    )

    graph.add_node(
        "final_reasoning",
        final_reasoning,
    )


    graph.add_edge(
        START,
        "prepare_ticket",
    )

    graph.add_edge(
        "prepare_ticket",
        "retrieve",
    )

    graph.add_edge(
        "retrieve",
        "assess_evidence",
    )


    graph.add_conditional_edges(
        "assess_evidence",

        should_continue,

        {
            "refine":
                "refine_query",

            "reason":
                "final_reasoning",
        },
    )


    graph.add_edge(
        "refine_query",
        "retrieve",
    )

    graph.add_edge(
        "final_reasoning",
        END,
    )


    return graph.compile()


# ============================================================
# COMPILED AGENT
# ============================================================

triage_agent = (
    build_graph()
)


# ============================================================
# NORMAL PYTHON API
# ============================================================

def triage_ticket(
    ticket: TicketInput,
) -> TriageResult:

    result = (
        triage_agent.invoke(
            {
                "ticket":
                    ticket,
            }
        )
    )

    return result[
        "final_result"
    ]


# ============================================================
# STREAMING API
# ============================================================

async def triage_ticket_stream(
    ticket: TicketInput,
    reviewed_examples: str = "",
) -> AsyncIterator[dict]:
    """
    Stream LangGraph execution events.

    Emits:
        start
        progress
        node_complete
        result       <-- exactly once
        done
        error
    """

    # ========================================================
    # STATE
    # ========================================================

    final_result = None

    result_emitted = False



    yield {
        "event": "start",
        "message": "Ticket triage started.",
    }


    try:

        # ====================================================
        # LANGGRAPH EVENT STREAM
        # ====================================================

        async for event in triage_agent.astream_events(
            {
                "ticket": ticket,
                "reviewed_examples": reviewed_examples,
            },
            version="v2",
        ):

            event_name = event.get(
                "event"
            )

            metadata = event.get(
                "metadata",
                {},
            ) or {}

            node_name = metadata.get(
                "langgraph_node"
            )

            # Events from runnables inside a step also carry its node name.
            if event.get("name") != node_name:
                continue


            # =================================================
            # NODE START
            # =================================================

            if (
                event_name == "on_chain_start"
                and node_name
            ):

                messages = {

                    "prepare_ticket":
                        "Preparing ticket for retrieval...",

                    "retrieve":
                        "Running hybrid retrieval...",

                    "assess_evidence":
                        "Evaluating retrieved evidence...",

                    "refine_query":
                        "Evidence is incomplete. Refining the retrieval query...",

                    "final_reasoning":
                        "Generating final triage...",
                }


                message = messages.get(
                    node_name,
                    f"Running {node_name}...",
                )


                yield {
                    "event": "progress",

                    "node": node_name,

                    "message": message,
                }


            # =================================================
            # NODE END
            # =================================================

            elif (
                event_name == "on_chain_end"
                and node_name
            ):

                event_data = event.get(
                    "data",
                     {},
                )  or {}

                output = event_data.get(
                    "output"
                )


                # ---------------------------------------------
                # Capture final result
                # ---------------------------------------------

                if (
                    node_name == "final_reasoning"
                   and output is not None
                ):

                    final_result = output


                yield {
                    "event": "node_complete",
                    "node": node_name,
                    "message": f"{node_name} completed.",
                }

        # ====================================================
        # GRAPH COMPLETED
        # ====================================================

        if final_result is None:

            raise RuntimeError(
                "LangGraph completed but "
                "final_reasoning did not produce "
                "a final result."
            )


        # ====================================================
        # NORMALIZE FINAL RESULT
        # ====================================================

        if isinstance(
            final_result,
            TriageResult,
        ):

            result_data = final_result.model_dump(
                mode="json"
            )

        elif isinstance(
            final_result,
            dict,
        ):

            result_data = final_result

        else:

            # -----------------------------------------------
            # Defensive fallback
            # -----------------------------------------------

            try:

                result_data = (
                    final_result.model_dump(
                        mode="json"
                    )
                )

            except AttributeError:

                raise RuntimeError(
                    "Unexpected final result type: "
                    f"{type(final_result).__name__}"
                )


        # ====================================================
        # EMIT RESULT EXACTLY ONCE
        # ====================================================

        if not result_emitted:

            result_emitted = True

            yield {
                "event": "result",

                "data": result_data,
            }


        # ====================================================
        # DONE
        # ====================================================

        yield {
            "event": "done",

            "message":
                "Ticket triage completed.",
        }


    except Exception as exc:

        # ====================================================
        # ERROR
        # ====================================================

        yield {
            "event": "error",

            "message":
                f"Triage failed: {exc}",
        }
