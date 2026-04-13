"""
Script para probar el RAG con preguntas de un archivo Excel.
Uso: python test_from_excel.py
"""

import json
import logging
import openpyxl

from src.chat import generate_response_streaming
from src.utils import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

INPUT_FILE = "test_carbot.xlsx"
OUTPUT_FILE = "test_carbot_resultados_deepseek3-2.xlsx"


def parse_stream(stream):
    """Extrae texto completo de un streaming SSE del gateway."""
    full = ""
    if not stream:
        return full
    for line in stream.iter_lines():
        if not line:
            continue
        line_str = line.decode("utf-8") if isinstance(line, bytes) else line
        if not line_str.startswith("data: "):
            continue
        data = line_str[6:]
        if data.strip() == "[DONE]":
            break
        try:
            chunk = json.loads(data)
            choices = chunk.get("choices", [])
            if not choices:
                continue
            delta = choices[0].get("delta", {})
            token = delta.get("content", "")
            if token:
                full += token
        except json.JSONDecodeError:
            continue

    # Fallback: respuesta no-streaming
    if not full and hasattr(stream, 'json'):
        try:
            resp = stream.json()
            choices = resp.get("choices", [])
            if choices:
                full = choices[0].get("message", {}).get("content", "")
        except Exception:
            pass

    return full


def run_tests():
    wb = openpyxl.load_workbook(INPUT_FILE)
    ws = wb.active

    headers = [cell.value for cell in ws[1]]
    pregunta_col = None
    for i, h in enumerate(headers, 1):
        if h and "question" in str(h).lower():
            pregunta_col = i

    if pregunta_col is None:
        print("No se encontro la columna 'pregunta' en el Excel.")
        return

    respuesta_col = len(headers) + 1
    ws.cell(row=1, column=respuesta_col, value="Respuesta RAG")

    total = ws.max_row - 1
    print(f"Procesando {total} preguntas...")

    for row in range(2, ws.max_row + 1):
        pregunta = ws.cell(row=row, column=pregunta_col).value

        if not pregunta or not str(pregunta).strip():
            continue

        num = ws.cell(row=row, column=1).value or row - 1
        print(f"[{num}/{total}] {pregunta[:80]}...")

        try:
            stream = generate_response_streaming(
                query=str(pregunta),
                use_hybrid_search=True,
                num_results=5,
                temperature=0.7,
                chat_history=[],
            )

            respuesta = parse_stream(stream)
            ws.cell(row=row, column=respuesta_col, value=respuesta.strip())
            logger.info(f"Pregunta {num}: OK")

        except Exception as e:
            ws.cell(row=row, column=respuesta_col, value=f"ERROR: {e}")
            logger.error(f"Pregunta {num}: {e}")

    wb.save(OUTPUT_FILE)
    print(f"\nResultados guardados en {OUTPUT_FILE}")


if __name__ == "__main__":
    run_tests()