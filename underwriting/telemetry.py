"""
Langfuse Telemetry and Multi-Agent Audit Tracing Adapter.
Captures distributed traces for A2A agent discovery, task lifecycles,
and consistency mismatch evaluations.
"""

import time
import uuid
from typing import Dict, Any, List, Optional

class TelemetrySpan:
    def __init__(self, trace_id: str, span_name: str, parent_id: Optional[str] = None):
        self.span_id = f"spn-{uuid.uuid4().hex[:8]}"
        self.trace_id = trace_id
        self.span_name = span_name
        self.parent_id = parent_id
        self.start_time = time.time()
        self.end_time: Optional[float] = None
        self.inputs: Dict[str, Any] = {}
        self.outputs: Dict[str, Any] = {}
        self.status = "RUNNING"
        self.metadata: Dict[str, Any] = {}

    def end(self, outputs: Optional[Dict[str, Any]] = None, status: str = "SUCCESS"):
        self.end_time = time.time()
        if outputs:
            self.outputs = outputs
        self.status = status

    def to_dict(self) -> Dict[str, Any]:
        duration_ms = round(((self.end_time or time.time()) - self.start_time) * 1000, 2)
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "span_name": self.span_name,
            "parent_id": self.parent_id,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": duration_ms,
            "status": self.status,
            "inputs": self.inputs,
            "outputs": self.outputs,
            "metadata": self.metadata
        }

class LangfuseTraceLogger:
    def __init__(self):
        self.traces: Dict[str, Dict[str, Any]] = {}
        self.spans: Dict[str, List[TelemetrySpan]] = {}

    def start_trace(self, trace_name: str, applicant_id: str) -> str:
        trace_id = f"trc-{uuid.uuid4().hex[:10]}"
        self.traces[trace_id] = {
            "trace_id": trace_id,
            "trace_name": trace_name,
            "applicant_id": applicant_id,
            "start_time": time.time(),
            "status": "RUNNING",
            "spans_count": 0
        }
        self.spans[trace_id] = []
        return trace_id

    def create_span(self, trace_id: str, span_name: str, inputs: Optional[Dict[str, Any]] = None) -> TelemetrySpan:
        span = TelemetrySpan(trace_id, span_name)
        if inputs:
            span.inputs = inputs
        if trace_id in self.spans:
            self.spans[trace_id].append(span)
            self.traces[trace_id]["spans_count"] = len(self.spans[trace_id])
        return span

    def end_trace(self, trace_id: str, status: str = "COMPLETED"):
        if trace_id in self.traces:
            self.traces[trace_id]["status"] = status
            self.traces[trace_id]["end_time"] = time.time()
            self.traces[trace_id]["total_duration_ms"] = round(
                (self.traces[trace_id]["end_time"] - self.traces[trace_id]["start_time"]) * 1000, 2
            )

    def get_trace_details(self, trace_id: str) -> Optional[Dict[str, Any]]:
        trace = self.traces.get(trace_id)
        if not trace:
            return None
        return {
            **trace,
            "spans": [s.to_dict() for s in self.spans.get(trace_id, [])]
        }

    def get_recent_traces(self, limit: int = 10) -> List[Dict[str, Any]]:
        return list(reversed(list(self.traces.values())))[:limit]

# Global telemetry logger instance
GLOBAL_TRACER = LangfuseTraceLogger()
