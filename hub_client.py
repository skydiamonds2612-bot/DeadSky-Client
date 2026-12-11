"""
Hub-Client des DeadSky Launchers: Freunde, Einladungen, Tunnel und Fake-LAN.

Gastgeber: öffnet seine Welt für LAN; Freunde verbinden sich durch den Hub-Tunnel mit diesem Port.
Gast:      bekommt lokal einen Port, der in den Tunnel führt, und meldet ihn per LAN-Ankündigung an
           (dadurch erscheint die Welt in Minecraft unter "Mehrspieler" wie eine normale LAN-Welt).
"""
import json
import re
import secrets
import socket
import ssl
import threading
import time

LAN_GROUP = ("224.0.2.60", 4445)
DEFAULT_PORT = 25800


# --------------------------------------------------------------------------- Netzwerk-Helfer
def parse_addr(addr: str):
    a = addr.strip()
    tls = False
    if a.startswith("tls://"):
        tls, a = True, a[6:]
    elif a.startswith("tcp://"):
        a = a[6:]
    host, sep, port = a.rpartition(":")
    if not sep or not port.isdigit():
        host, port = a, str(DEFAULT_PORT)
    return host.strip("[]"), int(port), tls


def open_socket(addr: str, timeout=10):
    host, port, tls = parse_addr(addr)
    raw = socket.create_connection((host, port), timeout=timeout)
    raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    if tls:
        return ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    return raw


def read_line(sock, limit=16384, timeout=15):
    """Liest eine JSON-Zeile byteweise, damit danach folgende Rohdaten unberührt bleiben."""
    sock.settimeout(timeout)
    buf = bytearray()
    while True:
        ch = sock.recv(1)
        if not ch:
            raise ConnectionError("Verbindung geschlossen")
        if ch == b"\n":
            break
        buf += ch
        if len(buf) > limit:
            raise ValueError("Antwort zu lang")
    sock.settimeout(None)
    return json.loads(buf.decode("utf-8"))


def pipe(a, b):
    """Leitet Daten in beide Richtungen weiter, bis eine Seite endet."""
    def copy(src, dst):
        try:
            while True:
                data = src.recv(65536)
                if not data:
                    break
                dst.sendall(data)
        except OSError:
            pass
        finally:
            try:
                dst.shutdown(socket.SHUT_WR)
            except (OSError, ValueError):
                pass

    t = threading.Thread(target=copy, args=(a, b), daemon=True)
    t.start()
    copy(b, a)
    t.join(timeout=5)
    for s in (a, b):
        try:
            s.close()
        except OSError:
            pass


class Forwarder:
    """Lokaler Port, dessen Verbindungen durch den Tunnel zum Gastgeber laufen."""

    def __init__(self, open_remote, bind="0.0.0.0"):
        self.open_remote = open_remote
        self.closed = False
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((bind, 0))
        self.srv.listen(16)
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while not self.closed:
            try:
                client, _ = self.srv.accept()
            except OSError:
                break
            threading.Thread(target=self._serve, args=(client,), daemon=True).start()

    def _serve(self, client):
        try:
            client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            remote = self.open_remote()
        except Exception:  # noqa: BLE001
            client.close()
            return
        pipe(client, remote)

    def close(self):
        self.closed = True
        for fn in (lambda: self.srv.shutdown(socket.SHUT_RDWR), self.srv.close):
            try:
                fn()
            except OSError:
                pass


