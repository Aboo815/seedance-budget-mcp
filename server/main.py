#!/usr/bin/env python3
"""MCP server (stdio) for Seedance video with a spending limit. Python 3.9+, standard library only."""
import datetime
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import seedance as sd  # noqa: E402

VERSION = "0.1.0"
PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
TASK_ID = re.compile(r"[A-Za-z0-9_.:-]{1,200}")


def env(name):
    """Unset optional settings can arrive empty or as a literal ${...} placeholder."""
    value = os.environ.get(name, "").strip()
    return "" if value.startswith("${") else value


def out_dir():
    return Path(env("SEEDANCE_OUTPUT_DIR") or Path.home() / "seedance-videos").expanduser()


def budget():
    raw = env("SEEDANCE_BUDGET_USD") or "3"
    try:
        value = float(raw)
    except ValueError:
        value = -1
    if not 0 <= value < float("inf"):
        raise sd.Stop(f"SEEDANCE_BUDGET_USD is not a valid amount: {raw}")
    return value


def setup():
    if not env("SEEDANCE_LEDGER"):
        os.environ["SEEDANCE_LEDGER"] = str(out_dir() / "ledger.json")
    if not env("PXROUTER_API_KEY"):
        os.environ.pop("PXROUTER_API_KEY", None)


def task(a):
    if not TASK_ID.fullmatch(a["task_id"]):
        raise sd.Stop("That is not a valid task ID.")
    return a["task_id"]


def estimate_cost(a):
    model, res, takes = a.get("model", "seedance-2.5-yh"), a.get("resolution", "720p"), a.get("takes", 1)
    if takes < 1:
        raise sd.Stop("takes must be at least 1.")
    one = sd.cost(model, res, a.get("seconds", 5))
    return {"model": model, "resolution": res, "usd_per_take": round(one, 4), "takes": takes,
            "usd_total": round(one * takes, 4), "prices_checked": sd.PRICES_CHECKED, "prices_url": sd.PRICES_URL}


def plan_shots(a):
    model, sec, shots, takes = a.get("model", "seedance-2.5-yh"), a.get("seconds", 5), a["shots"], a.get("takes", 3)
    if shots < 1 or takes < 1:
        raise sd.Stop("shots and takes must be at least 1.")
    final = sd.cost(model, a.get("final_resolution", "720p"), sec) * shots
    draft = sd.cost(model, a.get("draft_resolution", "480p"), sec) * shots * takes
    return {"draft_then_final_usd": round(draft + final, 4), "all_at_final_usd": round(final * takes, 4),
            "cheaper": "draft_then_final" if draft + final < final * takes else "all_at_final",
            "prices_checked": sd.PRICES_CHECKED}


def start_video(a):
    model, res, sec = a.get("model", "seedance-2.5-yh"), a.get("resolution", "720p"), a.get("seconds", 5)
    ratio = a.get("aspect_ratio", "16:9")
    if ratio not in sd.RATIOS:
        raise sd.Stop(f"aspect_ratio must be one of: {', '.join(sd.RATIOS)}")
    usd = sd.cost(model, res, sec)
    if usd > a["approved_usd"]:
        raise sd.Stop(f"This take costs about ${usd:.4f}, over the approved ${a['approved_usd']:.4f}. Nothing was submitted.")
    out_dir().mkdir(parents=True, exist_ok=True)
    rows = sd.load_ledger()
    used, limit = sd.spent(rows), budget()
    if used + usd > limit:
        raise sd.Stop(f"About ${usd:.4f} plus ${used:.4f} already used is over the ${limit:.2f} budget. Nothing was submitted. "
                      "Only the user can raise it, in this server's settings.")
    body = {"model": model, "prompt": a["prompt"], "seconds": sec, "resolution": res, "aspect_ratio": ratio,
            "generate_audio": a.get("audio", False)}
    if a.get("first_frame_url"):
        if not a["first_frame_url"].startswith("https://"):
            raise sd.Stop("first_frame_url must be a public https link.")
        body["input_reference"] = a["first_frame_url"]
    task_id = sd.submit(body)
    rows.append({"id": task_id, "time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                 "model": model, "resolution": res, "seconds": sec, "usd": round(usd, 4), "prompt": a["prompt"],
                 "status": "queued", "kept": False})
    sd.save_ledger(rows)
    return {"task_id": task_id, "status": "queued", "estimated_usd": round(usd, 4),
            "next": "Call check_video in about 30 seconds. Do not start it again."}


def check_video(a):
    task_id = task(a)
    with sd.get("/v1/videos/" + urllib.parse.quote(task_id, safe="")) as res:
        data = json.load(res)
    status = data.get("status", "unknown")
    sd.set_status(task_id, status=status)
    result = {"task_id": task_id, "status": status}
    if (data.get("error") or {}).get("message"):
        result["error"] = data["error"]["message"]
    return result


def download_video(a):
    task_id = task(a)
    out = out_dir() / (re.sub(r"[^A-Za-z0-9_-]", "_", task_id) + ".mp4")
    if out.exists():
        return {"file": str(out), "note": "Already downloaded."}
    return {"file": str(sd.download(task_id, out))}


