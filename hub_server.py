#!/usr/bin/env python3
"""
DeadSky Hub - Freunde, Einladungen und Tunnel ("Fake-LAN") für den DeadSky Client.

Das ist KEIN echtes VPN. Der Hub vermittelt zwischen Spielern und leitet die Minecraft-Verbindung
durch einen Tunnel: Der Gastgeber öffnet seine Welt für LAN, die Freunde verbinden sich über den Hub
mit ihr. Es werden keine Treiber und keine Admin-Rechte gebraucht, aber der Hub muss für alle
erreichbar sein (z. B. ein kleiner Server mit öffentlicher IP oder eine Portfreigabe).

Start:   python hub_server.py [--host 0.0.0.0] [--port 25800] [--data hub_data.json]
                              [--key GEHEIMES-WORT] [--tls-cert cert.pem --tls-key key.pem]

--key        Nur wer dieses Wort im Launcher einträgt, kann sich neu registrieren (empfohlen).
--tls-*      Verschlüsselt die Verbindung zum Hub (im Launcher dann tls://adresse:port eintragen).
Nur Python-Standardbibliothek, Python 3.9+.
"""
import argparse
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import ssl
import time
from pathlib import Path

MAX_LINE = 16384
NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,16}$")
ID_RE = re.compile(r"^[A-Z2-9]{10}$")
SECRET_RE = re.compile(r"^[0-9a-f]{32,128}$")
HANDSHAKE_TIMEOUT = 10
CONTROL_IDLE_TIMEOUT = 90
JOIN_TIMEOUT = 10


class HubError(Exception):
    pass


def fmt_code(uid: str) -> str:
    return uid[:5] + "-" + uid[5:]


def norm_code(code) -> str:
    return re.sub(r"[\s-]", "", str(code)).upper()


class Control:
    def __init__(self, uid, writer):
        self.uid, self.writer = uid, writer
        self.room = None
        self.closed = False

    async def send(self, obj):
        if self.closed:
            return
        try:
            self.writer.write((json.dumps(obj, separators=(",", ":")) + "\n").encode())
            await self.writer.drain()
        except Exception:  # noqa: BLE001
            self.close()

    def close(self):
        self.closed = True
        try:
            self.writer.close()
        except Exception:  # noqa: BLE001
            pass


async def pump(src, dst):
    try:
        while True:
            data = await src.read(65536)
            if not data:
                break
            dst.write(data)
            await dst.drain()
    except Exception:  # noqa: BLE001
        pass
    finally:
        try:
            dst.close()
        except Exception:  # noqa: BLE001
            pass


