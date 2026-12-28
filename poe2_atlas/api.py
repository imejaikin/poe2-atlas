"""Versioned HTTP contracts derived from the same argument definitions as MCP."""
from typing import Literal
from fastapi import Header
from pydantic import BaseModel, ConfigDict, Field, create_model

from . import service


class Failure(BaseModel):
    code: Literal["origin", "oversize", "invalid", "busy", "unavailable"]
    detail: str


RESPONSES = {code:{"model":Failure,"description":description} for code,description in (
    (403,"Invalid origin or missing X-Atlas-Lab header"),
    (413,"Request exceeds 32,000 bytes or lacks a size"),
    (422,"Arguments or scenario are invalid"),
    (429,"Capacity exhausted or queue wait exceeded"),
    (503,"Required local dependency unavailable"))}


def request_type(name, schema):
    fields = {}
    for key,rule in schema["properties"].items():
        kind = rule["type"]
        attrs = {"description":rule.get("description")}
        if kind=="array":
            item = request_type(name+key.title()+"Entry",rule["items"])
            annotation = list[item]
            attrs.update(min_length=rule["minItems"],max_length=rule["maxItems"])
        elif "enum" in rule:
            annotation = Literal[tuple(rule["enum"])]
        else:
            annotation = {"boolean":bool, "integer":int, "number":float, "string":str}[kind]
            if kind=="string":
                attrs.update(min_length=1,max_length=rule.get("maxLength",5000 if key=="item" else 180))
            if "minimum" in rule:
                attrs.update(ge=rule["minimum"],le=rule["maximum"])
        default = ... if key in schema["required"] else None
        fields[key] = (annotation,Field(default,**attrs))
    config = ConfigDict(strict=True,extra="forbid",allow_inf_nan=False,
                        json_schema_extra={"oneOf":schema["oneOf"]} if "oneOf" in schema else {})
    return create_model(name,__config__=config,**fields)


def bind(app, run, personal):
    def endpoint(tool, model):
        async def submit(body: model, x_atlas_lab: Literal["1"] = Header(...)):
            return await run(tool,body.model_dump(exclude_unset=True))
        return submit

    if personal:
        fields = {"league":service.TRADE["league"],"item_id":{"type":"string","maxLength":64},
                  "kind":{"type":"string","enum":["market","sale","estimate"]},
                  "currency":service.TRADE["currency"],"amount":service.PRICE,"cost":service.PRICE,
                  "token":{"type":"string","maxLength":100},"note":{"type":"string","maxLength":1200},
                  "distinct_sale":{"type":"boolean","description":"Confirm another sale after a possible_duplicate warning."},
                  "projection":{"type":"string","maxLength":160},"hours":{"type":"number","minimum":0,"maximum":1e6},
                  "listings":service.evidence(ages=True),"sales":service.evidence()}
        model = request_type("JournalEvent",dict(properties=fields,required=["league","item_id","kind"]))
        app.add_api_route("/api/v1/run/loot_record",endpoint("loot_record",model),methods=["POST"],
                          responses=RESPONSES,operation_id="loot_record")
    for tool in ("checked_answer","compare_drop","check_snapshot","upgrade_plan","verify_claims","compare_build","graph_rag","route","advise","connections","rag","brief","simulate","optimize","character","build_audit","respec","trade_search","compare_offers","loot_batch","price_signal","loot_history"):
        if tool=="loot_history" and not personal:
            continue
        spec=(service.tool("character","Inspect equipped items, allocated passives, adjacent nodes and audit findings.")
              if tool=="character" else service.TOOLS["advise" if tool=="route" else tool])
        schema=spec["inputSchema"]
        if tool=="route" or (tool=="advise" and not personal):
            schema=dict(properties={"question":schema["properties"]["question"]},required=["question"])
        model=request_type(tool.title()+"Request",schema)
        action=endpoint(tool,model)
        for prefix in ("/api/run/","/api/v1/run/"):
            app.add_api_route(prefix+tool,action,methods=["POST"],responses=RESPONSES,
                              include_in_schema=prefix.startswith("/api/v1/"),operation_id=tool,
                              description="Classify a question locally." if tool=="route" else spec["description"])
