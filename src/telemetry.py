# src/telemetry.py

import logging
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.resources import Resource

from src.constants import SIGNOZ_ENDPOINT, SIGNOZ_SERVICE_NAME

logger = logging.getLogger(__name__)


def init_telemetry() -> None:
    """Inicializa OpenTelemetry con exportadores OTLP apuntando a SigNoz."""
    resource = Resource.create({"service.name": SIGNOZ_SERVICE_NAME})

    # Traces
    tracer_provider = TracerProvider(resource=resource)
    span_exporter = OTLPSpanExporter(endpoint=SIGNOZ_ENDPOINT, insecure=True)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    # Metrics
    metric_exporter = OTLPMetricExporter(endpoint=SIGNOZ_ENDPOINT, insecure=True)
    metric_reader = PeriodicExportingMetricReader(metric_exporter, export_interval_millis=15000)
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    logger.info(f"Telemetry initialized -> {SIGNOZ_ENDPOINT} (service: {SIGNOZ_SERVICE_NAME})")


# Tracer y meter globales
tracer = trace.get_tracer("carbot.rag")
meter = metrics.get_meter("carbot.rag")

# Métricas custom
query_counter = meter.create_counter(
    name="rag.queries.total",
    description="Total de queries procesadas por el RAG",
)
embedding_latency = meter.create_histogram(
    name="rag.embedding.duration_ms",
    description="Latencia de generación de embeddings (ms)",
    unit="ms",
)
search_latency = meter.create_histogram(
    name="rag.search.duration_ms",
    description="Latencia de búsqueda híbrida en OpenSearch (ms)",
    unit="ms",
)
llm_latency = meter.create_histogram(
    name="rag.llm.duration_ms",
    description="Latencia de llamada al LLM gateway (ms)",
    unit="ms",
)
search_results_count = meter.create_histogram(
    name="rag.search.results_count",
    description="Cantidad de resultados retornados por búsqueda",
)
