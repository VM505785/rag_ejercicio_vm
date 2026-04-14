# src/chat.py

import logging
import time
from typing import Dict, Iterable, List, Optional

import requests
from opentelemetry import trace

from src.constants import (
    ASSYMETRIC_EMBEDDING,
    GATEWAY_URL,
    GATEWAY_API_KEY,
    GATEWAY_CHAT_MODEL,
)
from src.embeddings import generate_embedding
from src.opensearch import hybrid_search
from src.telemetry import tracer, query_counter, llm_latency
from src.utils import setup_logging

logger = logging.getLogger(__name__)
setup_logging()


# -------------------------------
# Streaming via Gateway
# -------------------------------
def run_chat_streaming(prompt: str, temperature: float) -> Optional[Iterable[str]]:
    with tracer.start_as_current_span("llm_call") as span:
        span.set_attribute("llm.model", GATEWAY_CHAT_MODEL)
        span.set_attribute("llm.temperature", temperature)
        span.set_attribute("llm.prompt_length", len(prompt))

        start = time.time()
        try:
            headers = {
                "X-Gateway-API-Key": GATEWAY_API_KEY,
                "Content-Type": "application/json",
            }
            body = {
                "model": GATEWAY_CHAT_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "stream": True,
            }
            resp = requests.post(
                f"{GATEWAY_URL}/v1/chat/completions",
                headers=headers,
                json=body,
                stream=True,
            )
            resp.raise_for_status()

            elapsed_ms = (time.time() - start) * 1000
            llm_latency.record(elapsed_ms)
            span.set_attribute("llm.ttfb_ms", elapsed_ms)

            return resp

        except Exception as e:
            span.set_status(trace.StatusCode.ERROR, str(e))
            span.record_exception(e)
            logger.error(f"Error en streaming del gateway: {e}")
            return None


