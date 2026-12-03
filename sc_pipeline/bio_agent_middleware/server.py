"""Agent × 生信 中台 · Web 前端后端桥接。

运行：python server.py   （默认 127.0.0.1:8781，可设环境变量 PORT 覆盖）
提供：
  GET  /                -> 前端页面（static/index.html）
  GET  /api/tools       -> 已注册工具列表 + 当前 LLM 模式
  POST /api/run         -> SSE 流式执行中台（目标 -> 规划 -> 工具调用 -> 总结 -> provenance）
  GET  /runs/<path>     -> 静态服务中台产物（report.html / UMAP 图 / csv / provenance 日志）
"""
import os
import sys
import json
import queue
import threading

from flask import Flask, request, jsonify, Response, send_from_directory

sys.path.insert(0, os.path.dirname(__file__))

from agent_platform.capability.tools.tool_registry import get_tool_registry
from agent_platform.common.config import get_llm_config
from agent_platform.observability.audit import Provenance
from agent_platform.runtime.orchestrator import run_agent
from apps.bioinf.app import install

# 装配生信应用（幂等）：注册工具 / 应用档案 / 运行时 graph
install()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RUNS_DIR = os.path.join(BASE_DIR, "runs")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="/static")


def webify(value):
    """把中台返回的绝对路径转成前端可访问的 /runs/ 路径。"""
    if isinstance(value, dict):
        return {k: webify(v) for k, v in value.items()}
    if isinstance(value, list):
        return [webify(v) for v in value]
    if isinstance(value, str) and value and os.path.isabs(value):
        try:
            rel = os.path.relpath(value, RUNS_DIR)
            if not rel.startswith(".."):
                return "/runs/" + rel.replace(os.sep, "/")
        except Exception:
            pass
    return value


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/favicon.ico")
def favicon():
    return Response(status=204)


@app.route("/api/tools")
def tools():
    return jsonify({"mode": get_llm_config()["mode"], "tools": get_tool_registry().describe()})


@app.route("/api/run", methods=["POST"])
def run():
    data = request.get_json(silent=True) or {}
    objective = (data.get("objective") or "").strip()
    if not objective:
        return jsonify({"error": "empty objective"}), 400

    cfg = get_llm_config()
    prov = Provenance()
    prov.log_meta("llm_mode", cfg["mode"])
    prov.log_meta("objective", objective)

    q: "queue.Queue" = queue.Queue()

    def on_event(ev):
        # tool_end 的 result 里含绝对路径，转 web 路径
        if ev.get("type") == "tool_end":
            ev = dict(ev)
            ev["result"] = webify(ev.get("result"))
        q.put(ev)

    def worker():
        try:
            run_agent(objective, cfg, prov, on_event=on_event)
            s = prov.summary()
            q.put({
                "type": "done",
                "llm_mode": cfg["mode"],
                "provenance": {"records": s["records"], "url": webify(s["path"])},
            })
        except Exception as e:  # noqa: BLE001
            q.put({"type": "error", "error": str(e)})
        q.put(None)

    threading.Thread(target=worker, daemon=True).start()

    def stream():
        while True:
            ev = q.get()
            if ev is None:
                break
            yield "data: " + json.dumps(ev, ensure_ascii=False) + "\n\n"

    return Response(stream(), mimetype="text/event-stream")


@app.route("/runs/<path:subpath>")
def runs_assets(subpath):
    return send_from_directory(RUNS_DIR, subpath)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8781"))
    print(f"中台前端已启动： http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, threaded=True)
