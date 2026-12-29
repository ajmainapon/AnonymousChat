"""Run while demo.py is serving locally, with all other tabs closed."""
import json

from websockets.sync.client import connect


def tab():
    return connect("ws://127.0.0.1:8765/lab",
                   origin="http://127.0.0.1:8765", proxy=None)


def send(ws, kind, **fields):
    ws.send(json.dumps(dict(kind=kind, **fields)))


def receive(ws, kind):
    m = json.loads(ws.recv(timeout=3))
    assert m["kind"] == kind, m
    return m


def join(ws, mode="next"):
    send(ws, "join", stage="uni", topic="future", mode=mode)
    receive(ws, "waiting")


with tab() as a, tab() as b:
    join(a)
    send(a, "cancel")
    receive(a, "idle")
    join(a)
    join(b)
    room = receive(a, "paired")["room"]
    assert receive(b, "paired")["room"] == room
    for sender, peer, msg in [(a, b, "কেমন আছো?"), (b, a, "Bhalo! <i>hello</i>")]:
        send(sender, "say", room=room, text=msg)
        assert receive(peer, "line")["text"] == msg
        assert receive(sender, "line")["who"] == "You"
    send(b, "end", room=room)
    receive(a, "ended")
    receive(b, "ended")
    join(a, "more")
    join(b, "different")
    with tab() as c:
        join(c)
        second = receive(a, "paired")["room"]
        assert second == receive(c, "paired")["room"] != room
        send(a, "say", room=room, text="stale")
        send(a, "say", room=second, text="fresh")
        assert receive(c, "line")["text"] == "fresh"
        receive(a, "line")
    receive(a, "ended")
    send(b, "cancel")
    receive(b, "idle")
print("PASS: three clients, cancel, chat, rematch exclusion, stale room, disconnect")
