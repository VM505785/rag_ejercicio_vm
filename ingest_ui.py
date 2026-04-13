import os
import logging
import chainlit as cl

from src.constants import TEXT_CHUNK_SIZE
from src.embeddings import generate_embeddings, get_embedding_model
from src.ingestion import (
    bulk_index_documents,
    create_index,
    delete_documents_by_document_name,
)
from src.opensearch import get_opensearch_client
from src.utils import chunk_text
from src.ocr import extract_text_from_pdf

logger = logging.getLogger(__name__)

UPLOAD_DIR = "uploaded_files"
os.makedirs(UPLOAD_DIR, exist_ok=True)


# -------------------------------
# Inicialización
# -------------------------------
@cl.on_chat_start
async def start():
    await cl.Message(
        content="**Modo ingestión activado**\n\nSube PDFs para indexarlos en el sistema RAG."
    ).send()

    model = get_embedding_model()
    client = get_opensearch_client()
    create_index(client)

    cl.user_session.set("client", client)
    cl.user_session.set("model", model)


# -------------------------------
# Manejo de mensajes
# -------------------------------
@cl.on_message
async def main(message: cl.Message):
    client = cl.user_session.get("client")

    # =========================
    # SUBIDA DE ARCHIVOS
    # =========================
    if message.elements:
        for file in message.elements:
            if file.mime != "application/pdf":
                await cl.Message(content=f"❌ {file.name} no es un PDF").send()
                continue

            await cl.Message(content=f"📄 Procesando **{file.name}**...").send()

            try:
                # Manejo robusto de archivo
                if file.content:
                    file_path = os.path.join(UPLOAD_DIR, file.name)
                    with open(file_path, "wb") as f:
                        f.write(file.content)
                else:
                    file_path = file.path

                # =========================
                # EXTRACCIÓN DE TEXTO (OCR)
                # =========================
                text = extract_text_from_pdf(file_path)

                if not text or not text.strip():
                    await cl.Message(
                        content=f"⚠️ No se pudo extraer texto de **{file.name}**."
                    ).send()
                    logger.warning(f"No text extracted from {file.name}")
                    continue

                # =========================
                # CHUNKING
                # =========================
                chunks = chunk_text(
                    text,
                    chunk_size=TEXT_CHUNK_SIZE,
                    overlap=100
                )

                if not chunks:
                    await cl.Message(
                        content=f"⚠️ No se generaron chunks para **{file.name}**."
                    ).send()
                    continue

                # =========================
                # EMBEDDINGS
                # =========================
                embeddings = generate_embeddings(chunks)

                # =========================
                # PREPARAR DOCUMENTOS
                # =========================
                documents_to_index = [
                    {
                        "doc_id": f"{file.name}_{i}",
                        "text": chunk,
                        "embedding": embedding,
                        "document_name": file.name,
                    }
                    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings))
                ]

                # =========================
                # INDEXAR
                # =========================
                success, errors = bulk_index_documents(documents_to_index)

                if errors:
                    logger.error(f"Errores al indexar {file.name}: {errors}")
                    await cl.Message(
                        content=f"⚠️ {file.name} se indexó con errores."
                    ).send()
                else:
                    await cl.Message(
                        content=f"✅ **{file.name}** indexado correctamente\n\n"
                                f"Chunks: {len(chunks)}"
                    ).send()

                logger.info(f"{file.name} procesado e indexado.")

            except Exception as e:
                logger.error(f"Error procesando {file.name}: {str(e)}")
                await cl.Message(
                    content=f"❌ Error procesando **{file.name}**:\n{str(e)}"
                ).send()

        return

    # =========================
    # LISTAR DOCUMENTOS
    # =========================
    if message.content.lower() == "list":
        query = {
            "size": 0,
            "aggs": {
                "unique_docs": {
                    "terms": {"field": "document_name", "size": 10000}
                }
            },
        }

        response = client.search(index="documents", body=query)
        buckets = response.get("aggregations", {}).get("unique_docs", {}).get("buckets", [])

        if not buckets:
            await cl.Message(content="No hay documentos indexados.").send()
            return

        doc_list = "\n".join([f"- {b['key']}" for b in buckets])
        await cl.Message(content=f"**Documentos indexados:**\n\n{doc_list}").send()
        return

    # =========================
    # ELIMINAR DOCUMENTO
    # =========================
    if message.content.lower().startswith("delete"):
        try:
            _, doc_name = message.content.split(" ", 1)
        except ValueError:
            await cl.Message(content="❌ Usa: `delete nombre.pdf`").send()
            return

        delete_documents_by_document_name(doc_name.strip())

        file_path = os.path.join(UPLOAD_DIR, doc_name.strip())
        if os.path.exists(file_path):
            os.remove(file_path)

        await cl.Message(content=f"✅ Documento **{doc_name}** eliminado.").send()
        logger.info(f"{doc_name} eliminado.")
        return

    # =========================
    # HELP
    # =========================
    await cl.Message(
        content="""
**Comandos disponibles:**

- Sube PDFs directamente
- `list` → ver documentos indexados
- `delete nombre.pdf` → eliminar documento
"""
    ).send()