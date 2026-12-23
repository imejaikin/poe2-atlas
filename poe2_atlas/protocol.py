PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def text_arg(description):
    return {"type": "string", "description": description}


def tool(name, description, properties=None, required=()):
    return {
        "name": name, "description": description,
        "annotations": {"readOnlyHint": True, "destructiveHint": False,
                        "idempotentHint": True, "openWorldHint": False},
        "inputSchema": {"type": "object", "properties": properties or {},
                        "required": list(required), "additionalProperties": False},
    }


def rpc(_directory, message):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return {"error": {"code": -32600, "message": "Invalid Request"}, "id": None}
    if "id" not in message:
        return None
    request_id = message["id"]
    method = message["method"]
    params = message.get("params", {})
    response = {"id": request_id}
    if not isinstance(params, dict):
        response["error"] = {"code": -32602, "message": "Invalid params"}
    elif method == "initialize":
        requested = params.get("protocolVersion")
        response["result"] = {
            "protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[0],
            "capabilities": {"tools": {"listChanged": False}},
        }
    elif method == "ping":
        response["result"] = {}
    elif method in {"resources/list", "resources/templates/list", "prompts/list"}:
        key = {"resources/list": "resources", "resources/templates/list": "resourceTemplates",
               "prompts/list": "prompts"}[method]
        response["result"] = {key: []}
    else:
        response["error"] = {"code": -32601, "message": "Method not found"}
    return response
