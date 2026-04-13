"""
Script para ingestar PDFs y TXTs de uploaded_files/ sin necesidad de UI.
Uso: python ingest_batch.py
"""

import os
import logging

from src.constants import TEXT_CHUNK_SIZE
from src.embeddings import generate_embeddings, get_embedding_model
from src.ingestion import bulk_index_documents, create_index
from src.opensearch import get_opensearch_client
from src.utils import chunk_text, setup_logging
from src.ocr import extract_text_from_pdf

UPLOAD_DIR = "uploaded_files"
SUPPORTED_EXTENSIONS = (".pdf", ".txt")

setup_logging()
logger = logging.getLogger(__name__)


def extract_text(file_path: str) -> str:
    """Extrae texto de un archivo PDF o TXT."""
    if file_path.lower().endswith(".pdf"):
        return extract_text_from_pdf(file_path)
    elif file_path.lower().endswith(".txt"):
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    return ""


def ingest_all_files():
    if not os.path.exists(UPLOAD_DIR):
        logger.error(f"Carpeta '{UPLOAD_DIR}' no existe.")
        return

    files = [
        f for f in os.listdir(UPLOAD_DIR)
        if f.lower().endswith(SUPPORTED_EXTENSIONS)
    ]

    if not files:
        logger.info("No hay archivos PDF o TXT en uploaded_files/.")
        return

    client = get_opensearch_client()
    create_index(client)

    logger.info("Cargando modelo de embeddings...")
    get_embedding_model()

    for file_name in files:
        file_path = os.path.join(UPLOAD_DIR, file_name)
        logger.info(f"Procesando: {file_name}")

        try:
            text = extract_text(file_path)

            if not text or not text.strip():
                logger.warning(f"No se extrajo texto de {file_name}, saltando.")
                continue

            chunks = chunk_text(text, chunk_size=TEXT_CHUNK_SIZE, overlap=100)

            if not chunks:
                logger.warning(f"No se generaron chunks para {file_name}, saltando.")
                continue

            embeddings = generate_embeddings(chunks)

            documents_to_index = [
                {
                    "doc_id": f"{file_name}_{i}",
                    "text": chunk,
                    "embedding": embedding,
                    "document_name": file_name,
                }
                for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
            ]

            success, errors = bulk_index_documents(documents_to_index)

            if errors:
                logger.error(f"Errores indexando {file_name}: {errors}")
            else:
                logger.info(f"OK {file_name} indexado - {len(chunks)} chunks")

        except Exception as e:
            logger.error(f"Error procesando {file_name}: {e}")


if __name__ == "__main__":
    ingest_all_files()
