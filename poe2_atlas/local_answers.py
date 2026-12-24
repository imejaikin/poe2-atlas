"""Optional sequential Ollama adapter for the fixed, public question set only."""
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import json

from . import answers

SCHEMA = {
    "type": "object", "required": ["status", "claims"], "additionalProperties": False,
    "properties": {
        "status": {"type":"string", "enum":["answer","external","clarify","unknown"]},
        "claims": {"type":"array", "maxItems":8, "items":{
            "type":"object", "required":["text","page","quote"], "additionalProperties":False,
            "properties":{key:{"type":"string","minLength":1,"maxLength":size}
                          for key,size in (("text",1200),("page",240),("quote",500))}
        }},
    },
}


def request(path, payload=None):
    """Fixed loopback address, no redirects, proxy settings or automatic downloads."""
    with closing(HTTPConnection("127.0.0.1",11434,timeout=240)) as conn:
        body = json.dumps(payload).encode() if payload is not None else None
        try:
            conn.request("POST" if body else "GET", "/api/" + path, body,
                         headers={"Content-Type":"application/json"})
            res = conn.getresponse()
            if res.status != 200:
                raise ValueError(f"Ollama returned HTTP {res.status}")
            data = json.loads(res.read(2_000_000))
        except HTTPException as error:
            raise ValueError("Invalid local Ollama response") from error
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object from Ollama")
    return data


def generate(model, packet, destination):
    """Checkpoint only complete replies. Resume only on the same weights and prompts."""
    if not model or "cloud" in model.casefold() or "/" in model:
        raise ValueError("Specify a local Ollama tag, including its version")
    info = next((row for row in request("tags")["models"] if row["name"] == model), None)
    if not info or not info.get("digest") or not info.get("size"):
        raise ValueError("Install the model separately and use its exact local tag")
    details = request("show", {"model":model})
    if details.get("remote_model") or details.get("remote_host") or not details.get("model_info"):
        raise ValueError("Use a local model with available weights")
    identity = model + "@" + info["digest"]
    run = dict(model=identity, packet_sha256=answers.digest(packet), answers={})
    if destination.exists():
        saved = answers.read(destination)
        answers.require_fields(saved, run)
        if saved["model"] != identity or saved["packet_sha256"] != run["packet_sha256"]:
            raise ValueError("Model or prompts have changed. Use a new output directory.")
        run = saved
    for key, prompt in packet["questions"].items():
        if key in run["answers"]:
            continue
        if key in packet.get("guards", {}):
            answer = dict(status=packet["guards"][key], claims=[])
        else:
            reply = request("generate", dict(model=model, stream=False, format=SCHEMA, think=False,
                            system=packet["instructions"], prompt=json.dumps(prompt,ensure_ascii=False),
                            options={"temperature":0, "seed":42, "num_predict":1024}))
            if not reply.get("done") or reply.get("done_reason") == "length":
                raise ValueError("Incomplete model response for " + key)
            answer = json.loads(reply["response"])
            if "guards" in packet and answer == {"status":"answer","claims":[]}:
                # A blank answer never earns credit. Keep its original payload for inspection.
                rejected = destination.with_suffix(".rejected.json")
                failures = answers.read(rejected) if rejected.exists() else {}
                failures[key] = answer
                answers.write(rejected, failures)
                answer = dict(status="unknown",claims=[])
        answers.validate_answer(answer)
        run["answers"][key] = answer
        temp = destination.with_suffix(".tmp")
        answers.write(temp, run)
        temp.replace(destination)
    return run