def spending_report(_):
    rows = sd.load_ledger()
    used = sd.spent(rows)
    return {"takes": len(rows), "estimated_usd": round(used, 4), "budget_usd": budget(),
            "left_usd": round(max(0.0, budget() - used), 4)}


S, I, N = {"type": "string"}, {"type": "integer"}, {"type": "number"}
MODEL = {**S, "enum": list(sd.PRICES), "description": "Default seedance-2.5-yh"}
RES = {**S, "enum": ["480p", "720p", "1080p", "4k"], "description": "Default 720p. Not every model has every size."}
SEC = {**I, "minimum": 4, "maximum": 30, "description": "Clip length, default 5"}


def tool(fn, title, text, props, required=(), read_only=True, open_world=False):
    return fn.__name__, fn, {
        "name": fn.__name__, "title": title, "description": text,
        "inputSchema": {"type": "object", "properties": props, "required": list(required), "additionalProperties": False},
        "annotations": {"title": title, "readOnlyHint": read_only, "destructiveHint": False, "openWorldHint": open_world}}


ENTRIES = [
    tool(estimate_cost, "Estimate cost", "Price Seedance clips. Free, needs no API key.",
         {"model": MODEL, "resolution": RES, "seconds": SEC, "takes": {**I, "minimum": 1}}),
    tool(plan_shots, "Plan shots", "Compare drafting at low resolution and finishing high with doing every take high. Free, needs no API key.",
         {"model": MODEL, "shots": {**I, "minimum": 1}, "takes": {**I, "minimum": 1, "description": "Takes per shot, default 3"},
          "seconds": SEC, "draft_resolution": RES, "final_resolution": RES}, ["shots"]),
    tool(start_video, "Start a paid video", "PAID. Submit one Seedance clip through PxRouter, a third-party channel. First show the user the "
         "estimate and get a clear yes, then pass the amount they approved. If it fails without a clear answer, do not retry: the task may exist and be billed.",
         {"prompt": {**S, "minLength": 1}, "approved_usd": {**N, "minimum": 0, "description": "The most the user approved for this take"},
          "model": MODEL, "resolution": RES, "seconds": SEC, "aspect_ratio": {**S, "enum": sd.RATIOS},
          "audio": {"type": "boolean"}, "first_frame_url": {**S, "description": "Public https image link"}},
         ["prompt", "approved_usd"], False, True),
    tool(check_video, "Check a video", "Get the status of a task started earlier.", {"task_id": S}, ["task_id"], True, True),
    tool(download_video, "Download a video", "Save a finished video to the output folder. Do this within 24 hours.", {"task_id": S}, ["task_id"], False, True),
    tool(spending_report, "Spending report", "Show estimated spending and what is left of the budget.", {}),
]
TOOLS = {name: (fn, spec) for name, fn, spec in ENTRIES}
KINDS = {"string": str, "integer": int, "number": (int, float), "boolean": bool}


def validate(schema, args):
    if not isinstance(args, dict):
        raise sd.Stop("Arguments must be an object.")
    for key in schema["required"]:
        if key not in args:
            raise sd.Stop(f"Missing {key}.")
    for key, value in args.items():
        rule = schema["properties"].get(key)
        if rule is None:
            raise sd.Stop(f"Unknown argument {key}.")
        kind = rule["type"]
        if not isinstance(value, KINDS[kind]) or (kind != "boolean" and isinstance(value, bool)):
            raise sd.Stop(f"{key} must be a {kind}.")
        if "enum" in rule and value not in rule["enum"]:
            raise sd.Stop(f"{key} must be one of: {', '.join(rule['enum'])}")
        if "minimum" in rule and not value >= rule["minimum"]:
            raise sd.Stop(f"{key} must be at least {rule['minimum']}.")
        if kind == "string" and len(value) < rule.get("minLength", 0):
            raise sd.Stop(f"{key} is empty.")


def handle(msg):
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        return {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0], "capabilities": {"tools": {}},
                "serverInfo": {"name": "seedance-budget", "title": "Seedance Budget", "version": VERSION}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [spec for _, spec in TOOLS.values()]}
    if method == "tools/call":
        if params.get("name") not in TOOLS:
            raise LookupError(-32602, f"Unknown tool {params.get('name')}")
        fn, spec = TOOLS[params["name"]]
        try:
            args = params.get("arguments") or {}
            validate(spec["inputSchema"], args)
            text, bad = json.dumps(fn(args), ensure_ascii=False), False
        except (sd.Stop, OSError, ValueError) as err:
            text, bad = f"Stopped: {err}", True
        return {"content": [{"type": "text", "text": text}], "isError": bad}
    raise LookupError(-32601, f"Unknown method {method}")


def main():
    setup()
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            if not isinstance(msg, dict) or "id" not in msg or "method" not in msg:
                continue
            reply = {"jsonrpc": "2.0", "id": msg["id"]}
            try:
                reply["result"] = handle(msg)
            except LookupError as err:
                reply["error"] = {"code": err.args[0], "message": err.args[1]}
            except Exception as err:
                print(repr(err), file=sys.stderr)
                reply["error"] = {"code": -32603, "message": "Internal error"}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
