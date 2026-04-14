import os
from dotenv import load_dotenv

load_dotenv()

# Gateway LLM
GATEWAY_URL = "https://ca-sandbox-gateway-llm-eastus.proudtree-e258edc9.eastus.azurecontainerapps.io"
GATEWAY_API_KEY = os.getenv("GATEWAY_API_KEY", "")
GATEWAY_CHAT_MODEL = "deepseek3-2"
GATEWAY_EMBEDDING_MODEL = "text-embedding-3-large"
GATEWAY_EMBEDDING_DIMENSIONS = 512

# Legacy - Ollama (ya no se usa para chat/embeddings)
EMBEDDING_MODEL_PATH = "sentence-transformers/all-mpnet-base-v2"
EMBEDDING_MODEL_NAME_OLLAMA = "embeddinggemma:latest"
OLLAMA_MODEL_NAME = "llama3.2:1b"

ASSYMETRIC_EMBEDDING = False
EMBEDDING_DIMENSION = 512  # Actualizado para text-embedding-3-large
TEXT_CHUNK_SIZE = 300

################################################################################
# Dont change the following settings
################################################################################

# Logging
LOG_FILE_PATH = "logs/app.log"
# OpenSearch settings
OPENSEARCH_HOST = "localhost"
OPENSEARCH_PORT = 9200
OPENSEARCH_INDEX = "documents"

# SigNoz / OpenTelemetry
SIGNOZ_ENDPOINT = os.getenv("SIGNOZ_ENDPOINT", "http://localhost:4317")
SIGNOZ_SERVICE_NAME = os.getenv("SIGNOZ_SERVICE_NAME", "carbot-rag")