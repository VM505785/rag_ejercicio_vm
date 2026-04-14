# chainlit_app.py

import json
import logging
from src.utils import setup_logging
from src.telemetry import init_telemetry
import chainlit as cl

from src.chat import generate_response_streaming
from src.embeddings import get_embedding_model
from src.opensearch import get_opensearch_client
from src.ingestion import create_index

setup_logging()
init_telemetry()
logger = logging.getLogger(__name__)
MAX_HISTORY_MESSAGES = 10


@cl.on_chat_start
async def start():
    await cl.Message(content="Puedes hacer preguntas.").send()

    get_embedding_model()
    client = get_opensearch_client()
    create_index(client)

    cl.user_session.set("client", client)
    cl.user_session.set("history", [])
    cl.user_session.set("use_hybrid_search", True)
    cl.user_session.set("num_results", 5)
    cl.user_session.set("temperature", 0.7)


@cl.on_message
async def main(message: cl.Message):
    history = cl.user_session.get("history")
    use_hybrid_search = cl.user_session.get("use_hybrid_search")
    num_results = cl.user_session.get("num_results")
    temperature = cl.user_session.get("temperature")

    logger.info(f"Query del usuario: {message.content}")
    msg = cl.Message(content="")
    await msg.send()
    full_response = ""

    stream = generate_response_streaming(
        query=message.content,
        use_hybrid_search=use_hybrid_search,
        num_results=num_results,
        temperature=temperature,
        chat_history=history[-MAX_HISTORY_MESSAGES:],
    )

    if stream:
        try:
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
                        full_response += token
                        await msg.stream_token(token)
                except json.JSONDecodeError:
                    continue

            # Si no hubo streaming, intentar leer como respuesta normal
            if not full_response and hasattr(stream, 'json'):
                try:
                    resp = stream.json()
                    choices = resp.get("choices", [])
                    if choices:
                        full_response = choices[0].get("message", {}).get("content", "")
                        await msg.stream_token(full_response)
                except Exception:
                    pass

        except Exception as e:
            logger.error(f"Error en streaming: {e}")
            await cl.Message(content="Error generando respuesta.").send()
    else:
        await cl.Message(content="No se pudo generar respuesta.").send()

    logger.info(f"Respuesta generada: {full_response}")

    history.append({"role": "user", "content": message.content})
    history.append({"role": "assistant", "content": full_response})
    cl.user_session.set("history", history[-MAX_HISTORY_MESSAGES:])