class Hub:
    def __init__(self, data_path, key=""):
        self.path = Path(data_path)
        self.key = key or ""
        self.users = {}      # id -> {"name", "hash", "friends": [ids], "created"}
        self.requests = {}   # Ziel-id -> [Absender-ids]
        self.control = {}    # id -> Control
        self.rooms = {}      # room -> {"host": id, "world": str}
        self.invites = {}    # iid -> {"to", "from", "room"}
        self.pending = {}    # conn -> {"fut", "done", "host"}
        self.fails = {}      # ip -> [Zeitpunkte]
        self.load()

    # ------------------------------------------------------------------ Speicher
    def load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.users = d.get("users", {})
            self.requests = d.get("requests", {})
        except Exception:  # noqa: BLE001
            pass

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"users": self.users, "requests": self.requests}, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    # ------------------------------------------------------------------ Hilfen
    def banned(self, ip):
        now = time.time()
        recent = [t for t in self.fails.get(ip, []) if now - t < 60]
        self.fails[ip] = recent
        return len(recent) >= 8

    def fail(self, ip):
        self.fails.setdefault(ip, []).append(time.time())

    def auth(self, msg):
        uid, secret = msg.get("id"), msg.get("secret")
        if not (isinstance(uid, str) and ID_RE.match(uid) and isinstance(secret, str) and SECRET_RE.match(secret)):
            return None
        h = hashlib.sha256(secret.encode()).hexdigest()
        user = self.users.get(uid)
        if user is None:
            return "new", h
        if hmac.compare_digest(user["hash"], h):
            return "ok", h
        return None

    def snapshot(self, uid):
        u = self.users[uid]
        hosting = {r["host"]: r["world"] for r in self.rooms.values()}
        friends = []
        for fid in u["friends"]:
            f = self.users.get(fid)
            if f:
                friends.append({"id": fid, "name": f["name"], "online": fid in self.control,
                                "world": hosting.get(fid, "")})
        incoming = [{"id": r, "name": self.users[r]["name"]} for r in self.requests.get(uid, []) if r in self.users]
        outgoing = [{"id": t, "name": self.users[t]["name"]}
                    for t, lst in self.requests.items() if uid in lst and t in self.users]
        invites = [{"iid": iid, "from_id": i["from"], "from": self.users[i["from"]]["name"],
                    "world": self.rooms[i["room"]]["world"]}
                   for iid, i in self.invites.items() if i["to"] == uid and i["room"] in self.rooms]
        return {"t": "state", "me": {"id": uid, "name": u["name"], "code": fmt_code(uid)},
                "friends": friends, "incoming": incoming, "outgoing": outgoing, "invites": invites}

    def notify(self, uid):
        c = self.control.get(uid)
        if c and uid in self.users:
            asyncio.ensure_future(c.send(self.snapshot(uid)))

    def notify_friends(self, uid):
        for fid in self.users.get(uid, {}).get("friends", []):
            self.notify(fid)

    def befriend(self, a, b):
        for x, y in ((a, b), (b, a)):
            if y not in self.users[x]["friends"]:
                self.users[x]["friends"].append(y)
            lst = self.requests.get(x, [])
            if y in lst:
                lst.remove(y)
        self.save()
        self.notify(a)
        self.notify(b)

    def unfriend(self, a, b):
        for x, y in ((a, b), (b, a)):
            if y in self.users[x]["friends"]:
                self.users[x]["friends"].remove(y)
        for iid in [i for i, v in self.invites.items() if {v["to"], v["from"]} == {a, b}]:
            del self.invites[iid]
        self.save()
        self.notify(a)
        self.notify(b)

    def drop_room(self, uid):
        rooms = [r for r, v in self.rooms.items() if v["host"] == uid]
        affected = set()
        for r in rooms:
            del self.rooms[r]
            for iid in [i for i, v in self.invites.items() if v["room"] == r]:
                affected.add(self.invites[iid]["to"])
                del self.invites[iid]
        c = self.control.get(uid)
        if c:
            c.room = None
        for to in affected:
            self.notify(to)
        if rooms:
            self.notify_friends(uid)

    # ------------------------------------------------------------------ Befehle (synchron)
    def do(self, c, t, msg):
        uid = c.uid
        if t == "add":
            target = norm_code(msg.get("code", ""))
            if not ID_RE.match(target) or target not in self.users:
                raise HubError("Unbekannter Freundescode.")
            if target == uid:
                raise HubError("Das ist dein eigener Code.")
            if target in self.users[uid]["friends"]:
                raise HubError("Ihr seid schon befreundet.")
            if target in self.requests.get(uid, []):  # der andere hat dich schon angefragt
                self.befriend(uid, target)
                return {}
            lst = self.requests.setdefault(target, [])
            if uid in lst:
                raise HubError("Anfrage läuft bereits.")
            lst.append(uid)
            self.save()
            self.notify(uid)
            self.notify(target)
        elif t == "accept":
            fid = msg.get("id")
            if fid not in self.requests.get(uid, []):
                raise HubError("Keine Anfrage von diesem Spieler.")
            self.befriend(uid, fid)
        elif t in ("decline", "cancel"):
            fid = msg.get("id")
            owner, who = (uid, fid) if t == "decline" else (fid, uid)
            lst = self.requests.get(owner, [])
            if who in lst:
                lst.remove(who)
                self.save()
            self.notify(uid)
            self.notify(fid)
        elif t == "remove":
            fid = msg.get("id")
            if fid not in self.users[uid]["friends"]:
                raise HubError("Nicht in deiner Freundesliste.")
            self.unfriend(uid, fid)
        elif t == "host":
            self.drop_room(uid)
            world = re.sub(r"[\r\n]", " ", str(msg.get("world", "Welt")))[:40] or "Welt"
            room = secrets.token_hex(8)
            self.rooms[room] = {"host": uid, "world": world}
            c.room = room
            self.notify_friends(uid)
            return {"room": room}
        elif t == "unhost":
            self.drop_room(uid)
        elif t == "invite":
            fid = msg.get("friend")
            if fid not in self.users[uid]["friends"]:
                raise HubError("Das ist kein Freund von dir.")
            if not c.room:
                raise HubError("Du hostest gerade keine Welt.")
            for iid in [i for i, v in self.invites.items() if v["to"] == fid and v["from"] == uid]:
                del self.invites[iid]
            self.invites[secrets.token_hex(6)] = {"to": fid, "from": uid, "room": c.room}
            self.notify(fid)
        elif t == "dismiss":
            iid = msg.get("iid")
            if self.invites.get(iid, {}).get("to") == uid:
                del self.invites[iid]
                self.notify(uid)
        else:
            raise HubError("Unbekannter Befehl.")
        return {}

    # ------------------------------------------------------------------ Verbindungen
    async def handle(self, reader, writer):
        sock = writer.get_extra_info("socket")
        if sock is not None:
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            except OSError:
                pass
        peer = writer.get_extra_info("peername")
        ip = peer[0] if peer else "?"
        try:
            if self.banned(ip):
                return
            line = await asyncio.wait_for(reader.readline(), HANDSHAKE_TIMEOUT)
            msg = json.loads(line)
            t = msg.get("t")
            if t == "hello":
                await self.control_session(reader, writer, msg, ip)
            elif t == "data":
                await self.data_session(reader, writer, msg, ip)
            elif t == "join":
                await self.join_session(reader, writer, msg, ip)
        except Exception:  # noqa: BLE001
            pass
        finally:
            try:
                writer.close()
            except Exception:  # noqa: BLE001
                pass

    async def reject(self, writer, ip, text):
        self.fail(ip)
        try:
            writer.write((json.dumps({"t": "error", "cmd": "hello", "msg": text}) + "\n").encode())
            await writer.drain()
        except Exception:  # noqa: BLE001
            pass

    async def control_session(self, reader, writer, msg, ip):
        status = self.auth(msg)
        if status is None:
            return await self.reject(writer, ip, "Anmeldung fehlgeschlagen.")
        kind, h = status
        uid = msg["id"]
        name = msg.get("name", "")
        if not isinstance(name, str) or not NAME_RE.match(name):
            name = "Spieler"
        if kind == "new":
            if self.key and not hmac.compare_digest(str(msg.get("key", "")), self.key):
                return await self.reject(writer, ip, "Falscher Hub-Schlüssel.")
            self.users[uid] = {"name": name, "hash": h, "friends": [], "created": int(time.time())}
        else:
            self.users[uid]["name"] = name
        self.save()

        old = self.control.get(uid)
        if old:
            old.close()
        c = Control(uid, writer)
        self.control[uid] = c
        await c.send({"t": "ok"})
        await c.send(self.snapshot(uid))
        self.notify_friends(uid)
        try:
            while True:
                line = await asyncio.wait_for(reader.readline(), CONTROL_IDLE_TIMEOUT)
                if not line:
                    break
                try:
                    cmd = json.loads(line)
                    t = cmd.get("t")
                except Exception:  # noqa: BLE001
                    continue
                if t == "ping":
                    await c.send({"t": "pong"})
                    continue
                try:
                    res = self.do(c, t, cmd)
                except HubError as e:
                    await c.send({"t": "error", "cmd": t, "msg": str(e)})
                    continue
                ack = {"t": "ack", "cmd": t}
                ack.update(res or {})
                await c.send(ack)
        except Exception:  # noqa: BLE001
            pass
        finally:
            if self.control.get(uid) is c:
                del self.control[uid]
                self.drop_room(uid)
                self.notify_friends(uid)
            c.close()

    async def data_session(self, reader, writer, msg, ip):
        status = self.auth(msg)
        if status is None or status[0] != "ok":
            return await self.reject(writer, ip, "Anmeldung fehlgeschlagen.")
        p = self.pending.get(msg.get("conn"))
        if not p or p["host"] != msg["id"] or p["fut"].done():
            return
        p["fut"].set_result((reader, writer))
        await p["done"].wait()  # Der Gast-Handler pumpt und schließt die Verbindung.

    async def join_session(self, reader, writer, msg, ip):
        status = self.auth(msg)
        if status is None or status[0] != "ok":
            return await self.reject(writer, ip, "Anmeldung fehlgeschlagen.")
        uid = msg["id"]
        inv = self.invites.get(msg.get("iid"))
        room = self.rooms.get(inv["room"]) if inv else None
        host = self.control.get(room["host"]) if room else None
        if not inv or inv["to"] != uid or not host:
            writer.write(b'{"t":"error","cmd":"join","msg":"Einladung ist nicht mehr g\\u00fcltig."}\n')
            await writer.drain()
            return
        cid = secrets.token_hex(8)
        fut = asyncio.get_running_loop().create_future()
        done = asyncio.Event()
        self.pending[cid] = {"fut": fut, "done": done, "host": host.uid}
        try:
            await host.send({"t": "incoming", "conn": cid})
            try:
                hr, hw = await asyncio.wait_for(fut, JOIN_TIMEOUT)
            except asyncio.TimeoutError:
                writer.write(b'{"t":"error","cmd":"join","msg":"Der Gastgeber antwortet nicht."}\n')
                await writer.drain()
                return
        finally:
            self.pending.pop(cid, None)
        try:
            ready = b'{"t":"ready"}\n'
            hw.write(ready)
            writer.write(ready)
            await asyncio.gather(hw.drain(), writer.drain())
            await asyncio.gather(pump(reader, hw), pump(hr, writer))
        finally:
            done.set()
            for w in (hw, writer):
                try:
                    w.close()
                except Exception:  # noqa: BLE001
                    pass


async def main_async(args):
    ctx = None
    if args.tls_cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(args.tls_cert, args.tls_key or None)
    hub = Hub(args.data, args.key)
    server = await asyncio.start_server(hub.handle, args.host, args.port, ssl=ctx, limit=MAX_LINE)
    port = server.sockets[0].getsockname()[1]
    print(f"DeadSky Hub läuft auf {args.host}:{port} ({'TLS' if ctx else 'unverschlüsselt'}, "
          f"{len(hub.users)} Nutzer, Schlüssel {'an' if hub.key else 'aus'})", flush=True)
    async with server:
        await server.serve_forever()


def main():
    ap = argparse.ArgumentParser(description="DeadSky Hub")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=25800)
    ap.add_argument("--data", default="hub_data.json")
    ap.add_argument("--key", default=os.environ.get("DEADSKY_HUB_KEY", ""))
    ap.add_argument("--tls-cert")
    ap.add_argument("--tls-key")
    args = ap.parse_args()
    try:
        asyncio.run(main_async(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
