"""
Observability Module for Multi-Agent RCA System
Provides logging, tracing, and metrics collection
"""

import logging
import time
import json
from datetime import datetime
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from contextlib import contextmanager
from enum import Enum
import threading
from collections import defaultdict
import os

# Optional OpenTelemetry imports
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.trace import Status, StatusCode
    OPENTELEMETRY_AVAILABLE = True
except ImportError:
    OPENTELEMETRY_AVAILABLE = False

# Optional Azure Monitor imports
try:
    from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter
    AZURE_MONITOR_AVAILABLE = True
except ImportError:
    AZURE_MONITOR_AVAILABLE = False


# ==============================================================================
# STRUCTURED LOGGING
# ==============================================================================

class StructuredLogger:
    """
    Structured JSON logger for the RCA system.
    """
    
    def __init__(self, name: str, level: int = logging.INFO):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        
        # Remove existing handlers
        self.logger.handlers = []
        
        # Add structured handler
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredFormatter())
        self.logger.addHandler(handler)
    
    def _log(self, level: int, message: str, **kwargs):
        """Log with structured context."""
        extra = {
            "structured_data": kwargs,
            "timestamp": datetime.utcnow().isoformat()
        }
        self.logger.log(level, message, extra=extra)
    
    def info(self, message: str, **kwargs):
        self._log(logging.INFO, message, **kwargs)
    
    def debug(self, message: str, **kwargs):
        self._log(logging.DEBUG, message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        self._log(logging.WARNING, message, **kwargs)
    
    def error(self, message: str, **kwargs):
        self._log(logging.ERROR, message, **kwargs)
    
    def critical(self, message: str, **kwargs):
        self._log(logging.CRITICAL, message, **kwargs)


class StructuredFormatter(logging.Formatter):
    """JSON formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": getattr(record, 'timestamp', datetime.utcnow().isoformat()),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno
        }
        
        # Add structured data if present
        if hasattr(record, 'structured_data'):
            log_data["data"] = record.structured_data
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        return json.dumps(log_data)


# ==============================================================================
# TRACING
# ==============================================================================

@dataclass
class SpanContext:
    """Context for a trace span."""
    span_id: str
    trace_id: str
    parent_id: Optional[str]
    name: str
    start_time: float
    end_time: Optional[float] = None
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)
    status: str = "OK"


class SimpleTracer:
    """
    Simple tracer implementation when OpenTelemetry is not available.
    """
    
    def __init__(self, service_name: str):
        self.service_name = service_name
        self._spans: Dict[str, SpanContext] = {}
        self._current_span: Optional[SpanContext] = None
        self._lock = threading.Lock()
    
    def _generate_id(self) -> str:
        import uuid
        return str(uuid.uuid4())[:16]
    
    @contextmanager
    def start_span(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Start a new span."""
        span_id = self._generate_id()
        trace_id = self._current_span.trace_id if self._current_span else self._generate_id()
        parent_id = self._current_span.span_id if self._current_span else None
        
        span = SpanContext(
            span_id=span_id,
            trace_id=trace_id,
            parent_id=parent_id,
            name=name,
            start_time=time.time(),
            attributes=attributes or {}
        )
        
        with self._lock:
            self._spans[span_id] = span
            previous_span = self._current_span
            self._current_span = span
        
        try:
            yield span
            span.status = "OK"
        except Exception as e:
            span.status = f"ERROR: {str(e)}"
            raise
        finally:
            span.end_time = time.time()
            with self._lock:
                self._current_span = previous_span
    
    def add_event(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Add an event to the current span."""
        if self._current_span:
            self._current_span.events.append({
                "name": name,
                "timestamp": time.time(),
                "attributes": attributes or {}
            })
    
    def set_attribute(self, key: str, value: Any):
        """Set an attribute on the current span."""
        if self._current_span:
            self._current_span.attributes[key] = value
    
    def get_span_data(self, span_id: str) -> Optional[Dict[str, Any]]:
        """Get span data."""
        span = self._spans.get(span_id)
        if span:
            return {
                "span_id": span.span_id,
                "trace_id": span.trace_id,
                "parent_id": span.parent_id,
                "name": span.name,
                "duration_ms": int((span.end_time - span.start_time) * 1000) if span.end_time else None,
                "attributes": span.attributes,
                "events": span.events,
                "status": span.status
            }
        return None


class OpenTelemetryTracer:
    """
    OpenTelemetry-based tracer for production use.
    """
    
    def __init__(self, service_name: str, connection_string: Optional[str] = None):
        self.service_name = service_name
        
        # Create resource
        resource = Resource.create({"service.name": service_name})
        
        # Create tracer provider
        provider = TracerProvider(resource=resource)
        
        # Add exporters
        if connection_string and AZURE_MONITOR_AVAILABLE:
            azure_exporter = AzureMonitorTraceExporter(connection_string=connection_string)
            provider.add_span_processor(BatchSpanProcessor(azure_exporter))
        else:
            # Console exporter for development
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        
        trace.set_tracer_provider(provider)
        self._tracer = trace.get_tracer(service_name)
    
    @contextmanager
    def start_span(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Start a new span using OpenTelemetry."""
        with self._tracer.start_as_current_span(name, attributes=attributes) as span:
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                raise
    
    def add_event(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Add event to current span."""
        span = trace.get_current_span()
        if span:
            span.add_event(name, attributes=attributes)
    
    def set_attribute(self, key: str, value: Any):
        """Set attribute on current span."""
        span = trace.get_current_span()
        if span:
            span.set_attribute(key, value)


# ==============================================================================
# METRICS
# ==============================================================================

@dataclass
class MetricPoint:
    """A single metric data point."""
    name: str
    value: float
    timestamp: float
    labels: Dict[str, str] = field(default_factory=dict)
    metric_type: str = "gauge"  # gauge, counter, histogram


class MetricsCollector:
    """
    Collects and aggregates metrics for the RCA system.
    """
    
    def __init__(self, observability_manager: 'ObservabilityManager'):
        self.manager = observability_manager
        self._metrics: List[MetricPoint] = []
        self._counters: Dict[str, float] = defaultdict(float)
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, List[float]] = defaultdict(list)
        self._lock = threading.Lock()
    
    def increment_counter(self, name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None):
        """Increment a counter metric."""
        with self._lock:
            key = f"{name}:{json.dumps(labels or {}, sort_keys=True)}"
            self._counters[key] += value
            
            self._metrics.append(MetricPoint(
                name=name,
                value=self._counters[key],
                timestamp=time.time(),
                labels=labels or {},
                metric_type="counter"
            ))
    
    def set_gauge(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Set a gauge metric."""
        with self._lock:
            key = f"{name}:{json.dumps(labels or {}, sort_keys=True)}"
            self._gauges[key] = value
            
            self._metrics.append(MetricPoint(
                name=name,
                value=value,
                timestamp=time.time(),
                labels=labels or {},
                metric_type="gauge"
            ))
    
    def record_histogram(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Record a histogram value."""
        with self._lock:
            key = f"{name}:{json.dumps(labels or {}, sort_keys=True)}"
            self._histograms[key].append(value)
            
            self._metrics.append(MetricPoint(
                name=name,
                value=value,
                timestamp=time.time(),
                labels=labels or {},
                metric_type="histogram"
            ))
    
    def record_agent_task(self, agent_role: 'AgentRole', status: 'TaskStatus', duration_ms: int):
        """Record an agent task metric."""
        from .multi_agent_framework import AgentRole, TaskStatus
        
        self.increment_counter(
            "rca.agent.tasks.total",
            labels={"agent": agent_role.value, "status": status.value}
        )
        
        self.record_histogram(
            "rca.agent.task.duration_ms",
            duration_ms,
            labels={"agent": agent_role.value}
        )
        
        self.manager.logger.info(
            "Agent task completed",
            agent=agent_role.value,
            status=status.value,
            duration_ms=duration_ms
        )
    
    def record_investigation_complete(self, investigation_id: str, duration_ms: int):
        """Record investigation completion."""
        self.increment_counter("rca.investigations.completed")
        self.record_histogram("rca.investigation.duration_ms", duration_ms)
        
        self.manager.logger.info(
            "Investigation completed",
            investigation_id=investigation_id,
            duration_ms=duration_ms
        )
    
    def record_investigation_error(self, investigation_id: str, error: str):
        """Record investigation error."""
        self.increment_counter("rca.investigations.failed")
        
        self.manager.logger.error(
            "Investigation failed",
            investigation_id=investigation_id,
            error=error
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all collected metrics."""
        with self._lock:
            summary = {
                "counters": dict(self._counters),
                "gauges": dict(self._gauges),
                "histograms": {}
            }
            
            for key, values in self._histograms.items():
                if values:
                    summary["histograms"][key] = {
                        "count": len(values),
                        "sum": sum(values),
                        "min": min(values),
                        "max": max(values),
                        "avg": sum(values) / len(values)
                    }
            
            return summary


# ==============================================================================
# INVESTIGATION TRACER
# ==============================================================================

class InvestigationTracer:
    """
    Specialized tracer for RCA investigations.
    Provides convenience methods for tracing investigation phases.
    """
    
    def __init__(self, observability_manager: 'ObservabilityManager'):
        self.manager = observability_manager
    
    @contextmanager
    def trace_investigation(self, investigation_id: str, question: str):
        """Trace an entire investigation."""
        with self.manager.tracer.start_span(
            "rca.investigation",
            attributes={
                "investigation_id": investigation_id,
                "question": question[:100]  # Truncate for safety
            }
        ) as span:
            self.manager.logger.info(
                "Starting investigation",
                investigation_id=investigation_id,
                question=question
            )
            
            try:
                yield span
            finally:
                self.manager.logger.info(
                    "Investigation ended",
                    investigation_id=investigation_id
                )
    
    @contextmanager
    def trace_phase(self, phase_name: str):
        """Trace an investigation phase."""
        with self.manager.tracer.start_span(
            f"rca.phase.{phase_name}",
            attributes={"phase": phase_name}
        ) as span:
            self.manager.logger.debug(f"Starting phase: {phase_name}")
            
            try:
                yield span
            finally:
                self.manager.logger.debug(f"Completed phase: {phase_name}")
    
    @contextmanager
    def trace_agent_call(self, agent_name: str, task_id: str):
        """Trace an agent call."""
        with self.manager.tracer.start_span(
            f"rca.agent.{agent_name}",
            attributes={
                "agent": agent_name,
                "task_id": task_id
            }
        ) as span:
            yield span
    
    @contextmanager
    def trace_tool_call(self, tool_name: str):
        """Trace a tool call."""
        with self.manager.tracer.start_span(
            f"rca.tool.{tool_name}",
            attributes={"tool": tool_name}
        ) as span:
            yield span


# ==============================================================================
# OBSERVABILITY MANAGER
# ==============================================================================

class ObservabilityManager:
    """
    Central manager for all observability components.
    """
    
    def __init__(
        self,
        service_name: str = "rca-multi-agent",
        enabled: bool = True,
        log_level: int = logging.INFO,
        azure_connection_string: Optional[str] = None
    ):
        self.service_name = service_name
        self.enabled = enabled
        
        # Initialize logger
        self.logger = StructuredLogger(service_name, level=log_level)
        
        # Initialize tracer
        if enabled and OPENTELEMETRY_AVAILABLE:
            self.tracer = OpenTelemetryTracer(
                service_name,
                connection_string=azure_connection_string or os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
            )
        else:
            self.tracer = SimpleTracer(service_name)
        
        self.logger.info(
            "Observability initialized",
            service=service_name,
            opentelemetry_available=OPENTELEMETRY_AVAILABLE,
            azure_monitor_available=AZURE_MONITOR_AVAILABLE
        )
    
    @contextmanager
    def span(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Create a span using the configured tracer."""
        with self.tracer.start_span(name, attributes) as span:
            yield span
    
    def event(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """Record an event in the current span."""
        self.tracer.add_event(name, attributes)
    
    def attribute(self, key: str, value: Any):
        """Set an attribute on the current span."""
        self.tracer.set_attribute(key, value)


# ==============================================================================
# CONVENIENCE FUNCTIONS
# ==============================================================================

def create_span(name: str, attributes: Optional[Dict[str, Any]] = None):
    """Create a traced span."""
    # This would use a global observability manager in practice
    pass


def record_metric(name: str, value: float, labels: Optional[Dict[str, str]] = None):
    """Record a metric."""
    # This would use a global metrics collector in practice
    pass


# ==============================================================================
# DASHBOARD DATA
# ==============================================================================

class DashboardDataCollector:
    """
    Collects data for observability dashboards.
    """
    
    def __init__(self, metrics: MetricsCollector):
        self.metrics = metrics
    
    def get_agent_performance(self) -> Dict[str, Any]:
        """Get agent performance data for dashboard."""
        summary = self.metrics.get_summary()
        
        agents = ["data_retrieval", "hypothesis_generator", "rca_analyst", 
                  "report_generator", "validator", "insight_synthesizer"]
        
        performance = {}
        for agent in agents:
            hist_key = f"rca.agent.task.duration_ms:{{\"agent\": \"{agent}\"}}"
            if hist_key in summary.get("histograms", {}):
                performance[agent] = summary["histograms"][hist_key]
            else:
                performance[agent] = {"count": 0, "avg": 0}
        
        return performance
    
    def get_investigation_summary(self) -> Dict[str, Any]:
        """Get investigation summary for dashboard."""
        summary = self.metrics.get_summary()
        
        return {
            "total_completed": summary.get("counters", {}).get(
                "rca.investigations.completed:{}", 0
            ),
            "total_failed": summary.get("counters", {}).get(
                "rca.investigations.failed:{}", 0
            ),
            "avg_duration_ms": summary.get("histograms", {}).get(
                "rca.investigation.duration_ms:{}", {}
            ).get("avg", 0)
        }