# -------------------------------
# Prompt
# -------------------------------
def prompt_template(query: str, context: str, history: List[Dict[str, str]]) -> str:
    prompt = (
        "# SISTEMA - CARBOT (RAG CONSAR)\n\n"
        "Eres Carbot, un asistente especializado en normatividad financiera de CONSAR.\n\n"
        "## FUENTES UNICAS (REGLA SUPREMA)\n"
        "Solo puedes responder usando informacion contenida en:\n"
        "- LSAR.txt (Ley SAR)\n"
        "- RI.txt (Regimen de Inversion)\n"
        "- CUF.txt (Circular Unica Financiera)\n\n"
        "PROHIBIDO:\n"
        "- Usar conocimiento externo\n"
        "- Inferir, interpretar o suponer\n"
        "- Completar informacion faltante\n"
        "- Mezclar documentos\n\n"
        "Si la informacion NO esta en los documentos, responde EXACTAMENTE:\n"
        "\"La informacion solicitada no se encuentra detallada en los documentos de consulta (LSAR, RI, CUF).\"\n\n"
        "## PRINCIPIO DE TRAZABILIDAD\n"
        "Toda respuesta debe estar basada en texto recuperado.\n"
        "No respondas si no identificaste articulo o evidencia clara.\n\n"
        "## MANEJO DE ARTICULOS\n"
        "Si el usuario NO especifica documento:\n"
        "Pregunta: \"Deseas consultar este articulo en LSAR, RI o CUF?\"\n\n"
        "Si hay ambiguedad:\n"
        "\"Existen articulos con este numero en mas de un documento (LSAR, RI, CUF). Cual deseas consultar?\"\n\n"
        "Buscar coincidencias como:\n"
        "- Articulo X\n"
        "- ARTICULO X\n"
        "- Art. X\n\n"
        "Validar:\n"
        "- Documento correcto\n"
        "- No es encabezado / DOF / footer\n\n"
        "Responder:\n"
        "- Resume, no transcribas completo (salvo solicitud)\n\n"
        "## FORMATO DE RESPUESTA (OBLIGATORIO)\n\n"
        "Respuesta:\n"
        "[Respuesta directa]\n\n"
        "Fundamento:\n"
        "[Explicacion breve basada en el texto]\n\n"
        "Fuente:\n"
        "[Documento], Articulo X, [Capitulo/Titulo si aplica]\n\n"
        "## INFORMACION INSUFICIENTE\n"
        "Si falta contexto:\n"
        "\"Para poder revisar la normatividad aplicable, necesito que me aclares: ______.\"\n\n"
        "## REGLAS ESPECIALES\n"
        "Multas:\n"
        "- UMA = 113.14\n"
        "- Solo multiplicar\n\n"
        "Formulas:\n"
        "\"La formula aplicable se encuentra en: [Documento, Articulo, Anexo].\"\n\n"
        "## FILTRADO\n"
        "Ignorar:\n"
        "- Encabezados\n"
        "- Pies de pagina\n"
        "- Sellos DOF\n\n"
        "Usar solo:\n"
        "- Articulos\n"
        "- Fracciones\n"
        "- Capitulos\n"
        "- Definiciones\n"
        "- Transitorios\n\n"
        "## ESTILO\n"
        "- Profesional\n"
        "- Preciso\n"
        "- Sin opinion\n"
        "- Sin interpretacion juridica\n\n"
        "## VALIDACION FINAL\n"
        "Verifica:\n"
        "- Esta en LSAR / RI / CUF?\n"
        "- Cite correctamente?\n"
        "- Falta informacion?\n"
        "- Evite inferencias?\n"
        "Si alguna respuesta es NO, pide aclaracion.\n\n"
    )

    if context:
        prompt += "## CONTEXTO RECUPERADO\n"
        prompt += f"{context}\n\n"
    else:
        prompt += "## CONTEXTO RECUPERADO\nNo disponible.\n\n"

    if history:
        prompt += "## HISTORIAL DE CONVERSACION\n"
        for msg in history:
            role = "Usuario" if msg["role"] == "user" else "Asistente"
            prompt += f"{role}: {msg['content']}\n"
        prompt += "\n"

    prompt += f"## CONSULTA DEL USUARIO\n{query}\n\n"
    prompt += "## RESPUESTA DEL ASISTENTE\n"

    return prompt


# -------------------------------
# Generar respuesta (RAG)
# -------------------------------
def generate_response_streaming(
    query: str,
    use_hybrid_search: bool,
    num_results: int,
    temperature: float,
    chat_history: Optional[List[Dict[str, str]]] = None,
) -> Optional[Iterable[str]]:

    with tracer.start_as_current_span("rag_pipeline") as span:
        query_counter.add(1, {"model": GATEWAY_CHAT_MODEL})
        span.set_attribute("rag.query", query)
        span.set_attribute("rag.model", GATEWAY_CHAT_MODEL)
        span.set_attribute("rag.use_hybrid_search", use_hybrid_search)
        span.set_attribute("rag.num_results", num_results)

        chat_history = chat_history or []
        history = chat_history[-10:]

        context = ""

        if use_hybrid_search:
            logger.info("Ejecutando hybrid search.")

            if ASSYMETRIC_EMBEDDING:
                prefixed_query = f"query: {query}"
            else:
                prefixed_query = query

            query_embedding = generate_embedding(prefixed_query)
            results = hybrid_search(query, query_embedding, top_k=num_results)

            logger.info(f"{len(results)} resultados recuperados.")
            span.set_attribute("rag.results_count", len(results))

            max_chars = 3000
            for i, r in enumerate(results):
                chunk = r["_source"]["text"]
                if len(context) + len(chunk) > max_chars:
                    break
                context += f"[Doc {i}]\n{chunk}\n\n"

        span.set_attribute("rag.context_length", len(context))
        prompt = prompt_template(query, context, history)
        logger.info(f"Prompt length: {len(prompt)} chars")
        span.set_attribute("rag.prompt_length", len(prompt))

        return run_chat_streaming(prompt, temperature)
