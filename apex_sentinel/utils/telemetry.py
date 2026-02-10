import logging

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource
from prometheus_client import Counter, Histogram, start_http_server

logger = logging.getLogger(__name__)

# Prometheus Metrics
MISSION_COUNTER = Counter('apex_missions_total', 'Total missions executed', ['status'])
AGENT_DURATION = Histogram('apex_agent_duration_seconds', 'Time spent in agent execution', ['agent_name'])
VULN_FOUND = Counter('apex_vulnerabilities_found', 'Total vulnerabilities found', ['severity'])

def setup_telemetry(service_name: str = "apex-sentinel"):
    """Initialize OpenTelemetry and Prometheus"""
    
    # Setup Tracing
    resource = Resource(attributes={"service.name": service_name})
    provider = TracerProvider(resource=resource)
    
    # For now, export to console. In prod, use OTLPExporter
    processor = BatchSpanProcessor(ConsoleSpanExporter())
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)
    
    # Start Prometheus metrics server on port 8000
    try:
        start_http_server(8000)
        logger.info("Prometheus metrics server started on port 8000")
    except Exception as e:
        logger.warning(f"Failed to start metrics server: {e}")

    return trace.get_tracer(service_name)

tracer = setup_telemetry()
