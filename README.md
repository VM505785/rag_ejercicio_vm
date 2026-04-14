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
cd rag_ejercicio_vm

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
---

## Observabilidad con SigNoz (OpenTelemetry)

El sistema esta instrumentado con OpenTelemetry para enviar traces y metricas a SigNoz, permitiendo monitorear el rendimiento de cada etapa del pipeline RAG.

### Arquitectura de telemetria

```text
chainlit_app.py
  +-- init_telemetry()  -> inicializa OTEL al arrancar
        +-- OTLP gRPC (localhost:4317) -> SigNoz OTel Collector ->ClickHouse

Spans (traces):
  rag_pipeline 
    +-- generate_embedding
    +-- hybrid_search
    +-- llm_call
```

Archivos involucrados:
- `src/telemetry.py`: inicializacion de OpenTelemetry (tracer, meter, metricas custom)
- `src/constants.py`: variables `SIGNOZ_ENDPOINT` y `SIGNOZ_SERVICE_NAME`
- `src/chat.py`: spans `rag_pipeline` y `llm_call`
- `src/embeddings.py`: span `generate_embedding`
- `src/opensearch.py`: span `hybrid_search`

### 1. Instalar dependencias de OpenTelemetry

```bash
source venv/bin/activate
pip install opentelemetry-api==1.29.0 opentelemetry-sdk==1.29.0 opentelemetry-exporter-otlp-proto-grpc==1.29.0
```

### 2. Levantar SigNoz con Podman

```bash
# Clonar el repo de SigNoz
git clone -b main https://github.com/SigNoz/signoz.git /tmp/signoz

# (Podman rootless) Comentar ulimits que causan error de permisos
sed -i '/ulimits:/,/nproc: 65535/ s/^/#/' /tmp/signoz/deploy/docker/docker-compose.yaml

# Instalar podman-compose si no lo tienes
pip install podman-compose

# Configurar Docker Hub como registry (si no esta configurado)
sudo bash -c 'echo "unqualified-search-registries = [\"docker.io\"]" >> /etc/containers/registries.conf'

# Levantar SigNoz
podman-compose -f /tmp/signoz/deploy/docker/docker-compose.yaml up -d
```

Verificar que los contenedores esten corriendo:

```bash
podman ps -a --format "{{.Names}} {{.Ports}}" | grep signoz
```

Deberias ver:
- `signoz` en puerto `8080` (UI web)
- `signoz-otel-collector` en puertos `4317-4318` (receptor OTLP)
- `signoz-clickhouse` (almacenamiento)
- `signoz-zookeeper-1` (coordinacion de ClickHouse)

### 3. Configurar endpoint (opcional)

Por defecto apunta a `localhost:4317`. Si SigNoz esta en otro host, agregar en `.env`:

```
SIGNOZ_ENDPOINT=http://tu-host:4317
SIGNOZ_SERVICE_NAME=carbot-rag
```

### 4. Levantar la app y verificar

```bash
chainlit run chainlit_app.py
```

Hacer algunas preguntas en el chat y abrir `http://localhost:8080`. En la seccion Services debe aparecer `carbot-rag`.

### Metricas del dashboard

El dashboard en SigNoz contiene los siguientes paneles:

| Panel | Fuente | Que mide |
|---|---|---|
| Latencia RAG Pipeline (P50 / P95) | Traces: `name = 'rag_pipeline'` | Tiempo total de una consulta completa: embedding + busqueda + LLM. P50 es la mediana, P95 el peor caso tipico. Si P95 sube mucho vs P50, hay queries que se atascan. |
| Latencia Embeddings (P50 / P95) | Traces: `name = 'generate_embedding'` | Tiempo que tarda el gateway en generar el vector de la query. Depende de la latencia de red al gateway y del modelo de embeddings. |
| Latencia Busqueda OpenSearch (P50 / P95) | Traces: `name = 'hybrid_search'` | Tiempo de la busqueda hibrida (texto + KNN) en OpenSearch. Si sube, puede ser que el indice crecio mucho o que OpenSearch necesita mas recursos. |
| Latencia LLM Gateway (P50 / P95) | Traces: `name = 'llm_call'` | Tiempo hasta el primer byte de respuesta del LLM (TTFB). Es tipicamente el cuello de botella mas grande del pipeline. Varia segun modelo y carga del gateway. |
| Resultados Promedio por Busqueda | Metrics: `rag_search_results_count` | Promedio de documentos retornados por busqueda. Si baja de lo esperado (default 5), puede indicar problemas con el indice o la query. |

![Captura de Pantalla Signoz Carbot](images/signoz_carbot.png)

### Metricas custom disponibles

Ademas de los traces, se exportan estas metricas como contadores/histogramas:

- `rag.queries.total`: contador total de queries procesadas (etiquetado por modelo)
- `rag.embedding.duration_ms`: histograma de latencia de embeddings en ms
- `rag.search.duration_ms`: histograma de latencia de busqueda en ms
- `rag.llm.duration_ms`: histograma de latencia del LLM en ms
- `rag.search.results_count`: histograma de cantidad de resultados por busqueda

Estas metricas se pueden usar en SigNoz (Metrics Explorer) con los nombres convertidos a guiones bajos: `rag_queries_total`, `rag_embedding_duration_ms`, etc.

### Comandos utiles de SigNoz

| Accion | Comando |
|---|---|
| Levantar SigNoz | `podman-compose -f /tmp/signoz/deploy/docker/docker-compose.yaml up -d` |
| Parar SigNoz | `podman-compose -f /tmp/signoz/deploy/docker/docker-compose.yaml down` |
| Ver contenedores | `podman ps -a --format "{{.Names}} {{.Ports}}" \| grep signoz` |
| UI de SigNoz | `http://localhost:8080` |

