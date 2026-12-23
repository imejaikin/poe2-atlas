from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.util import find_spec
from threading import Thread
from unittest import TestCase, skipUnless
from unittest.mock import patch
import os

from poe2_atlas.lab import app_factory


def available():
    try:
        return all(find_spec(name) for name in (
            "fastapi","httpx","opentelemetry.exporter.otlp.proto.http.trace_exporter"))
    except ModuleNotFoundError:
        return False


@skipUnless(available(), "Needs lab, tracing and httpx")
class Telemetry(TestCase):
    def test_export_to_loopback_collector(self):
        from fastapi.testclient import TestClient
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
        payloads = []

        class Collector(BaseHTTPRequestHandler):
            def do_POST(self):
                payloads.append(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.end_headers()

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1",0),Collector) as collector:
            worker = Thread(target=collector.serve_forever,daemon=True)
            worker.start()
            env = {"OTEL_EXPORTER_OTLP_TRACES_ENDPOINT":f"http://127.0.0.1:{collector.server_port}/v1/traces",
                   "OTEL_RESOURCE_ATTRIBUTES":"example=privateResource","NO_PROXY":"127.0.0.1"}
            try:
                with patch.dict(os.environ,env,clear=True), TestClient(
                        app_factory(telemetry=True),base_url="http://127.0.0.1") as client:
                    result = client.post("/api/run/advise",json={"question":"privateQuestion"},
                                         headers={"X-Atlas-Lab":"1"})
                    self.assertEqual(result.status_code,200)
            finally:
                collector.shutdown()
                worker.join(3)

        self.assertEqual(len(payloads),1)
        record = ExportTraceServiceRequest.FromString(payloads[0]).resource_spans[0]
        self.assertEqual([x.key for x in record.resource.attributes],["service.name"])
        span = record.scope_spans[0].spans[0]
        self.assertEqual(span.name,"atlas.advise")
        self.assertEqual([x.key for x in span.attributes],["atlas.status"])
        self.assertNotIn(b"private",payloads[0])
