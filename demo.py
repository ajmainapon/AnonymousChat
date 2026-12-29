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
        shared = a.topic if a.topic == b.topic and a.topic != "any" else ""
        for x, y in ((a, b), (b, a)):
            waiting.pop(x.uid)
            active[x.uid] = (y.uid, rid)
            emit(x.uid, "paired", room=rid, topic=shared)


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
        elif kind == "typing":
            # A hint only. Drop it rather than fill the peer's queue.
            if v in out and out[v].qsize() < 32:
                emit(v, "typing")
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


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">
<meta name="color-scheme" content="light dark">
<title>One tap · Local lab</title>
<style>
:root{--bg:#f7f1ee;--surface:#fff;--ink:#2b1418;--muted:#6e4f55;--line:#e2d3d6;
--brand:#800020;--brand-hover:#660019;--accent:#800020;--tint:#f6e3e6;
--ring:rgba(128,0,32,.2);--focus:#b3123a;--live:#1f7a4d;
--shadow:0 12px 40px rgba(72,14,26,.10)}
@media (prefers-color-scheme:dark){:root{--bg:#170c0e;--surface:#24151a;--ink:#f5e9eb;
--muted:#c3a4ab;--line:#432930;--brand:#a01f3c;--brand-hover:#b72846;--accent:#ff9db0;
--tint:#3a1a22;--ring:rgba(255,157,176,.28);--focus:#ff9db0;--live:#5fd39a;
--shadow:0 12px 40px rgba(0,0,0,.45)}}
*{box-sizing:border-box}
[hidden]{display:none!important}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);-webkit-text-size-adjust:100%;
font:16px/1.5 system-ui,-apple-system,"Segoe UI","Noto Sans Bengali",sans-serif}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.app{display:flex;flex-direction:column;max-width:560px;height:100vh;height:100dvh;
margin:0 auto;padding:0 16px}
.bar{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;
gap:6px 12px;padding:14px 2px 12px;flex:none}
.brand{display:flex;align-items:center;gap:8px;font-weight:800;letter-spacing:-.3px;color:var(--accent)}
.brand::before{content:"";width:12px;height:12px;border-radius:50%;background:var(--brand)}
.tag{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;
color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:3px 10px}
.view{flex:1;min-height:0;display:flex;flex-direction:column;overflow-y:auto;padding:4px 2px 24px}
.inner{margin:auto 0;width:100%}
.center{text-align:center}
h1{font-size:clamp(28px,8vw,38px);line-height:1.1;letter-spacing:-1px;margin:0 0 10px}
h2{font-size:26px;line-height:1.2;letter-spacing:-.5px;margin:0 0 8px}
h2:focus{outline:none}
p{margin:0 0 14px}
.lede{color:var(--muted);margin-bottom:24px}
.hint{font-size:13px;color:var(--muted);margin:20px 0 0}
button,textarea{font:inherit;color:inherit}
button{cursor:pointer}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.stack{display:grid;gap:10px}
.btn{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;
min-height:54px;padding:12px 18px;border:1px solid var(--line);border-radius:16px;
background:var(--surface);font-weight:650;text-align:left;
transition:background .15s,border-color .15s,transform .06s}
.btn:hover{border-color:var(--accent);background:var(--tint)}
.btn:active{transform:scale(.985)}
.btn b{display:block;font-weight:650}
.btn small{display:block;font-size:13px;font-weight:500;color:var(--muted)}
.btn .arrow{font-size:18px;color:var(--muted);flex:none}
.btn.primary{background:var(--brand);border-color:var(--brand);color:#fff}
.btn.primary:hover{background:var(--brand-hover);border-color:var(--brand-hover)}
.btn.primary small,.btn.primary .arrow{color:rgba(255,255,255,.85)}
.btn.quiet{justify-content:center;background:transparent;border-color:transparent;color:var(--accent)}
.btn.quiet:hover{background:var(--tint)}
.btn.narrow{width:auto;min-width:180px;margin:0 auto;justify-content:center}
fieldset{border:0;padding:0;margin:0 0 22px;min-width:0}
legend{padding:0;margin-bottom:8px;font-size:14px;font-weight:650;color:var(--muted)}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chips label{position:relative}
.chips input{position:absolute;inset:0;width:100%;height:100%;margin:0;opacity:0;cursor:pointer}
.chips span{display:inline-flex;align-items:center;min-height:44px;padding:8px 16px;
border:1px solid var(--line);border-radius:999px;background:var(--surface);font-weight:600;
transition:background .15s,border-color .15s}
.chips input:hover+span{border-color:var(--accent)}
.chips input:checked+span{background:var(--brand);border-color:var(--brand);color:#fff}
.chips input:focus-visible+span{outline:3px solid var(--focus);outline-offset:2px}
.pulse{position:relative;width:104px;height:104px;margin:0 auto 26px}
.pulse i{position:absolute;inset:0;border-radius:50%;border:2px solid var(--accent);opacity:0;
animation:ring 2.4s ease-out infinite}
.pulse i:nth-child(2){animation-delay:.8s}.pulse i:nth-child(3){animation-delay:1.6s}
.pulse::after{content:"";position:absolute;inset:38px;border-radius:50%;background:var(--brand)}
@keyframes ring{0%{transform:scale(.3);opacity:.9}100%{transform:scale(1);opacity:0}}
.sum{display:inline-block;margin:4px 0 26px;padding:6px 14px;border-radius:999px;
background:var(--tint);color:var(--accent);font-size:14px;font-weight:650}
.chat{padding:0;margin-bottom:16px;overflow:hidden;background:var(--surface);
border:1px solid var(--line);border-radius:22px;box-shadow:var(--shadow)}
.chathead{display:flex;align-items:center;gap:12px;padding:10px 12px 10px 14px;
border-bottom:1px solid var(--line);flex:none}
.avatar{width:42px;height:42px;border-radius:50%;background:var(--tint);color:var(--accent);
display:grid;place-items:center;font-weight:800;font-size:18px;flex:none}
.who{flex:1;min-width:0;display:flex;flex-direction:column;line-height:1.25}
.who span{font-size:13px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.who span::before{content:"";display:inline-block;width:8px;height:8px;margin-right:6px;
border-radius:50%;background:var(--live)}
#end{min-height:44px;padding:8px 18px;border:1px solid var(--line);border-radius:999px;
background:transparent;font-weight:650;color:var(--accent);flex:none;transition:background .15s}
#end:hover{background:var(--tint);border-color:var(--accent)}
.wrap{position:relative;flex:1;min-height:0;display:flex}
.scroller{flex:1;min-width:0;overflow-y:auto;overscroll-behavior:contain;
display:flex;flex-direction:column;padding:14px 14px 16px;background:var(--bg)}
.empty{margin:auto;max-width:330px;text-align:center}
.empty p{color:var(--muted);margin-bottom:14px}
.starter{display:block;width:100%;margin-top:8px;padding:11px 16px;min-height:44px;
border:1px dashed var(--accent);border-radius:16px;background:var(--surface);
color:var(--accent);font-weight:600;line-height:1.35;transition:background .15s}
.starter:hover{background:var(--tint)}
#log{display:flex;flex-direction:column;margin-top:auto}
.msg{display:flex;max-width:82%;margin-top:10px;animation:rise .18s ease-out}
.msg.cont{margin-top:3px}
.msg.me{align-self:flex-end}.msg.them{align-self:flex-start}
.bubble{margin:0;padding:9px 14px;border-radius:20px;line-height:1.4;
white-space:pre-wrap;overflow-wrap:anywhere}
.me .bubble{background:var(--brand);color:#fff;border-bottom-right-radius:6px}
.them .bubble{background:var(--surface);border:1px solid var(--line);border-bottom-left-radius:6px}
.me.cont .bubble{border-top-right-radius:6px}.them.cont .bubble{border-top-left-radius:6px}
.bubble time{display:block;margin:1px 0 -3px;font-size:11px;text-align:right;opacity:.72}
@keyframes rise{from{opacity:0;transform:translateY(6px)}}
.typing{align-self:flex-start;display:flex;gap:5px;margin-top:10px;padding:14px 15px;
background:var(--surface);border:1px solid var(--line);border-radius:20px;border-bottom-left-radius:6px}
.typing i{width:7px;height:7px;border-radius:50%;background:var(--muted);animation:blink 1.2s infinite}
.typing i:nth-child(2){animation-delay:.2s}.typing i:nth-child(3){animation-delay:.4s}
@keyframes blink{0%,60%,100%{opacity:.3}30%{opacity:1}}
.jump{position:absolute;left:50%;bottom:10px;transform:translateX(-50%);min-height:36px;
padding:6px 16px;border:0;border-radius:999px;background:var(--ink);color:var(--bg);
font-size:14px;font-weight:650;box-shadow:var(--shadow)}
.composer{flex:none;border-top:1px solid var(--line);
padding:10px 12px max(8px,env(safe-area-inset-bottom))}
.row{display:flex;align-items:flex-end;gap:8px}
textarea{display:block;flex:1;min-width:0;height:46px;min-height:46px;max-height:132px;resize:none;
padding:11px 16px;border:1px solid var(--line);border-radius:23px;background:var(--bg);line-height:1.4}
textarea::placeholder{color:var(--muted)}
textarea:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px var(--ring)}
.sendbtn{width:46px;height:46px;flex:none;display:grid;place-items:center;border:0;
border-radius:50%;background:var(--brand);color:#fff;transition:background .15s,transform .06s,opacity .15s}
.sendbtn:hover{background:var(--brand-hover)}.sendbtn:active{transform:scale(.94)}
.sendbtn:disabled{opacity:.4;cursor:default}
.help{display:flex;justify-content:space-between;gap:12px;min-height:18px;
padding:5px 6px 0;font-size:12px;color:var(--muted)}
#count.near{color:var(--accent);font-weight:700}
@media (hover:none){.keys{visibility:hidden}}
@media (max-width:520px){.chat{margin:0 -16px;border-radius:0;border-width:1px 0 0;box-shadow:none}
.app[data-view=chat] .bar{justify-content:center;padding:8px 2px}.app[data-view=chat] .brand{display:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}
.pulse i{opacity:.35}.typing i{opacity:.7}}
</style></head><body><div class="app">
<header class="bar"><span class="brand">One tap</span>
<span class="tag">Local lab · fictional adults only</span></header>
<p id="state" class="sr" role="status"></p>

<section id="boot" class="view center"><div class="inner"><p class="lede">Connecting…</p></div></section>

<section id="home" class="view" hidden><div class="inner">
<h1>Who’s on your wavelength?</h1>
<p class="lede">One tap starts a search. No account, no profile.</p>
<fieldset><legend>Today’s topic · optional</legend><div class="chips">
<label><input type="radio" name="topic" value="any" checked><span>Anything</span></label>
<label><input type="radio" name="topic" value="future"><span>Future plans</span></label>
<label><input type="radio" name="topic" value="fun"><span>Just for fun</span></label>
<label><input type="radio" name="topic" value="ideas"><span>Ideas</span></label>
</div></fieldset>
<div class="stack">
<button class="btn primary" data-stage="any">Just chat<span class="arrow" aria-hidden="true">→</span></button>
<button class="btn" data-stage="uni">I’m at university<span class="arrow" aria-hidden="true">→</span></button>
<button class="btn" data-stage="work">I’m working<span class="arrow" aria-hidden="true">→</span></button>
<button class="btn" data-stage="finding">I’m figuring things out<span class="arrow" aria-hidden="true">→</span></button>
</div>
<p class="hint">Open this page in a second tab to pair. Use a fresh third tab after ending.
Reloading creates a new test identity.</p>
</div></section>

<section id="waiting" class="view center" hidden><div class="inner">
<div class="pulse" aria-hidden="true"><i></i><i></i><i></i></div>
<h2 id="waithead" tabindex="-1">Finding someone…</h2>
<p id="waitnote" class="lede" style="margin-bottom:6px"></p>
<p><span id="waitsum" class="sum"></span></p>
<button class="btn narrow" id="cancel">Cancel search</button>
</div></section>

<section id="chat" class="view chat" hidden>
<div class="chathead"><div class="avatar" aria-hidden="true">S</div>
<div class="who"><strong>Stranger</strong><span id="sub">Connected</span></div>
<button id="end">End chat</button></div>
<div class="wrap"><div class="scroller" id="scroller">
<div class="empty" id="empty"><p>You’re connected. Say hello, or tap a starter to put it in the box.</p>
<button type="button" class="starter">What decision are you thinking about these days?</button>
<button type="button" class="starter" lang="bn">আজকাল কোন সিদ্ধান্তটা নিয়ে সবচেয়ে বেশি ভাবছেন?</button></div>
<div id="log" role="log" aria-label="Conversation"></div>
<div class="typing" id="typing" hidden aria-hidden="true"><i></i><i></i><i></i></div>
</div><button type="button" class="jump" id="jump" hidden>New message ↓</button></div>
<form id="send" class="composer"><div class="row">
<textarea id="body" rows="1" maxlength="500" aria-label="Message" placeholder="Write a message"
enterkeyhint="send" autocomplete="off"></textarea>
<button class="sendbtn" id="sendbtn" aria-label="Send" disabled>
<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"
fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
</button></div>
<div class="help"><span class="keys">Enter to send · Shift+Enter for a new line</span>
<span id="count" aria-live="polite"></span></div></form>
</section>

<section id="after" class="view" hidden><div class="inner">
<h2 id="afterhead" tabindex="-1">Chat ended</h2>
<p class="lede">The conversation is cleared from both screens. What should the next one be like?</p>
<div class="stack">
<button class="btn" data-mode="next"><span><b>Next</b><small>Another person, same choices</small></span>
<span class="arrow" aria-hidden="true">→</span></button>
<button class="btn primary" data-mode="more"><span><b>More like this</b><small>Lean toward a similar conversation</small></span>
<span class="arrow" aria-hidden="true">→</span></button>
<button class="btn" data-mode="different"><span><b>Something different</b><small>A change of pace</small></span>
<span class="arrow" aria-hidden="true">→</span></button>
<button class="btn quiet" id="reset">Change choices</button>
</div></div></section>

<section id="off" class="view center" hidden><div class="inner">
<h2>Disconnected</h2>
<p class="lede">This tab lost its connection to the lab server.</p>
<button class="btn primary narrow" id="reload">Reload</button>
</div></section>
</div>
<script>
const el = id => document.getElementById(id);
const VIEWS = ["boot","home","waiting","chat","after","off"];
const STAGE = {any:"Stage not shared",uni:"University",work:"Working",finding:"Figuring things out"};
const TOPIC = {any:"Any topic",future:"Future plans",fun:"Just for fun",ideas:"Ideas"};
const BANGLA = /[\u0980-\u09FF]/;
const TITLE = document.title;
let room = "", stage = "any", lastWho = "", lastStamp = null, unread = 0;
let waitTimer = 0, typingTimer = 0, typingSent = 0;
const socket = new WebSocket("ws://127.0.0.1:8765/lab");
const body = el("body"), scroller = el("scroller");

function show(id, status, focus) {
  for (const key of VIEWS) el(key).hidden = key !== id;
  document.querySelector(".app").dataset.view = id;
  el("state").textContent = status;
  if (focus) el(focus).focus();
}
function post(data) { if (socket.readyState === 1) socket.send(JSON.stringify(data)); }
function topic() { return document.querySelector("input[name=topic]:checked").value; }
function start(mode) { post({kind:"join",stage,topic:topic(),mode}); }
function nearBottom() { return scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 90; }
function toBottom() { scroller.scrollTop = scroller.scrollHeight; el("jump").hidden = true; }
function hideTyping() { clearTimeout(typingTimer); el("typing").hidden = true; }
function setUnread(n) { unread = n; document.title = n ? "(" + n + ") " + TITLE : TITLE; }
function sync() {
  body.style.height = "auto";
  body.style.height = Math.min(body.scrollHeight + 2, 132) + "px";
  el("sendbtn").disabled = !body.value.trim();
  const left = 500 - body.value.length;
  el("count").textContent = left <= 100 ? left + " left" : "";
  el("count").classList.toggle("near", left <= 20);
}
function resetChat() {
  el("log").replaceChildren();
  el("empty").hidden = false;
  el("jump").hidden = true;
  hideTyping();
  body.value = "";
  lastWho = "";
  lastStamp = null;
  typingSent = 0;
  setUnread(0);
  sync();
}
function addLine(m) {
  const mine = m.who === "You", stick = mine || nearBottom();
  el("empty").hidden = true;
  if (!mine) hideTyping();
  const row = document.createElement("div");
  const cont = lastWho === m.who;
  row.className = "msg " + (mine ? "me" : "them") + (cont ? " cont" : "");
  lastWho = m.who;
  const bubble = document.createElement("p");
  bubble.className = "bubble";
  const who = document.createElement("span");
  who.className = "sr";
  who.textContent = m.who + ": ";
  const text = document.createElement("span");
  text.textContent = m.text;
  if (BANGLA.test(m.text)) text.lang = "bn";
  const stamp = document.createElement("time"), now = new Date();
  stamp.dateTime = now.toISOString();
  stamp.textContent = now.toLocaleTimeString([], {hour:"numeric",minute:"2-digit"});
  if (cont && lastStamp && lastStamp.textContent === stamp.textContent) lastStamp.remove();
  lastStamp = stamp;
  bubble.append(who, text, stamp);
  row.append(bubble);
  el("log").append(row);
  if (stick) toBottom(); else el("jump").hidden = false;
  if (!mine && document.hidden) setUnread(unread + 1);
}

document.querySelectorAll("[data-stage]").forEach(b => b.onclick = () => {
  stage = b.dataset.stage;
  start("next");
});
document.querySelectorAll("[data-mode]").forEach(b =>
  b.onclick = () => start(b.dataset.mode));
document.querySelectorAll(".starter").forEach(b => b.onclick = () => {
  body.value = b.textContent;
  sync();
  body.focus();
});
el("cancel").onclick = () => post({kind:"cancel"});
el("end").onclick = () => post({kind:"end",room});
el("reset").onclick = () => show("home","Choose how to start.");
el("reload").onclick = () => location.reload();
el("jump").onclick = toBottom;
scroller.onscroll = () => { if (nearBottom()) el("jump").hidden = true; };
document.onvisibilitychange = () => { if (!document.hidden) setUnread(0); };
body.oninput = () => {
  sync();
  const now = Date.now();
  if (room && body.value.trim() && now - typingSent > 2000) {
    typingSent = now;
    post({kind:"typing",room});
  }
};
body.onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
    e.preventDefault();
    el("send").requestSubmit();
  }
};
el("send").onsubmit = e => {
  e.preventDefault();
  if (!room || !body.value.trim()) return;
  post({kind:"say",room,text:body.value});
  body.value = "";
  typingSent = 0;
  sync();
  body.focus();
};
socket.onopen = () => show("home","One tap starts a search.");
socket.onclose = () => {
  clearTimeout(waitTimer);
  room = "";
  resetChat();
  show("off","Disconnected. Reload this tab.");
};
socket.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.kind === "waiting") {
    el("waitsum").textContent = STAGE[stage] + " · " + TOPIC[topic()];
    el("waitnote").textContent = "Looking for another eligible tab.";
    clearTimeout(waitTimer);
    waitTimer = setTimeout(() => {
      el("waitnote").textContent = "Still looking. Nobody eligible is waiting yet, so open another tab or keep waiting.";
    }, 5000);
    show("waiting","Finding someone…","waithead");
  }
  if (m.kind === "idle") {
    clearTimeout(waitTimer);
    show("home","Search cancelled. Choose how to start.");
  }
  if (m.kind === "paired") {
    clearTimeout(waitTimer);
    room = m.room;
    resetChat();
    el("sub").textContent = m.topic ? "Connected · " + TOPIC[m.topic] : "Connected";
    show("chat","Connected to a stranger.","body");
  }
  if (m.kind === "typing" && room) {
    const stick = nearBottom();
    el("typing").hidden = false;
    if (stick) toBottom();
    clearTimeout(typingTimer);
    typingTimer = setTimeout(hideTyping, 3500);
  }
  if (m.kind === "line") addLine(m);
  if (m.kind === "ended") {
    room = "";
    resetChat();
    show("after","Chat ended. What should the next one be like?","afterhead");
  }
};
</script></body></html>"""
