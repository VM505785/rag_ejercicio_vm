import logging
import time
from typing import Any, Dict, List

from opensearchpy import OpenSearch

from src.constants import OPENSEARCH_HOST, OPENSEARCH_INDEX, OPENSEARCH_PORT
from src.telemetry import tracer, search_latency, search_results_count
from src.utils import setup_logging

# Initialize logger
setup_logging()
logger = logging.getLogger(__name__)


def get_opensearch_client() -> OpenSearch:
    """
    Initializes and returns an OpenSearch client.

    Returns:
        OpenSearch: Configured OpenSearch client instance.
    """
    client = OpenSearch(
        hosts=[{"host": OPENSEARCH_HOST, "port": OPENSEARCH_PORT}],
        http_compress=True,
        timeout=30,
        max_retries=3,
        retry_on_timeout=True,
    )
    logger.info("OpenSearch client initialized.")
    return client


def hybrid_search(
    query_text: str, query_embedding: List[float], top_k: int = 5
) -> List[Dict[str, Any]]:
    """
    Performs a hybrid search combining text-based and vector-based queries.
    """
    with tracer.start_as_current_span("hybrid_search") as span:
        span.set_attribute("search.query_length", len(query_text))
        span.set_attribute("search.top_k", top_k)
        span.set_attribute("search.index", OPENSEARCH_INDEX)

        start = time.time()
        client = get_opensearch_client()

        query_body = {
            "_source": {"exclude": ["embedding"]},
            "query": {
                "hybrid": {
                    "queries": [
                        {"match": {"text": {"query": query_text}}},
                        {
                            "knn": {
                                "embedding": {
                                    "vector": query_embedding,
                                    "k": top_k,
                                }
                            }
                        },
                    ]
                }
            },
            "size": top_k,
        }

        response = client.search(
            index=OPENSEARCH_INDEX, body=query_body, search_pipeline="nlp-search-pipeline"
        )

        elapsed_ms = (time.time() - start) * 1000
        search_latency.record(elapsed_ms)

        hits: List[Dict[str, Any]] = response["hits"]["hits"]
        search_results_count.record(len(hits))

        span.set_attribute("search.latency_ms", elapsed_ms)
        span.set_attribute("search.results_count", len(hits))
        logger.info(f"Hybrid search completed for query '{query_text}' with top_k={top_k}.")

        return hits
