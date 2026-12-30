import os
import time
from pathlib import Path

from dotenv import load_dotenv

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma

from triage_agent.data_chunks_for_json import chunk_tickets
from triage_agent.data_chunks_for_md import getDocs


# ============================================================
# CONFIG
# ============================================================

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TICKETS_PATH = PROJECT_ROOT / "data" / "tickets.json"

KNOWLEDGE_BASE_PATH = PROJECT_ROOT / "knowledge-base"

CHROMA_PATH = PROJECT_ROOT / "chroma_db"

TICKETS_COLLECTION = "historical_tickets"

KNOWLEDGE_COLLECTION = "knowledge_base"

EMBEDDING_MODEL = (
    os.getenv("GEMINI_EMBEDDING_MODEL")
    or "gemini-embedding-001"
)

# Gemini's free tier embeds about 100 texts a minute.
BATCH_SIZE = 50

SECONDS_BETWEEN_BATCHES = 32

MAX_ATTEMPTS = 6

RETRY_WAIT_SECONDS = 60


# ============================================================
# VALIDATE GOOGLE API KEY
# ============================================================

if not os.getenv("GOOGLE_API_KEY"):
    raise RuntimeError(
        "GOOGLE_API_KEY is not configured."
    )


# ============================================================
# EMBEDDINGS
# ============================================================

embeddings = GoogleGenerativeAIEmbeddings(
    model=EMBEDDING_MODEL
)


# ============================================================
# LOAD HISTORICAL TICKETS
# ============================================================

def load_tickets():

    print("\nLoading historical tickets...")

    if not TICKETS_PATH.exists():
        raise FileNotFoundError(
            f"tickets.json not found:\n{TICKETS_PATH}"
        )

    documents = chunk_tickets(
        str(TICKETS_PATH)
    )

    print(
        f"Loaded {len(documents)} ticket documents."
    )

    return documents


# ============================================================
# LOAD KNOWLEDGE BASE
# ============================================================

def load_knowledge_base():

    print("\nLoading knowledge base...")

    if not KNOWLEDGE_BASE_PATH.exists():
        raise FileNotFoundError(
            f"Knowledge base not found:\n"
            f"{KNOWLEDGE_BASE_PATH}"
        )

    documents = []

    # --------------------------------------------------------
    # Find every .md file recursively
    #
    # billing/
    # onboarding/
    # products/
    # troubleshooting/
    # --------------------------------------------------------

    markdown_files = sorted(
        KNOWLEDGE_BASE_PATH.rglob("*.md")
    )

    print(
        f"Found {len(markdown_files)} Markdown files."
    )

    for file_path in markdown_files:

        print(
            f"  Processing: "
            f"{file_path.relative_to(KNOWLEDGE_BASE_PATH)}"
        )

        file_documents = getDocs(
            str(file_path)
        )

        documents.extend(file_documents)

    print(
        f"Loaded {len(documents)} "
        f"knowledge-base documents."
    )

    return documents


# ============================================================
# INSERT DOCUMENTS
# ============================================================

def add_in_batches(
    vectorstore,
    documents,
):
    """Insert documents in batches, waiting out rate limits (HTTP 429)."""

    for start in range(0, len(documents), BATCH_SIZE):

        if start:
            time.sleep(SECONDS_BETWEEN_BATCHES)

        batch = documents[start:start + BATCH_SIZE]

        for attempt in range(1, MAX_ATTEMPTS + 1):

            try:
                vectorstore.add_documents(batch)
                break

            except Exception as exc:

                rate_limited = (
                    "429" in str(exc)
                    or "RESOURCE_EXHAUSTED" in str(exc)
                )

                if not rate_limited or attempt == MAX_ATTEMPTS:
                    raise

                print(
                    f"  Rate limited; retrying in "
                    f"{RETRY_WAIT_SECONDS}s...",
                    flush=True,
                )

                time.sleep(RETRY_WAIT_SECONDS)

        print(
            f"  Inserted {start + len(batch)}"
            f"/{len(documents)}",
            flush=True,
        )


# ============================================================
# CREATE / RECREATE CHROMA COLLECTION
# ============================================================

def create_collection(
    collection_name,
    documents,
):
    """
    Creates a fresh Chroma collection and inserts documents.

    The collection is recreated each time setup_db.py runs,
    so running this script after changing source data will
    rebuild the collection.
    """

    print(
        f"\nCreating collection: "
        f"{collection_name}"
    )

    # --------------------------------------------------------
    # Create initial Chroma instance
    # --------------------------------------------------------

    vectorstore = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_PATH),
    )

    # --------------------------------------------------------
    # Delete existing collection
    # --------------------------------------------------------

    try:

        vectorstore.delete_collection()

        print(
            f"Deleted existing collection: "
            f"{collection_name}"
        )

    except Exception:

        # Collection may not exist yet
        pass

    # --------------------------------------------------------
    # Create fresh collection
    # --------------------------------------------------------

    vectorstore = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_PATH),
    )

    # --------------------------------------------------------
    # Insert documents
    # --------------------------------------------------------

    if documents:

        add_in_batches(
            vectorstore,
            documents,
        )

    print(
        f"Inserted {len(documents)} documents "
        f"into '{collection_name}'."
    )

    return vectorstore


# ============================================================
# SETUP DATABASE
# ============================================================

def setup_database():

    print("=" * 70)
    print("SETTING UP CHROMA DATABASE")
    print("=" * 70)

    print(
        f"\nChroma path:\n"
        f"{CHROMA_PATH}"
    )

    # --------------------------------------------------------
    # Load data using EXISTING chunking implementations
    # --------------------------------------------------------

    ticket_documents = load_tickets()

    knowledge_documents = load_knowledge_base()

    # --------------------------------------------------------
    # Create historical ticket collection
    # --------------------------------------------------------

    create_collection(
        collection_name=TICKETS_COLLECTION,
        documents=ticket_documents,
    )

    # --------------------------------------------------------
    # Create knowledge-base collection
    # --------------------------------------------------------

    create_collection(
        collection_name=KNOWLEDGE_COLLECTION,
        documents=knowledge_documents,
    )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    print("\n" + "=" * 70)
    print("CHROMA DATABASE SETUP COMPLETE")
    print("=" * 70)

    print(
        f"\nDatabase:"
        f"\n  {CHROMA_PATH}"
    )

    print(
        f"\nCollections:"
        f"\n  1. {TICKETS_COLLECTION}"
        f"\n  2. {KNOWLEDGE_COLLECTION}"
    )

    print(
        f"\nHistorical tickets:"
        f"\n  {len(ticket_documents)}"
    )

    print(
        f"\nKnowledge-base sections:"
        f"\n  {len(knowledge_documents)}"
    )

    print("=" * 70)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    setup_database()