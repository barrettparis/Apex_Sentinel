import logging

logger = logging.getLogger(__name__)

# Optional imports for Telemetry
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.resources import Resource
    OPENTELEMETRY_AVAILABLE = True
except ImportError:
    OPENTELEMETRY_AVAILABLE = False

try:
    from prometheus_client import Counter, Histogram, start_http_server
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

# Dummy classes for when dependencies are missing or initialization fails
class DummySpan:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def set_attribute(self, *args, **kwargs): return self
    def set_status(self, *args, **kwargs): return self
    def record_exception(self, *args, **kwargs): return self
    def end(self, *args, **kwargs): pass
    def is_recording(self): return False

class DummyTracer:
    def start_span(self, *args, **kwargs): return DummySpan()
    def start_as_current_span(self, *args, **kwargs): return DummySpan()

class DummyMetric:
    def __init__(self, *args, **kwargs): pass
    def inc(self, *args, **kwargs): pass
    def observe(self, *args, **kwargs): pass
    def labels(self, *args, **kwargs): return self

# Initialize Metrics (Real or Dummy)
if PROMETHEUS_AVAILABLE:
    MISSION_COUNTER = Counter('apex_missions_total', 'Total missions executed', ['status'])
    AGENT_DURATION = Histogram('apex_agent_duration_seconds', 'Time spent in agent execution', ['agent_name'])
    VULN_FOUND = Counter('apex_vulnerabilities_found', 'Total vulnerabilities found', ['severity'])
else:
    MISSION_COUNTER = DummyMetric()
    AGENT_DURATION = DummyMetric()
    VULN_FOUND = DummyMetric()

def setup_telemetry(service_name: str = "apex-sentinel"):
    """Initialize OpenTelemetry and Prometheus if available"""
    
    tracer = None

    if OPENTELEMETRY_AVAILABLE:
        try:
            # Check if a provider is already configured to avoid overriding error
            current_provider = trace.get_tracer_provider()
            if not isinstance(current_provider, TracerProvider):
                # Setup Tracing
                resource = Resource(attributes={"service.name": service_name})
                provider = TracerProvider(resource=resource)
                
                # For now, export to console. In prod, use OTLPExporter
                processor = BatchSpanProcessor(ConsoleSpanExporter())
                provider.add_span_processor(processor)
                trace.set_tracer_provider(provider)
            
            tracer = trace.get_tracer(service_name)
        except Exception as e:
            logger.warning(f"Failed to setup OpenTelemetry: {e}")
    
    if PROMETHEUS_AVAILABLE:
        # Start Prometheus metrics server on port 8001 to avoid conflict with Uvicorn (8000)
        try:
            start_http_server(8001)
            logger.info("Prometheus metrics server started on port 8001")
        except Exception as e:
            logger.warning(f"Failed to start metrics server (port might be in use): {e}")
    else:
        logger.info("Prometheus client not found. Metrics will be disabled.")

    return tracer if tracer else DummyTracer()

tracer = setup_telemetry()
