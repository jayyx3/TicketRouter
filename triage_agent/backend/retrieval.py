"""Search over past tickets and the knowledge base: vectors, BM25, reranking."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from flashrank import Ranker, RerankRequest
from langchain_chroma import Chroma
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from onnxruntime import InferenceSession, SessionOptions

from .ranking import (
    build_reranker_text,
    deduplicate_results,
    metadata_relevance,
    rank_by_fusion,
    reciprocal_rank_fusion,
)

load_dotenv()

if not os.getenv("GOOGLE_API_KEY"):
    raise RuntimeError("GOOGLE_API_KEY is not configured.")

# When True, a failed vector search raises instead of falling back to keyword
# search alone. Accuracy measurements need this; the live app does not.
STRICT = False

# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = (
    Path(__file__)
    .resolve()
    .parents[2]
)


CHROMA_PATH = (
    PROJECT_ROOT / "chroma_db"
)


# ============================================================
# CONFIGURATION
# ============================================================

TICKETS_COLLECTION = (
    "historical_tickets"
)

KNOWLEDGE_COLLECTION = (
    "knowledge_base"
)


DENSE_K = 10

BM25_K = 10

RERANK_TOP_K = 5


# FlashRank relevance scores are NOT calibrated
# probabilities. We therefore use them for ranking,
# not as "percentage similarity".
MIN_RERANK_SCORE = 0.15


# ============================================================
# MODELS
# ============================================================

embeddings = GoogleGenerativeAIEmbeddings(
    model=os.environ.get(
        "GEMINI_EMBEDDING_MODEL"
    )
)

# ============================================================
# RERANKER
# ============================================================

def load_reranker() -> Ranker:
    """Load FlashRank with one thread.

    By default the ONNX runtime starts a thread for each core of the machine.
    On small servers those threads compete for a fraction of one core.
    """
    ranker = Ranker(model_name="ms-marco-MiniLM-L-12-v2")
    options = SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    model_file = next(ranker.model_dir.glob("*.onnx"))
    ranker.session = InferenceSession(str(model_file), options, providers=["CPUExecutionProvider"])
    return ranker


# RERANK=off keeps the order of the two searches. The reranker needs seconds of
# processor time for each ticket, which is too slow on very small servers.
RERANK = (os.getenv("RERANK") or "on").lower() != "off"
reranker = load_reranker() if RERANK else None


# ============================================================
# CHROMA
# ============================================================

tickets_vectorstore = Chroma(
    collection_name=TICKETS_COLLECTION,
    embedding_function=embeddings,
    persist_directory=str(
        CHROMA_PATH
    ),
)


knowledge_vectorstore = Chroma(
    collection_name=KNOWLEDGE_COLLECTION,
    embedding_function=embeddings,
    persist_directory=str(
        CHROMA_PATH
    ),
)


# ============================================================
# LOAD CHROMA DOCUMENTS
# ============================================================

def load_chroma_documents(
    vectorstore: Chroma,
) -> list[Document]:

    data = vectorstore.get(
        include=[
            "documents",
            "metadatas",
        ]
    )

    documents = []

    raw_documents = data.get(
        "documents",
        [],
    )

    raw_metadatas = data.get(
        "metadatas",
        [],
    )

    for index, text in enumerate(
        raw_documents
    ):

        if not text:
            continue

        metadata = {}

        if index < len(
            raw_metadatas
        ):

            metadata = (
                raw_metadatas[index]
                or {}
            )

        documents.append(
            Document(
                page_content=text,
                metadata=metadata,
            )
        )

    return documents


print(
    "Loading BM25 documents..."
)


ticket_documents = (
    load_chroma_documents(
        tickets_vectorstore
    )
)


knowledge_documents = (
    load_chroma_documents(
        knowledge_vectorstore
    )
)


print(
    f"Historical ticket documents: "
    f"{len(ticket_documents)}"
)


print(
    f"Knowledge-base documents: "
    f"{len(knowledge_documents)}"
)


# ============================================================
# BM25
# ============================================================

ticket_bm25 = None

if ticket_documents:

    ticket_bm25 = (
        BM25Retriever.from_documents(
            ticket_documents
        )
    )

    ticket_bm25.k = BM25_K


knowledge_bm25 = None

if knowledge_documents:

    knowledge_bm25 = (
        BM25Retriever.from_documents(
            knowledge_documents
        )
    )

    knowledge_bm25.k = BM25_K

# ============================================================
# DENSE RETRIEVAL
# ============================================================

def dense_retrieve(
    vectorstore: Chroma,
    query: str,
) -> list[Document]:

    if not query.strip():

        return []

    try:

        return vectorstore.similarity_search(
            query,
            k=DENSE_K,
        )

    except Exception as exc:

        if STRICT:
            raise

        print(
            f"Dense retrieval error: {exc}"
        )

        return []

# ============================================================
# BM25
# ============================================================

def bm25_retrieve(
    retriever: BM25Retriever | None,
    query: str,
) -> list[Document]:

    if (
        retriever is None
        or not query.strip()
    ):

        return []

    try:

        retriever.k = BM25_K

        return retriever.invoke(
            query
        )

    except Exception as exc:

        print(
            f"BM25 retrieval error: {exc}"
        )

        return []

# ============================================================
# FLASHRANK
# ============================================================

def rerank_documents(
    query: str,
    candidates: list[dict],
) -> list[dict]:

    if not candidates:
        return []

    if reranker is None:
        return rank_by_fusion(candidates, RERANK_TOP_K)

    passages = []

    for index, candidate in enumerate(
        candidates
    ):

        document = (
            candidate["document"]
        )

        # IMPORTANT:
        #
        # Previously only page_content was sent
        # to FlashRank.
        #
        # Now metadata is explicitly included.

        passages.append(
            {
                "id": str(index),

                "text":
                    build_reranker_text(
                        document
                    ),

                "meta":
                    document.metadata
                    or {},
            }
        )


    try:

        request = RerankRequest(
            query=query,
            passages=passages,
        )

        ranked = reranker.rerank(
            request
        )

    except Exception as exc:

        print(
            f"Reranking failed: {exc}"
        )

        return []


    results = []

    for item in ranked:

        index = int(
            item["id"]
        )

        candidate = candidates[
            index
        ]

        document = candidate[
            "document"
        ]

        rerank_score = float(
            item["score"]
        )

        metadata_score = (
            metadata_relevance(
                query,
                document,
            )
        )

        # ----------------------------------------------------
        # Composite relevance
        #
        # FlashRank is strongest signal.
        # Metadata boosts exact product/error matches.
        # RRF provides hybrid retrieval evidence.
        # ----------------------------------------------------

        composite_score = (
            0.75 * rerank_score
            + 0.20 * metadata_score
            + 0.05 * min(
                candidate[
                    "rrf_score"
                ] * 10,
                1.0,
            )
        )

        results.append(
            {
                "document":
                    document,

                "rrf_score":
                    candidate[
                        "rrf_score"
                    ],

                "rerank_score":
                    rerank_score,

                "metadata_score":
                    metadata_score,

                "relevance_score":
                    composite_score,
            }
        )


    results.sort(
        key=lambda x:
            x["relevance_score"],
        reverse=True,
    )


    # --------------------------------------------------------
    # Keep top 5
    # --------------------------------------------------------

    results = results[
        :RERANK_TOP_K
    ]


    # --------------------------------------------------------
    # Remove very weak candidates
    # --------------------------------------------------------

    filtered = [
        result
        for result in results
        if result[
            "rerank_score"
        ] >= MIN_RERANK_SCORE
    ]


    return [
        {
            "content":
                result[
                    "document"
                ].page_content,

            "metadata":
                result[
                    "document"
                ].metadata
                or {},

            "rrf_score":
                result[
                    "rrf_score"
                ],

            "rerank_score":
                result[
                    "rerank_score"
                ],

            "metadata_score":
                result[
                    "metadata_score"
                ],

            "relevance_score":
                result[
                    "relevance_score"
                ],
        }
        for result in filtered
    ]

# ============================================================
# HYBRID RETRIEVAL
# ============================================================

def hybrid_retrieve_and_rerank(
    *,
    query: str,
    vectorstore: Chroma,
    bm25_retriever: BM25Retriever | None,
) -> list[dict]:

    dense_results = (
        dense_retrieve(
            vectorstore,
            query,
        )
    )

    bm25_results = (
        bm25_retrieve(
            bm25_retriever,
            query,
        )
    )

    fused_results = (
        reciprocal_rank_fusion(
            dense_results,
            bm25_results,
        )
    )

    return rerank_documents(
        query,
        fused_results,
    )

# ============================================================
# MERGE + RERANK ACROSS HOPS
# ============================================================

def merge_results(
    query: str,
    previous: list[dict],
    current: list[dict],
) -> list[dict]:

    # On the first hop there is nothing to merge, and the results are already ranked.
    if not previous:
        return current

    merged = (
        deduplicate_results(
            previous + current
        )
    )

    if not merged:

        return []


    # --------------------------------------------------------
    # Convert back to candidate documents
    # --------------------------------------------------------

    candidates = []

    for item in merged:

        candidates.append(
            {
                "document":
                    Document(
                        page_content=
                            item[
                                "content"
                            ],

                        metadata=
                            item[
                                "metadata"
                            ],
                    ),

                "rrf_score":
                    item.get(
                        "rrf_score",
                        0.0,
                    ),
            }
        )


    # --------------------------------------------------------
    # Re-rank accumulated evidence
    # --------------------------------------------------------

    return rerank_documents(
        query,
        candidates,
    )
