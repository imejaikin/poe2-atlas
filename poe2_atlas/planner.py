"""Explicit CLI-only Ollama adapter. No XML, findings, file paths or tools in the prompt."""
import argparse
import json
import re
import subprocess
import sys
from . import agent, builds


class Ollama:
    name = "ollama"
    def __init__(self, model, timeout=5):
        if not re.fullmatch(r"[a-zA-Z0-9._:-]{1,80}", model) or "cloud" in model.lower():
            raise ValueError("Choose an installed local model")
        self.model = model
        self.timeout = timeout

    def __call__(self, question):
        # Bound wall time even for a server trickling bytes. Never use proxies or redirects.
        try:
            result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", WORKER],
                                    input=request(self.model, question), capture_output=True,
                                    timeout=self.timeout, check=True)
            data = json.loads(result.stdout)
            if data.get("done") is not True or not 0 <= data["eval_count"] <= 48:
                raise ValueError("Generation limit")
            return json.loads(data["response"])
        except (subprocess.SubprocessError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Local planner unavailable") from exc


WORKER = """
import http.client, sys
conn = http.client.HTTPConnection('127.0.0.1', 11434, timeout=8)
conn.request('POST','/api/generate', sys.stdin.buffer.read(), {'Content-Type':'application/json'})
r = conn.getresponse()
data = r.read(16385)
if r.status != 200 or len(data)>16384:
    sys.exit(1)
sys.stdout.buffer.write(data)
"""


def request(model, question):
    return json.dumps(dict(model=model, stream=False, think=False, keep_alive=0,
        prompt="Classify this PoE2 build question. Use unknown if unclear or unsupported.\n"+question,
        options=dict(temperature=0, num_predict=48, num_ctx=1024),
        format=dict(type="object", required=["topic"], additionalProperties=False,
                    properties=dict(topic=dict(type="string", enum=[*agent.EXAMPLES,"unknown"]))))).encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("question")
    cli.add_argument("--demo", action="store_true")
    cli.add_argument("--ollama", help="Allow the question only to reach this trusted local model")
    args = cli.parse_args()
    provider = Ollama(args.ollama) if args.ollama else agent.NEAREST
    print(json.dumps(agent.answer(args.question, builds.DEMO if args.demo else builds.PERSONAL,
                                  planner=provider, budget=agent.Budget(timeout_ms=8000)), ensure_ascii=False))
