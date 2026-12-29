"""Loopback lab only. Every tab is a fictional adult. No live verification."""
import asyncio
import json
import secrets
import time
from dataclasses import replace
from random import Random

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ranker import Person, STAGES, TOPICS, MODES, pick

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
out, waiting, active, profiles = {}, {}, {}, {}
rng = Random()


def emit(u, kind, **data):
    if u in out:
        out[u].put_nowait(dict(kind=kind, **data))


def find_pairs():
    for a in sorted(list(waiting.values()), key=lambda p: p.since):
        if a.uid not in waiting:
            continue
        b = pick(a, waiting.values(), time.monotonic(), rng, explore=0)
        if not b:
            continue
        rid = secrets.token_hex(8)
        for x, y in ((a, b), (b, a)):
            waiting.pop(x.uid)
            active[x.uid] = (y.uid, rid)
            emit(x.uid, "paired", room=rid)


def finish(u):
    if u not in active:
        return
    v, _ = active[u]
    a, b = profiles[u], profiles[v]
    for x, y in ((a, b), (b, a)):
        active.pop(x.uid)
        profiles[x.uid] = replace(x, avoid=x.avoid | {y.uid},
                                  last=(y.stage, y.topic))
        emit(x.uid, "ended")


def handle(u, m):
    if not isinstance(m, dict):
        return
    kind = m.get("kind")
    if kind == "join" and u not in active and u not in waiting:
        stage, topic, mode = m.get("stage"), m.get("topic"), m.get("mode")
        if stage not in STAGES or topic not in TOPICS or mode not in MODES:
            return
        p = replace(profiles[u], stage=stage, topic=topic, mode=mode,
                    since=time.monotonic())
        waiting[u] = profiles[u] = p
        emit(u, "waiting")
        find_pairs()
    elif kind == "cancel" and u in waiting:
        waiting.pop(u)
        emit(u, "idle")
    elif u in active and m.get("room") == active[u][1]:
        v, _ = active[u]
        if kind == "end":
            finish(u)
        elif kind == "say":
            body = m.get("text")
            if isinstance(body, str) and 0 < len(body.strip()) <= 500:
                emit(v, "line", who="Stranger", text=body.strip())
                emit(u, "line", who="You", text=body.strip())


@app.websocket("/lab")
async def lab(ws: WebSocket):
    if ws.headers.get("origin") != "http://127.0.0.1:8765":
        await ws.close()
        return
    await ws.accept()
    u = secrets.token_hex(10)
    profiles[u] = Person(u, adult=True, ready=True)
    q = out[u] = asyncio.Queue(maxsize=128)

    async def writer():
        while True:
            await ws.send_json(await q.get())

    sender = asyncio.create_task(writer())
    try:
        while True:
            raw = await ws.receive_text()
            if len(raw) > 4096:
                break
            handle(u, json.loads(raw))
    except (WebSocketDisconnect, ValueError, asyncio.QueueFull):
        pass
    finally:
        out.pop(u, None)
        waiting.pop(u, None)
        finish(u)
        profiles.pop(u, None)
        sender.cancel()
        await asyncio.gather(sender, return_exceptions=True)


@app.get("/", response_class=HTMLResponse)
async def home():
    return PAGE


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>One tap · Local lab</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f7f1ee;color:#2b1418;
font:16px/1.5 system-ui,sans-serif}main{max-width:490px;margin:5vh auto;padding:22px}
small{color:#7a2e3d;font-weight:700}h1{font-size:34px;line-height:1.12;
letter-spacing:-1px;margin:15px 0}p{margin:14px 0}
button,select,input{font:inherit;width:100%;margin:4px 0;min-height:48px;
border:1px solid #a88088;border-radius:12px;padding:12px;background:#fff;color:inherit}
button{font-weight:650;cursor:pointer}button:hover{border-color:#4a0f1c;background:#f6e3e6}
button.primary{color:white;background:#800020}button.primary:hover{background:#660019}
button:disabled{opacity:.55}
#log{height:36vh;overflow:auto;padding:14px;background:white;border-radius:14px;
overflow-wrap:anywhere}#log p{margin:6px 0}#send{display:flex;gap:8px}
#send button{width:auto}hr{border:0;border-top:1px solid #dccfd1;margin:20px 0}
</style><main><small>LOCAL LAB · FICTIONAL ADULTS ONLY</small>
<h1>Who’s on your wavelength?</h1>
<p id="state" role="status">Connecting…</p>
<section id="home" hidden>
<button class="primary" data-stage="any">Just chat</button>
<button data-stage="uni">I’m at university</button>
<button data-stage="work">I’m working</button>
<button data-stage="finding">I’m figuring things out</button>
<label>Optional topic<select id="topic"><option value="any">Anything</option>
<option value="future">Future plans</option><option value="fun">Just for fun</option>
<option value="ideas">Ideas</option></select></label></section>
<button hidden id="cancel">Cancel search</button>
<section hidden id="chat"><div role="log" id="log"></div>
<form id="send"><input aria-label="Message" id="body" maxlength="500" required>
<button class="primary">Send</button></form><button id="end">End chat</button></section>
<section hidden id="after"><button data-mode="next">Next</button>
<button class="primary" data-mode="more">More like this</button>
<button data-mode="different">Something different</button>
<button id="reset">Change choices</button></section>
<hr><small>Open a second tab here to pair. Use a fresh third tab after ending.
Reloading creates a new test identity.</small></main>
<script>
const el = id => document.getElementById(id);
let room = "", stage = "any";
const socket = new WebSocket("ws://127.0.0.1:8765/lab");
function show(id, status) {
  for (const key of ["home","chat","cancel","after"]) el(key).hidden = key !== id;
  el("state").textContent = status;
}
function post(data) { if (socket.readyState === 1) socket.send(JSON.stringify(data)); }
function start(mode) {
  post({kind:"join",stage,topic:el("topic").value,mode});
}
document.querySelectorAll("[data-stage]").forEach(b => b.onclick = () => {
  stage = b.dataset.stage;
  start("next");
});
document.querySelectorAll("[data-mode]").forEach(b =>
  b.onclick = () => start(b.dataset.mode));
el("cancel").onclick = () => post({kind:"cancel"});
el("end").onclick = () => post({kind:"end",room});
el("reset").onclick = () => show("home","Choose how to start.");
el("send").onsubmit = e => {
  e.preventDefault();
  post({kind:"say",room,text:el("body").value});
  el("body").value = "";
};
socket.onopen = () => show("home","One tap starts a search.");
socket.onclose = () => {
  el("log").replaceChildren();
  show("","Disconnected. Reload this tab.");
};
socket.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.kind === "waiting") show("cancel","Waiting for another eligible tab…");
  if (m.kind === "idle") show("home","Choose how to start.");
  if (m.kind === "paired") {
    room = m.room;
    el("log").replaceChildren();
    show("chat","Connected to another local tab.");
    el("body").focus();
  }
  if (m.kind === "line") {
    const p = document.createElement("p");
    p.textContent = m.who + " · " + m.text;
    el("log").append(p);
    el("log").scrollTop = el("log").scrollHeight;
  }
  if (m.kind === "ended") {
    room = "";
    el("log").replaceChildren();
    el("body").value = "";
    show("after","Chat ended. What should the next one be like?");
  }
};
</script></html>"""
