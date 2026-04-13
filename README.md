# RAG Chat Assistant (Carbot)

Sistema RAG (Retrieval-Augmented Generation) para consultar normatividad financiera de CONSAR. Permite hacer preguntas sobre documentos PDF/TXT y obtener respuestas fundamentadas con citas normativas.

## Stack

- **LLM**: Gateway LLM corporativo (gpt-4.1-mini, deepseek3-2, etc.)
- **Embeddings**: text-embedding-3-large (512 dims) via gateway
- **Vector DB**: OpenSearch con FAISS KNN + busqueda hibrida
- **UI**: Chainlit (chat web)
- **OCR**: PyPDF2 + pytesseract (para PDFs escaneados)

## Estructura del proyecto

```text
.
├── chainlit_app.py       # UI de chat (Chainlit)
├── create_index.py       # Crea el indice en OpenSearch
├── ingest_batch.py       # Ingesta batch de PDFs/TXTs desde uploaded_files/
├── ingest_ui.py          # UI para ingesta interactiva (opcional)
├── test_from_excel.py    # Test batch desde Excel
├── algo_api.py           # Script de referencia para el gateway LLM
├── uploaded_files/       # Documentos a indexar (PDF y TXT)
├── logs/                 # Logs de la aplicacion
├── .env                  # API key del gateway (no se sube a git)
├── src/
│   ├── chat.py           # Generacion de respuesta RAG + hybrid search
│   ├── constants.py      # Configuraciones (gateway, OpenSearch, modelos)
│   ├── embeddings.py     # Generacion de embeddings via gateway
│   ├── ingestion.py      # Manejo del indice OpenSearch
│   ├── ocr.py            # Extraccion de texto (PyPDF2 + OCR)
│   ├── opensearch.py     # Cliente OpenSearch y busqueda hibrida
│   ├── utils.py          # Utilidades (limpieza, chunking, logging)
│   └── index_config.json # Configuracion del indice
├── requirements.txt
└── venv/
```

---

## Primera vez: setup completo

### 1. Clonar e instalar

```bash
git clone <repo_url>
cd beginner-local-rag-system

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configurar API key

Crear archivo `.env` en la raiz del proyecto:

```
GATEWAY_API_KEY=tu_key_aqui
```

Este archivo ya esta en `.gitignore`, no se sube al repo.

### 3. Levantar OpenSearch con Podman

```bash
podman run -d \
  --name opensearch \
  -p 9200:9200 \
  -p 9600:9600 \
  -e "discovery.type=single-node" \
  -e "plugins.security.disabled=true" \
  docker.io/opensearchproject/opensearch:2.11.1
```

Verificar:

```bash
curl http://localhost:9200
```

### 4. Crear pipeline de busqueda hibrida

```bash
curl -X PUT "localhost:9200/_search/pipeline/nlp-search-pipeline" \
-H "Content-Type: application/json" \
-d '{
  "description": "Hybrid search pipeline",
  "phase_results_processors": [
    {
      "normalization-processor": {
        "normalization": {
          "technique": "min_max"
        }
      }
    }
  ]
}'
```

### 5. Crear indice

```bash
python create_index.py
```

### 6. Ingestar documentos

Colocar PDFs y/o TXTs en `uploaded_files/` y correr:

```bash
python ingest_batch.py
```

### 7. Levantar el chat

```bash
chainlit run chainlit_app.py
```

Abrir `http://localhost:8000` en el navegador.

---

## Dia a dia: retomar donde lo dejaste

```bash
source venv/bin/activate
podman start opensearch
chainlit run chainlit_app.py
```

Si agregaste documentos nuevos a `uploaded_files/`:

```bash
python ingest_batch.py
```

Los documentos ya indexados no se duplican (se sobreescriben por doc_id).

---

## Cambiar modelo de chat

Editar `GATEWAY_CHAT_MODEL` en `src/constants.py`:

```python
GATEWAY_CHAT_MODEL = "gpt-4.1-mini"    # o "deepseek3-2", etc.
```

Para ver modelos disponibles:

```bash
curl -s "https://ca-sandbox-gateway-llm-eastus.proudtree-e258edc9.eastus.azurecontainerapps.io/v1/models" \
  -H "X-Gateway-API-Key: TU_KEY" | python -m json.tool
```

No necesitas re-ingestar al cambiar de modelo de chat.

---

## Test batch desde Excel

Colocar un archivo `test_carbot.xlsx` con columnas "numero de pregunta" y "pregunta" en la raiz del proyecto:

```bash
python test_from_excel.py
```

Genera `test_carbot_resultados.xlsx` con una columna adicional "Respuesta RAG".

---

## Administrar documentos

### Listar documentos indexados

```bash
curl -s "http://localhost:9200/documents/_search" \
  -H "Content-Type: application/json" \
  -d '{"size":0,"aggs":{"docs":{"terms":{"field":"document_name","size":100}}}}' \
  | python -m json.tool
```

### Eliminar un documento

```bash
python -c "from src.ingestion import delete_documents_by_document_name; delete_documents_by_document_name('nombre.pdf')"
```

### Borrar todo el indice y re-ingestar

```bash
python -c "from src.ingestion import delete_index; from src.opensearch import get_opensearch_client; delete_index(get_opensearch_client())"
python create_index.py
python ingest_batch.py
```

---

## Logs

```bash
cat logs/app.log          # ver logs
tail -f logs/app.log      # logs en tiempo real
```

Se registran: queries del usuario, resultados de busqueda, respuestas generadas, errores.

---

## Comandos utiles

| Accion | Comando |
|---|---|
| Activar venv | `source venv/bin/activate` |
| Levantar OpenSearch | `podman start opensearch` |
| Parar OpenSearch | `podman stop opensearch` |
| Ver indices | `curl http://localhost:9200/_cat/indices?v` |
| Borrar contenedor (pierde datos) | `podman stop opensearch && podman rm opensearch` |
| Ingestar documentos | `python ingest_batch.py` |
| Levantar chat | `chainlit run chainlit_app.py` |
| Test batch | `python test_from_excel.py` |

---

## Notas

- Los datos persisten en OpenSearch mientras no borres el contenedor. Si haces `podman rm opensearch`, pierdes todo y debes repetir pasos 3-6.
- El pipeline de normalizacion (paso 4) tambien se debe recrear si borras el contenedor.
- `ingest_ui.py` sigue disponible si prefieres subir documentos por interfaz web (`chainlit run ingest_ui.py`).
- Si cambias el modelo de embeddings o sus dimensiones, debes borrar el indice y re-ingestar.