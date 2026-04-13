# src/embeddings.py

import logging
from typing import List
import time
import requests

from src.constants import (
    GATEWAY_URL,
    GATEWAY_API_KEY,
    GATEWAY_EMBEDDING_MODEL,
    GATEWAY_EMBEDDING_DIMENSIONS,
)
from src.utils import setup_logging

setup_logging()
logger = logging.getLogger(__name__)


def get_embedding_model():
    """Referencia al modelo de embeddings del gateway."""
    logger.info(f"Usando modelo de embeddings: {GATEWAY_EMBEDDING_MODEL} via gateway")
    return GATEWAY_EMBEDDING_MODEL


def generate_embedding(text: str) -> List[float]:
    """Genera embedding para un solo texto usando el gateway LLM."""
    headers = {
        "X-Gateway-API-Key": GATEWAY_API_KEY,
        "Content-Type": "application/json",
    }
    body = {
        "model": GATEWAY_EMBEDDING_MODEL,
        "input": text,
        "dimensions": GATEWAY_EMBEDDING_DIMENSIONS,
    }
    resp = requests.post(f"{GATEWAY_URL}/v1/embeddings", headers=headers, json=body)
    resp.raise_for_status()
    return resp.json()["data"][0]["embedding"]


def generate_embeddings(chunks: List[str]) -> List[List[float]]:
    if not chunks:
        logger.warning("No chunks provided to generate_embeddings.")
        return []

    clean_chunks = [c.strip() for c in chunks if c and c.strip()]
    if not clean_chunks:
        logger.warning("All chunks were empty after cleaning.")
        return []

    start_time = time.time()
    logger.info(f"Generating embeddings for {len(clean_chunks)} chunks via gateway...")

    embeddings = []
    for chunk in clean_chunks:
        emb = generate_embedding(chunk)
        embeddings.append(emb)

    elapsed = time.time() - start_time
    logger.info(f"Generated {len(embeddings)} embeddings in {elapsed:.2f} seconds.")

    return embeddings