class LanAnnouncer(threading.Thread):
    """Sendet die Ankündigung, die Minecraft im Mehrspieler-Menü als LAN-Welt anzeigt."""

    def __init__(self, motd: str, port: int):
        super().__init__(daemon=True)
        motd = re.sub(r"[\[\]\r\n]", "", motd)[:60]
        self.payload = f"[MOTD]{motd}[/MOTD][AD]{port}[/AD]".encode("utf-8")
        self._stop = threading.Event()

    def run(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        except OSError:
            return
        while True:
            try:
                s.sendto(self.payload, LAN_GROUP)
            except OSError:
                pass
            if self._stop.wait(1.5):
                break
        s.close()

    def stop(self):
        self._stop.set()


# --------------------------------------------------------------------------- Client
class HubClient:
    def __init__(self, get_cfg, set_cfg, log=lambda m: None):
        self.get_cfg, self.set_cfg, self.log = get_cfg, set_cfg, log
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = None
        self._sock = None
        self._send_lock = threading.Lock()
        self._cmd_lock = threading.Lock()
        self._cv = threading.Condition()
        self._reply = None
        self.connected = False
        self.error = ""
        self.state = {"me": None, "friends": [], "incoming": [], "outgoing": [], "invites": []}
        self.room = None
        self.hosted_world = ""
        self.lan_port = None
        self.forwarder = None
        self.announcer = None
        self.joined = None

    # ------------------------------------------------------------------ Lebenszyklus
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._wake.set()
        self._close_sock()
        self.leave()

    def reload(self):
        """Adresse oder Name wurde geändert: neu verbinden."""
        self._close_sock()
        self._wake.set()

    def _close_sock(self):
        s, self._sock = self._sock, None
        if s:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except (OSError, ValueError):
                pass
            try:
                s.close()
            except OSError:
                pass

    def _identity(self):
        cfg = self.get_cfg()
        uid, secret = cfg.get("hub_id"), cfg.get("hub_secret")
        if not uid or not secret:
            alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            uid = "".join(secrets.choice(alphabet) for _ in range(10))
            secret = secrets.token_hex(24)
            self.set_cfg({"hub_id": uid, "hub_secret": secret})
        return uid, secret

    def _addr(self):
        return (self.get_cfg().get("hub_addr") or "").strip()

    def _loop(self):
        backoff = 1
        while not self._stop.is_set():
            addr = self._addr()
            if not addr:
                self._set_connected(False)
                self._wake.wait(1.0)
                self._wake.clear()
                continue
            started = time.time()
            try:
                self._session(addr)
            except Exception as e:  # noqa: BLE001
                self.error = str(e) or e.__class__.__name__
            self._set_connected(False)
            if self._stop.is_set():
                break
            if time.time() - started > 30:
                backoff = 1
            self._wake.wait(backoff)
            self._wake.clear()
            backoff = min(backoff * 2, 15)

    def _set_connected(self, value):
        if self.connected and not value:
            self.room = None
            self.state = {"me": None, "friends": [], "incoming": [], "outgoing": [], "invites": []}
        self.connected = value

    def _session(self, addr):
        sock = open_socket(addr)
        self._sock = sock
        uid, secret = self._identity()
        cfg = self.get_cfg()
        name = re.sub(r"[^A-Za-z0-9_]", "", str(cfg.get("name", "")))[:16] or "Spieler"
        self._send({"t": "hello", "id": uid, "secret": secret, "name": name, "key": cfg.get("hub_key", "")})
        first = read_line(sock)
        if first.get("t") != "ok":
            raise RuntimeError(first.get("msg", "Der Hub hat die Anmeldung abgelehnt."))
        self.connected, self.error = True, ""
        last_rx = [time.time()]
        alive = threading.Event()

        def keepalive():
            while not alive.wait(20):
                if time.time() - last_rx[0] > 60:
                    self._close_sock()
                    return
                try:
                    self._send({"t": "ping"})
                except OSError:
                    return
        threading.Thread(target=keepalive, daemon=True).start()
        try:
            for line in sock.makefile("rb"):
                last_rx[0] = time.time()
                try:
                    self._on_msg(json.loads(line))
                except ValueError:
                    continue
        finally:
            alive.set()

    def _on_msg(self, msg):
        t = msg.get("t")
        if t == "state":
            self.state = {k: msg.get(k) or ([] if k != "me" else None)
                          for k in ("me", "friends", "incoming", "outgoing", "invites")}
        elif t in ("ack", "error"):
            with self._cv:
                self._reply = msg
                self._cv.notify_all()
        elif t == "incoming":
            threading.Thread(target=self._serve_incoming, args=(msg.get("conn"),), daemon=True).start()

    def _send(self, obj):
        data = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
        with self._send_lock:
            s = self._sock
            if s is None:
                raise OSError("keine Verbindung")
            s.sendall(data)

    # ------------------------------------------------------------------ Befehle
    def _request(self, msg, timeout=5):
        if not self.connected:
            return {"ok": False, "error": "Nicht mit dem Hub verbunden."}
        with self._cmd_lock:
            with self._cv:
                self._reply = None
            try:
                self._send(msg)
            except OSError as e:
                return {"ok": False, "error": str(e)}
            deadline = time.time() + timeout
            with self._cv:
                while not (self._reply and self._reply.get("cmd") == msg["t"]):
                    left = deadline - time.time()
                    if left <= 0:
                        return {"ok": False, "error": "Keine Antwort vom Hub."}
                    self._cv.wait(left)
                reply = self._reply
        if reply["t"] == "error":
            return {"ok": False, "error": reply.get("msg", "Fehler")}
        return {"ok": True, **{k: v for k, v in reply.items() if k not in ("t", "cmd")}}

    def add(self, code):
        return self._request({"t": "add", "code": code})

    def accept(self, fid):
        return self._request({"t": "accept", "id": fid})

    def decline(self, fid):
        return self._request({"t": "decline", "id": fid})

    def cancel(self, fid):
        return self._request({"t": "cancel", "id": fid})

    def remove(self, fid):
        return self._request({"t": "remove", "id": fid})

    def dismiss(self, iid):
        return self._request({"t": "dismiss", "iid": iid})

    def invite(self, friend, world, lan_port):
        """Lädt einen Freund in die Welt ein, die auf lan_port (LAN) läuft."""
        self.lan_port = int(lan_port)
        if not self.room or self.hosted_world != world:
            r = self._request({"t": "host", "world": world})
            if not r["ok"]:
                return r
            self.room, self.hosted_world = r["room"], world
        return self._request({"t": "invite", "friend": friend})

    def unhost(self):
        r = self._request({"t": "unhost"})
        self.room = None
        return r

    # ------------------------------------------------------------------ Tunnel
    def _hub_stream(self, first_msg):
        addr = self._addr()
        s = open_socket(addr)
        try:
            uid, secret = self._identity()
            first_msg.update({"id": uid, "secret": secret})
            s.sendall((json.dumps(first_msg) + "\n").encode())
            reply = read_line(s)
            if reply.get("t") != "ready":
                raise ConnectionError(reply.get("msg", "Tunnel abgelehnt"))
            return s
        except Exception:
            s.close()
            raise

    def _serve_incoming(self, cid):
        """Ein Freund verbindet sich: Tunnel-Verbindung zum Hub <-> lokale LAN-Welt."""
        try:
            port = self.lan_port
            if not port or not cid:
                return
            remote = self._hub_stream({"t": "data", "conn": cid})
            try:
                local = socket.create_connection(("127.0.0.1", port), timeout=5)
            except OSError:
                remote.close()
                return
            local.settimeout(None)
            pipe(local, remote)
        except Exception:  # noqa: BLE001
            pass

    def join(self, iid):
        """Verbindet dich mit der Welt einer Einladung (lokaler Port + LAN-Ankündigung)."""
        inv = next((i for i in (self.state.get("invites") or []) if i["iid"] == iid), None)
        if not inv:
            return {"ok": False, "error": "Einladung nicht gefunden oder abgelaufen."}
        self.leave()
        fw = Forwarder(lambda: self._hub_stream({"t": "join", "iid": iid}))
        motd = f"{inv['from']}: {inv['world']} (DeadSky)"
        ann = LanAnnouncer(motd, fw.port)
        ann.start()
        self.forwarder, self.announcer = fw, ann
        self.joined = {"iid": iid, "port": fw.port, "address": f"127.0.0.1:{fw.port}",
                       "from": inv["from"], "world": inv["world"], "motd": motd}
        return {"ok": True, **self.joined}

    def leave(self):
        if self.announcer:
            self.announcer.stop()
        if self.forwarder:
            self.forwarder.close()
        self.announcer = self.forwarder = self.joined = None

    # ------------------------------------------------------------------ Status
    def snapshot(self):
        cfg = self.get_cfg()
        st = self.state
        return {"configured": bool(self._addr()), "addr": cfg.get("hub_addr", ""),
                "connected": self.connected, "error": self.error,
                "me": st.get("me"), "friends": st.get("friends") or [],
                "incoming": st.get("incoming") or [], "outgoing": st.get("outgoing") or [],
                "invites": st.get("invites") or [],
                "hosting": ({"room": self.room, "world": self.hosted_world, "port": self.lan_port}
                            if self.room else None),
                "joined": self.joined}
