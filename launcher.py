#!/usr/bin/env python3
"""
DeadSky Client (v2) - ein schlanker Minecraft-Java-Launcher (nur Python-Standardbibliothek).

Funktionen
  * Lädt den OFFIZIELLEN Minecraft-Client, Bibliotheken, Assets und die passende Java-Runtime von Mojang
  * Alle Release- (und optional Snapshot-)Versionen
  * Fabric Loader + DeadSky-Mod (Ingame-Menü, Rainbow-Module, Freunde), Mods in <Datenordner>/instances/*/mods
  * Login: Offline-Modus oder Microsoft-Konto (Device-Code-Login)
  * Einstellbarer RAM, eigener Java-Pfad, zusätzliche JVM-Argumente
  * Mod-Manager mit Modrinth- und CurseForge-Tab (inkl. Abhängigkeiten);
    Fabric API wird beim Start automatisch installiert
  * Pro Minecraft-Version und Loader eine eigene Instanz (eigener mods-Ordner)
  * Moderne Oberfläche im eigenen App-Fenster (Edge/Chrome), Freunde-Hub mit Fake-LAN-Tunnel

Start:  python launcher.py        (Python 3.9+, kein tkinter nötig)
Als fertige Programmdatei ohne Python: siehe build.py und README.md
"""
import collections
import hashlib
import hmac
import http.server
import json
import os
import platform
import re
import shlex
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:  # aktuelle CA-Zertifikate, falls vorhanden (nötig bei manchen Python-Installationen unter macOS)
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:
    pass

import hub_client

# --------------------------------------------------------------------------- Konstanten
LAUNCHER_NAME = "DeadSky Client"
LAUNCHER_VERSION = "2"
UA = f"DeadSkyClient/{LAUNCHER_VERSION}"

MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
RESOURCES_URL = "https://resources.download.minecraft.net"
RUNTIME_ALL_URL = ("https://launchermeta.mojang.com/v1/products/java-runtime/"
                   "2ec0cc96c44e5a76b9c8b7c39df7210883d12871/all.json")
FABRIC_META = "https://meta.fabricmc.net/v2"
MODRINTH = "https://api.modrinth.com/v2"
CURSEFORGE = "https://api.curseforge.com/v1"

MS_DEVICE_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/devicecode"
MS_TOKEN_URL = "https://login.microsoftonline.com/consumers/oauth2/v2.0/token"
MS_SCOPE = "XboxLive.signin offline_access"
XBL_URL = "https://user.auth.xboxlive.com/user/authenticate"
XSTS_URL = "https://xsts.auth.xboxlive.com/xsts/authorize"
MC_LOGIN_URL = "https://api.minecraftservices.com/authentication/login_with_xbox"
MC_PROFILE_URL = "https://api.minecraftservices.com/minecraft/profile"

SYSTEM = platform.system()
OS_NAME = {"Windows": "windows", "Darwin": "osx"}.get(SYSTEM, "linux")
MACHINE = platform.machine().lower()
IS_ARM = MACHINE in ("arm64", "aarch64")
IS_32 = (not IS_ARM) and sys.maxsize <= 2 ** 32
OS_ARCH = "x86" if IS_32 else ("arm64" if IS_ARM else "x86_64")


def default_data_dir() -> Path:
    if OS_NAME == "windows":
        return Path(os.environ.get("APPDATA", Path.home())) / ".deadsky"
    if OS_NAME == "osx":
        return Path.home() / "Library" / "Application Support" / "deadsky"
    return Path.home() / ".deadsky"


def pointer_file() -> Path:
    """Kleine Datei, die sich den gewählten Installationsordner merkt (liegt immer am selben Ort)."""
    if OS_NAME == "windows":
        return Path(os.environ.get("APPDATA", Path.home())) / "DeadSky-Ort.txt"
    return default_data_dir().parent / ".deadsky-ort"


def data_dir() -> Path:
    try:
        chosen = pointer_file().read_text(encoding="utf-8").strip()
        if chosen:
            return Path(chosen)
    except OSError:
        pass
    return default_data_dir()


def set_root(path: Path):
    """Setzt den Installationsordner (und alle davon abgeleiteten Pfade) neu."""
    g = globals()
    g["ROOT"] = path
    g["VERSIONS"], g["LIBS"], g["ASSETS"] = path / "versions", path / "libraries", path / "assets"
    g["RUNTIME"], g["INSTANCES"], g["CONFIG"] = path / "runtime", path / "instances", path / "launcher_config.json"


def app_dir() -> Path:
    """Ordner mit den mitgelieferten Dateien (ui/, bundled_mods/) - auch in der gebauten Programmdatei."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


ROOT = data_dir()
VERSIONS = ROOT / "versions"
LIBS = ROOT / "libraries"
ASSETS = ROOT / "assets"
RUNTIME = ROOT / "runtime"
INSTANCES = ROOT / "instances"
BUNDLED_MODS = app_dir() / "bundled_mods"
UI_DIR = app_dir() / "ui"
DEFAULT_VERSION = "1.21.1"
CONFIG = ROOT / "launcher_config.json"

DEFAULT_CFG = {
    "mode": "offline",       # offline | microsoft
    "name": "Player",
    "version": "",
    "snapshots": False,
    "fabric": True,
    "ram": 3072,
    "java": "",
    "jvm_args": "",
    "ms_client_id": "",
    "onboarded": False,
    "setup_done": False,
    "ms_account": {},
    "cf_key": "",
    "allow_offline": None,   # None = automatisch (an, wenn Offline-Konto)
    "hub_addr": "",
    "hub_key": "",
    "hub_id": "",
    "hub_secret": "",
}


# --------------------------------------------------------------------------- Hilfsfunktionen
def load_cfg() -> dict:
    cfg = dict(DEFAULT_CFG)
    try:
        cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def save_cfg(cfg: dict) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


def sha1_file(path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def valid(path: Path, sha1=None, size=None) -> bool:
    """Datei vorhanden und plausibel? (Größe reicht, sonst SHA1)"""
    if not path.is_file():
        return False
    if size is not None:
        return path.stat().st_size == size
    if sha1:
        return sha1_file(path) == sha1
    return True


def http_json(url, data=None, headers=None, form=False):
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            obj = json.loads(raw)
        except Exception:
            raise RuntimeError(f"HTTP {e.code} bei {url}")
        if isinstance(obj, dict):
            obj["_status"] = e.code
            return obj
        raise RuntimeError(f"HTTP {e.code} bei {url}")


def fetch_json(url):
    r = http_json(url)
    if isinstance(r, dict) and "_status" in r:
        raise RuntimeError(f"HTTP {r['_status']} bei {url}")
    return r


def download(url, dest: Path, sha1=None, retries=3):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(dest) + ".part")
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            if sha1 and sha1_file(tmp) != sha1:
                raise IOError("SHA1 stimmt nicht überein")
            os.replace(tmp, dest)
            return
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1 + i)
    raise RuntimeError(f"Download fehlgeschlagen: {url} ({last})")


def maven_path(name: str) -> str:
    parts = name.split(":")
    group, art, ver = parts[0], parts[1], parts[2]
    classifier = parts[3] if len(parts) > 3 else None
    ext = "jar"
    if "@" in ver:
        ver, ext = ver.split("@")
    fn = f"{art}-{ver}" + (f"-{classifier}" if classifier else "") + "." + ext
    return f"{group.replace('.', '/')}/{art}/{ver}/{fn}"


def offline_uuid(name: str) -> str:
    h = bytearray(hashlib.md5(("OfflinePlayer:" + name).encode("utf-8")).digest())
    h[6] = (h[6] & 0x0F) | 0x30
    h[8] = (h[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(h)))


# --------------------------------------------------------------------------- Regeln / Versions-JSON
def rule_matches(r: dict) -> bool:
    if "features" in r:  # wir aktivieren keine optionalen Features (Demo, Auflösung, ...)
        return False
    o = r.get("os")
    if o:
        if "name" in o and o["name"] != OS_NAME:
            return False
        if "arch" in o and o["arch"] != OS_ARCH:
            return False
        if "version" in o and not re.match(o["version"], platform.version()):
            return False
    return True


def rules_allow(rules) -> bool:
    if not rules:
        return True
    allowed = False
    for r in rules:
        if rule_matches(r):
            allowed = r.get("action") == "allow"
    return allowed


def load_version(vid: str) -> dict:
    data = json.loads((VERSIONS / vid / f"{vid}.json").read_text(encoding="utf-8"))
    if "inheritsFrom" not in data:
        data["_jar_id"] = data.get("jar", vid)
        return data
    parent = load_version(data["inheritsFrom"])
    merged = dict(parent)
    for k, v in data.items():
        if k not in ("libraries", "arguments"):
            merged[k] = v
    merged["libraries"] = data.get("libraries", []) + parent.get("libraries", [])
    if "arguments" in data or "arguments" in parent:
        args = {"game": [], "jvm": []}
        for src in (parent, data):
            for t in args:
                args[t] += (src.get("arguments") or {}).get(t, [])
        merged["arguments"] = args
    merged["_jar_id"] = parent["_jar_id"]
    return merged


def flatten_args(items) -> list:
    out = []
    for it in items:
        if isinstance(it, str):
            out.append(it)
        elif rules_allow(it.get("rules")):
            v = it["value"]
            out += [v] if isinstance(v, str) else list(v)
    return out


def substitute(s: str, variables: dict) -> str:
    return re.sub(r"\$\{(\w+)\}", lambda m: str(variables.get(m.group(1), m.group(0))), s)


# --------------------------------------------------------------------------- Microsoft-Login
def ms_builtin_id():
    """Von dir (dem Entwickler) einmal registrierte App-Kennung, fest in der Programmdatei: ms_client_id.txt oder Umgebungsvariable."""
    cid = os.environ.get("DEADSKY_MS_CLIENT_ID", "").strip()
    if cid:
        return cid
    try:
        for line in (app_dir() / "ms_client_id.txt").read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line
    except OSError:
        pass
    return ""


def ms_device_flow(client_id, log, prompt=None, cancelled=None):
    r = http_json(MS_DEVICE_URL, {"client_id": client_id, "scope": MS_SCOPE}, form=True)
    if "device_code" not in r:
        raise RuntimeError(f"Microsoft-Login nicht möglich: {r.get('error_description', r)}")
    log(f">>> Öffne {r['verification_uri']} und gib den Code ein: {r['user_code']}")
    if prompt:
        prompt({"url": r["verification_uri"], "code": r["user_code"]})
    try:
        webbrowser.open(r["verification_uri"])
    except Exception:
        pass
    interval = int(r.get("interval", 5))
    deadline = time.time() + int(r.get("expires_in", 900))
    while time.time() < deadline:
        time.sleep(interval)
        if cancelled and cancelled():
            if prompt:
                prompt(None)
            raise RuntimeError("Anmeldung abgebrochen.")
        t = http_json(MS_TOKEN_URL, {
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": client_id, "device_code": r["device_code"]}, form=True)
        if "access_token" in t:
            if prompt:
                prompt(None)
            return t
        err = t.get("error")
        if err == "authorization_pending":
            continue
        if err == "slow_down":
            interval += 5
            continue
        if prompt:
            prompt(None)
        raise RuntimeError(f"Login abgebrochen: {t.get('error_description', err)}")
    if prompt:
        prompt(None)
    raise RuntimeError("Login-Code abgelaufen.")


def ms_login(cfg, log, prompt=None, cancelled=None):
    """Gibt (name, uuid, minecraft_token) zurück."""
    cid = cfg.get("ms_client_id", "").strip() or ms_builtin_id()
    if not cid:
        raise RuntimeError("Für den Microsoft-Login fehlt die App-Kennung (Azure-Client-ID). "
                           "Trage sie in den Einstellungen ein oder baue sie als ms_client_id.txt ein (siehe README).")
    acc = cfg.setdefault("ms_account", {})
    tok = None
    if acc.get("refresh_token"):
        t = http_json(MS_TOKEN_URL, {"grant_type": "refresh_token", "client_id": cid,
                                     "refresh_token": acc["refresh_token"], "scope": MS_SCOPE}, form=True)
        if "access_token" in t:
            tok = t
    if tok is None:
        tok = ms_device_flow(cid, log, prompt, cancelled)
    acc["refresh_token"] = tok.get("refresh_token", acc.get("refresh_token", ""))

    xbl = http_json(XBL_URL, {"Properties": {"AuthMethod": "RPS", "SiteName": "user.auth.xboxlive.com",
                                             "RpsTicket": "d=" + tok["access_token"]},
                              "RelyingParty": "http://auth.xboxlive.com", "TokenType": "JWT"})
    if "Token" not in xbl:
        raise RuntimeError(f"Xbox-Login fehlgeschlagen: {xbl}")
    uhs = xbl["DisplayClaims"]["xui"][0]["uhs"]
    xsts = http_json(XSTS_URL, {"Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl["Token"]]},
                                "RelyingParty": "rp://api.minecraftservices.com/", "TokenType": "JWT"})
    if "Token" not in xsts:
        raise RuntimeError("XSTS-Login fehlgeschlagen (Xbox-Profil/Alterseinstellung des Kontos prüfen): "
                           f"{xsts.get('XErr', xsts)}")
    mc = http_json(MC_LOGIN_URL, {"identityToken": f"XBL3.0 x={uhs};{xsts['Token']}"})
    if "access_token" not in mc:
        raise RuntimeError(f"Minecraft-Login fehlgeschlagen: {mc}")
    prof = http_json(MC_PROFILE_URL, headers={"Authorization": "Bearer " + mc["access_token"]})
    if "id" not in prof:
        raise RuntimeError("Dieses Konto besitzt kein Minecraft: Java Edition.")
    pid = prof["id"]
    pid = f"{pid[0:8]}-{pid[8:12]}-{pid[12:16]}-{pid[16:20]}-{pid[20:]}"
    acc["name"], acc["uuid"] = prof["name"], pid
    return prof["name"], pid, mc["access_token"]


# --------------------------------------------------------------------------- Mods (Modrinth / CurseForge)
MR_FABRIC_API = "P7dR8mSH"      # Modrinth-ID von Fabric API
CF_FABRIC_API = "306612"        # CurseForge-ID von Fabric API


def glob_escape(s: str) -> str:
    return re.sub(r"([\[\]*?])", r"[\1]", s)


def instance_dir(mc: str, fabric: bool) -> Path:
    return INSTANCES / f"{mc}-{'fabric' if fabric else 'vanilla'}"


class ManualDownload(Exception):
    """CurseForge-Mod, den der Autor nicht über Launcher-APIs freigegeben hat."""

    def __init__(self, title, page):
        super().__init__(f"{title}: Der Autor erlaubt keinen Download über Launcher. "
                         f"Bitte manuell von {page} laden und in den Mods-Ordner legen.")
        self.page = page


def mr_search(query, mc):
    facets = [["project_type:mod"], ["categories:fabric"], [f"versions:{mc}"]]
    params = {"query": query, "facets": json.dumps(facets), "limit": 30,
              "index": "relevance" if query else "downloads"}
    r = fetch_json(f"{MODRINTH}/search?" + urllib.parse.urlencode(params))
    return [{"source": "modrinth", "id": h["project_id"], "title": h["title"],
             "author": h.get("author", ""), "desc": h.get("description", ""),
             "downloads": h.get("downloads", 0),
             "page": f"https://modrinth.com/mod/{h.get('slug', h['project_id'])}"} for h in r["hits"]]


def mr_pick(pid, mc):
    params = {"game_versions": json.dumps([mc]), "loaders": json.dumps(["fabric"])}
    vs = fetch_json(f"{MODRINTH}/project/{pid}/version?" + urllib.parse.urlencode(params))
    if not vs:
        raise RuntimeError(f"Keine Fabric-Version für Minecraft {mc} vorhanden.")
    v = next((x for x in vs if x.get("version_type") == "release"), vs[0])
    f = next((x for x in v["files"] if x.get("primary")), v["files"][0])
    deps = []
    for d in v.get("dependencies", []):
        if d.get("dependency_type") != "required":
            continue
        dpid = d.get("project_id")
        if not dpid and d.get("version_id"):
            dpid = fetch_json(f"{MODRINTH}/version/{d['version_id']}")["project_id"]
        if dpid:
            deps.append({"source": "modrinth", "id": dpid})
    return {"filename": f["filename"], "url": f["url"], "sha1": f.get("hashes", {}).get("sha1"), "deps": deps}


def cf_json(path, params, key):
    if not key:
        raise RuntimeError("Für CurseForge wird ein (kostenloser) API-Key benötigt - Feld oben im Tab.")
    r = http_json(f"{CURSEFORGE}{path}?" + urllib.parse.urlencode(params), headers={"x-api-key": key})
    if isinstance(r, dict) and "_status" in r:
        raise RuntimeError(f"CurseForge: HTTP {r['_status']} (API-Key korrekt?)")
    return r


def cf_search(query, mc, key):
    params = {"gameId": 432, "classId": 6, "gameVersion": mc, "modLoaderType": 4,
              "sortField": 2, "sortOrder": "desc", "pageSize": 30}
    if query:
        params["searchFilter"] = query
    r = cf_json("/mods/search", params, key)
    return [{"source": "curseforge", "id": m["id"], "title": m["name"],
             "author": ", ".join(a["name"] for a in m.get("authors", [])),
             "desc": m.get("summary", ""), "downloads": int(m.get("downloadCount", 0)),
             "page": m.get("links", {}).get("websiteUrl", "")} for m in r["data"]]


def cf_pick(mid, mc, key, page=""):
    r = cf_json(f"/mods/{mid}/files", {"gameVersion": mc, "modLoaderType": 4, "pageSize": 30}, key)
    files = sorted(r["data"], key=lambda x: x["fileDate"], reverse=True)
    if not files:
        raise RuntimeError(f"Keine Fabric-Datei für Minecraft {mc} vorhanden.")
    f = next((x for x in files if x.get("releaseType") == 1), files[0])
    if not f.get("downloadUrl"):
        raise ManualDownload(f["fileName"], page or f"https://www.curseforge.com/projects/{mid}")
    sha1 = next((h["value"] for h in f.get("hashes", []) if h.get("algo") == 1), None)
    deps = [{"source": "curseforge", "id": d["modId"]}
            for d in f.get("dependencies", []) if d.get("relationType") == 3]
    return {"filename": f["fileName"], "url": f["downloadUrl"], "sha1": sha1, "deps": deps}


def meta_load(mods: Path) -> dict:
    try:
        return json.loads((mods / ".deadsky_mods.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def meta_save(mods: Path, meta: dict) -> None:
    mods.mkdir(parents=True, exist_ok=True)
    (mods / ".deadsky_mods.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")


def is_installed(mods: Path, meta: dict, source: str, mid) -> bool:
    for fn, m in meta.items():
        if m.get("source") == source and str(m.get("id")) == str(mid) and (mods / fn).exists():
            return True
    fid = MR_FABRIC_API if source == "modrinth" else CF_FABRIC_API
    if str(mid) == fid and mods.is_dir():  # auch manuell abgelegtes Fabric API erkennen
        return any(p.name.lower().startswith("fabric-api") for p in mods.glob("*.jar"))
    return False


def install_mod(hit, mc, mods: Path, key, log, top=True, seen=None):
    """Installiert eine Mod samt benötigter Abhängigkeiten in den mods-Ordner."""
    seen = set() if seen is None else seen
    sid = (hit["source"], str(hit["id"]))
    if sid in seen:
        return
    seen.add(sid)
    mods.mkdir(parents=True, exist_ok=True)
    if not top and is_installed(mods, meta_load(mods), *sid):
        return
    if hit["source"] == "modrinth":
        pick = mr_pick(hit["id"], mc)
    else:
        pick = cf_pick(hit["id"], mc, key, hit.get("page", ""))
    fn = os.path.basename(pick["filename"])
    if not fn or fn.startswith("."):
        raise RuntimeError("Ungültiger Dateiname in der Mod-Quelle.")
    for dep in pick["deps"]:  # Abhängigkeiten zuerst
        try:
            install_mod(dep, mc, mods, key, log, False, seen)
        except Exception as e:  # noqa: BLE001
            log(f"  Abhängigkeit {dep['id']} nicht installiert: {e}")
    log(f"Lade {fn} ...")
    download(pick["url"], mods / fn, pick["sha1"])
    meta = meta_load(mods)
    for old, m in list(meta.items()):  # alte Version derselben Mod ersetzen
        if (m.get("source"), str(m.get("id"))) == sid and old != fn:
            (mods / old).unlink(missing_ok=True)
            del meta[old]
    meta[fn] = {"source": hit["source"], "id": hit["id"], "title": hit.get("title", fn)}
    meta_save(mods, meta)
    log(f"Installiert: {fn}")


# Welche Minecraft-Versionen eine mitgelieferte Mod-Jar abdeckt (Schlüssel = Version, gegen die sie gebaut wurde).
MOD_COVERS = {
    "1.20.1": ["1.20", "1.20.1"],
    "1.20.4": ["1.20.2", "1.20.3", "1.20.4"],
    "1.20.6": ["1.20.5", "1.20.6"],
    "1.21.1": ["1.21", "1.21.1"],
    "1.21.3": ["1.21.2", "1.21.3"],
    "1.21.4": ["1.21.4"],
}


def _jar_key(p: Path):
    m = re.match(r"deadsky-client-(.+?)-\d", p.name)
    return m.group(1) if m else None


def bundled_mod_jars(mc):
    """Mitgelieferte Jar(s), die zur Minecraft-Version passen (auch wenn sie für eine Nachbarversion gebaut wurde)."""
    if not BUNDLED_MODS.is_dir():
        return []
    keys = {k for k, covered in MOD_COVERS.items() if mc == k or mc in covered}
    keys.add(mc)
    return sorted(p for p in BUNDLED_MODS.glob("deadsky-client-*.jar")
                  if _jar_key(p) in keys and "sources" not in p.name and "dev" not in p.name)


def bundled_versions():
    out = set()
    if BUNDLED_MODS.is_dir():
        for p in BUNDLED_MODS.glob("deadsky-client-*.jar"):
            key = _jar_key(p)
            if key and "sources" not in p.name:
                out.add(key)
                out.update(MOD_COVERS.get(key, []))
    return out


def install_bundled_mods(mc, mods: Path, log):
    """Kopiert die mitgelieferte DeadSky-Mod (passend zur Minecraft-Version) in den mods-Ordner."""
    jars = bundled_mod_jars(mc)
    if not jars:
        return
    jar = jars[-1]
    mods.mkdir(parents=True, exist_ok=True)
    meta = meta_load(mods)
    for old in mods.glob("deadsky-client-*.jar"):
        if old.name != jar.name:
            old.unlink(missing_ok=True)
            meta.pop(old.name, None)
    dest = mods / jar.name
    if not dest.exists() or dest.stat().st_size != jar.stat().st_size:
        shutil.copyfile(jar, dest)
        log(f"DeadSky-Mod installiert: {jar.name}")
    meta[jar.name] = {"source": "mitgeliefert", "id": "deadsky", "title": "DeadSky Client"}
    meta_save(mods, meta)


def list_installed(mods: Path):
    meta = meta_load(mods)
    out = []
    for p in sorted(mods.glob("*.jar")) if mods.is_dir() else []:
        m = meta.get(p.name, {})
        out.append((p.name, m.get("title", ""), m.get("source", "manuell")))
    return out


def remove_mod(mods: Path, fn: str) -> None:
    fn = os.path.basename(fn)
    (mods / fn).unlink(missing_ok=True)
    meta = meta_load(mods)
    meta.pop(fn, None)
    meta_save(mods, meta)


# --------------------------------------------------------------------------- Kernlogik
class Core:
    def __init__(self, cfg, log, progress, extra_jvm=None):
        self.cfg, self.log, self.progress = cfg, log, progress
        self.extra_jvm = list(extra_jvm or [])
        self.on_login = None
        self.game = instance_dir(cfg.get("version", ""), cfg.get("fabric", False))

    def ensure_fabric_api(self):
        mods = self.game / "mods"
        mods.mkdir(parents=True, exist_ok=True)
        if is_installed(mods, meta_load(mods), "modrinth", MR_FABRIC_API):
            return
        try:
            self.log("Installiere Fabric API ...")
            install_mod({"source": "modrinth", "id": MR_FABRIC_API, "title": "Fabric API"},
                        self.cfg["version"], mods, "", self.log)
        except Exception as e:  # noqa: BLE001
            self.log(f"Fabric API konnte nicht installiert werden: {e}")

    # -- Downloads
    def download_all(self, tasks, label):
        todo = [t for t in tasks if not valid(t[1], t[2], t[3])]
        total = len(todo)
        if not total:
            return
        self.progress(0, total, label)
        done = 0
        with ThreadPoolExecutor(16) as ex:
            futs = [ex.submit(download, u, p, s) for u, p, s, _ in todo]
            for f in as_completed(futs):
                f.result()
                done += 1
                self.progress(done, total, label)

    # -- Versionen
    def install_version(self, mc, fabric):
        self.log(f"Prüfe Version {mc} ...")
        vjson = VERSIONS / mc / f"{mc}.json"
        try:
            manifest = fetch_json(MANIFEST_URL)
            entry = next((v for v in manifest["versions"] if v["id"] == mc), None)
            if entry:
                if not valid(vjson, entry.get("sha1")):
                    download(entry["url"], vjson, entry.get("sha1"))
            elif not vjson.exists():
                raise RuntimeError(f"Version {mc} nicht gefunden.")
        except (OSError, RuntimeError) as e:
            if not vjson.exists():
                raise
            self.log(f"Kein Zugriff auf Mojang ({e}) - nutze die installierte Version.")
        if not fabric:
            return mc
        try:
            q = urllib.parse.quote(mc)
            loaders = fetch_json(f"{FABRIC_META}/versions/loader/{q}")
            if not loaders:
                raise RuntimeError(f"Fabric unterstützt Minecraft {mc} nicht.")
            pick = next((l for l in loaders if l["loader"].get("stable")), loaders[0])["loader"]["version"]
            prof = fetch_json(f"{FABRIC_META}/versions/loader/{q}/{pick}/profile/json")
            pdir = VERSIONS / prof["id"]
            pdir.mkdir(parents=True, exist_ok=True)
            (pdir / f"{prof['id']}.json").write_text(json.dumps(prof), encoding="utf-8")
            self.log(f"Fabric Loader {pick}")
            return prof["id"]
        except (OSError, RuntimeError) as e:
            local = [d for d in VERSIONS.glob(f"fabric-loader-*-{glob_escape(mc)}")
                     if (d / f"{d.name}.json").exists()]
            if not local:
                raise
            local.sort(key=lambda d: d.stat().st_mtime)
            self.log(f"Fabric-Meta nicht erreichbar ({e}) - nutze {local[-1].name}.")
            return local[-1].name

    def download_game(self, v):
        # Client-JAR
        jid = v["_jar_id"]
        c = v["downloads"]["client"]
        self.download_all([(c["url"], VERSIONS / jid / f"{jid}.jar", c.get("sha1"), c.get("size"))], "Client")

        # Bibliotheken
        cp, natives, tasks, seen = [], [], [], set()
        for lib in v["libraries"]:
            if not rules_allow(lib.get("rules")):
                continue
            parts = lib["name"].split(":")
            key = ":".join(parts[:2] + parts[3:4])
            if key in seen:
                continue
            seen.add(key)
            dl = lib.get("downloads")
            if dl and "artifact" in dl:
                a = dl["artifact"]
                tasks.append((a["url"], LIBS / a["path"], a.get("sha1"), a.get("size")))
                cp.append(LIBS / a["path"])
            elif not dl:
                base = lib.get("url", "https://libraries.minecraft.net/").rstrip("/") + "/"
                p = maven_path(lib["name"])
                tasks.append((base + p, LIBS / p, lib.get("sha1"), lib.get("size")))
                cp.append(LIBS / p)
            nat = lib.get("natives")
            if nat and OS_NAME in nat:
                cls = nat[OS_NAME].replace("${arch}", "32" if IS_32 else "64")
                a = (dl or {}).get("classifiers", {}).get(cls)
                if a:
                    tasks.append((a["url"], LIBS / a["path"], a.get("sha1"), a.get("size")))
                    natives.append((LIBS / a["path"], lib.get("extract", {}).get("exclude", ["META-INF/"])))
        self.download_all(tasks, "Bibliotheken")
        classpath = cp + [VERSIONS / jid / f"{jid}.jar"]

        # Natives (nur ältere Versionen)
        ndir = VERSIONS / v["id"] / "natives"
        ndir.mkdir(parents=True, exist_ok=True)
        for path, excl in natives:
            with zipfile.ZipFile(path) as z:
                for m in z.infolist():
                    if m.is_dir() or any(m.filename.startswith(e) for e in excl):
                        continue
                    try:
                        z.extract(m, ndir)
                    except OSError:
                        pass

        # Assets
        ai = v["assetIndex"]
        idx_path = ASSETS / "indexes" / f"{ai['id']}.json"
        if not valid(idx_path, ai.get("sha1")):
            download(ai["url"], idx_path, ai.get("sha1"))
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
        atasks = []
        for name, o in idx["objects"].items():
            h = o["hash"]
            atasks.append((f"{RESOURCES_URL}/{h[:2]}/{h}", ASSETS / "objects" / h[:2] / h, h, o["size"]))
        self.download_all(atasks, "Assets")
        game_assets = str(ASSETS)
        target = None
        if idx.get("virtual"):
            target = ASSETS / "virtual" / "legacy"
            game_assets = str(target)
        elif idx.get("map_to_resources"):
            target = self.game / "resources"
        if target:
            for name, o in idx["objects"].items():
                dst = target / name
                if not dst.exists():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ASSETS / "objects" / o["hash"][:2] / o["hash"], dst)
        return classpath, ndir, game_assets

    # -- Java
    @staticmethod
    def _runtime_platform():
        if OS_NAME == "windows":
            return "windows-arm64" if IS_ARM else ("windows-x86" if IS_32 else "windows-x64")
        if OS_NAME == "osx":
            return "mac-os-arm64" if IS_ARM else "mac-os"
        return "linux-i386" if IS_32 else "linux"

    @staticmethod
    def _java_exe(root: Path) -> Path:
        if OS_NAME == "windows":
            return root / "bin" / "java.exe"
        if OS_NAME == "osx":
            return root / "jre.bundle" / "Contents" / "Home" / "bin" / "java"
        return root / "bin" / "java"

    def get_java(self, v) -> str:
        custom = self.cfg.get("java", "").strip()
        if custom:
            return custom
        comp = v.get("javaVersion", {}).get("component", "jre-legacy")
        root = RUNTIME / comp
        mark = root / ".complete"
        exe = self._java_exe(root)
        if mark.exists() and exe.exists():
            return str(exe)
        try:
            self.log(f"Lade Java-Runtime ({comp}) ...")
            allr = fetch_json(RUNTIME_ALL_URL)
            entries = allr[self._runtime_platform()].get(comp)
            if not entries:
                raise RuntimeError("keine passende Runtime für dieses System")
            manifest = fetch_json(entries[0]["manifest"]["url"])
            tasks, links = [], []
            for rel, f in manifest["files"].items():
                dest = root / rel
                if f["type"] == "directory":
                    dest.mkdir(parents=True, exist_ok=True)
                elif f["type"] == "file":
                    raw = f["downloads"]["raw"]
                    tasks.append((raw["url"], dest, raw.get("sha1"), raw.get("size")))
                elif f["type"] == "link":
                    links.append((dest, f["target"]))
            self.download_all(tasks, "Java")
            for rel, f in manifest["files"].items():
                if f["type"] == "file" and f.get("executable") and OS_NAME != "windows":
                    os.chmod(root / rel, 0o755)
            if OS_NAME != "windows":
                for dest, target in links:
                    if not dest.exists():
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        os.symlink(target, dest)
            mark.write_text("ok")
            return str(exe)
        except Exception as e:  # noqa: BLE001
            self.log(f"Java-Download nicht möglich ({e}) - nutze 'java' aus dem PATH.")
            return "java"

    # -- Login
    def set_login_prompt(self, info):
        if self.on_login:
            self.on_login(info)

    def auth(self):
        if self.cfg["mode"] == "microsoft":
            self.log("Microsoft-Login ...")
            name, uid, token = ms_login(self.cfg, self.log, self.set_login_prompt)
            save_cfg(self.cfg)
            self.log(f"Angemeldet als {name}")
            return name, uid, token, "msa"
        name = self.cfg["name"].strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", name):
            raise RuntimeError("Spielername: 3-16 Zeichen (Buchstaben, Zahlen, _).")
        return name, offline_uuid(name), "0", "legacy"

    # -- Start
    def prepare(self):
        """Lädt/prüft alles, was zum Start nötig ist (Minecraft, Bibliotheken, Assets, Java, Fabric, DeadSky-Mod)."""
        cfg = self.cfg
        if not cfg.get("version"):
            raise RuntimeError("Bitte eine Version auswählen.")
        self.game = instance_dir(cfg["version"], cfg["fabric"])
        self.game.mkdir(parents=True, exist_ok=True)
        (self.game / "mods").mkdir(exist_ok=True)
        vid = self.install_version(cfg["version"], cfg["fabric"])
        v = load_version(vid)
        classpath, ndir, game_assets = self.download_game(v)
        java = self.get_java(v)
        if cfg["fabric"]:
            self.ensure_fabric_api()
            install_bundled_mods(cfg["version"], self.game / "mods", self.log)
        return vid, v, classpath, ndir, game_assets, java

    def launch(self):
        cfg = self.cfg
        if not cfg.get("version"):
            raise RuntimeError("Bitte eine Version auswählen.")
        name, uid, token, utype = self.auth()
        vid, v, classpath, ndir, game_assets, java = self.prepare()

        vars_ = {
            "auth_player_name": name, "version_name": vid, "game_directory": str(self.game),
            "assets_root": str(ASSETS), "assets_index_name": v["assetIndex"]["id"],
            "auth_uuid": uid, "auth_access_token": token, "clientid": "", "auth_xuid": "",
            "user_type": utype, "version_type": v.get("type", "release"),
            "natives_directory": str(ndir), "launcher_name": LAUNCHER_NAME,
            "launcher_version": LAUNCHER_VERSION, "classpath": os.pathsep.join(map(str, classpath)),
            "library_directory": str(LIBS), "classpath_separator": os.pathsep,
            "user_properties": "{}", "game_assets": game_assets, "auth_session": token,
        }
        if "arguments" in v:
            jvm = flatten_args(v["arguments"].get("jvm", []))
            game = flatten_args(v["arguments"].get("game", []))
        else:
            game = v["minecraftArguments"].split()
            jvm = ["-Djava.library.path=${natives_directory}", "-cp", "${classpath}"]
        cmd = [java, f"-Xmx{int(cfg['ram'])}M", "-Xms512M"]
        cmd += shlex.split(cfg.get("jvm_args", ""), posix=(OS_NAME != "windows"))
        cmd += [substitute(a, vars_) for a in jvm]
        cmd += self.extra_jvm
        cmd += [v["mainClass"]]
        cmd += [substitute(a, vars_) for a in game]

        self.log(f"Starte Minecraft {vid} ...")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if OS_NAME == "windows" else 0
        return subprocess.Popen(cmd, cwd=str(self.game), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, errors="replace", creationflags=flags)


# --------------------------------------------------------------------------- Web-Oberfläche
FEATURES = [
    {"title": "Replay", "tag": "Neu", "desc": "Spiele aufnehmen und später mit freier Kamera ansehen. ReplayMod oder Flashback mit einem Klick installieren, eigene Oberfläche im Launcher und im Spiel."},
    {"title": "Eigener Ladebildschirm", "tag": "Neu", "desc": "DeadSky-Ladebalken beim Start und \"DeadSky Client\" über dem Minecraft-Logo."},
    {"title": "Ingame-Menü (Rechts-Shift)", "tag": "Menü", "desc": "Alle Funktionen per Klick ein- und ausschalten, mit HUD-Editor und Freundesliste."},
    {"title": "Rainbow-Effekte", "tag": "Render", "desc": "Block-Rahmen, Oberfläche, Spielernamen und HUD-Texte in Regenbogenfarben."},
    {"title": "Frei verschiebbares HUD", "tag": "HUD", "desc": "FPS, Koordinaten, CPS, Ping, Tasten, Rüstung und Items per Maus platzieren."},
    {"title": "Rüstungs- & Item-HUD", "tag": "HUD", "desc": "Haltbarkeit deiner Rüstung, Totems, Pfeile und Anzahl des Hand-Items."},
    {"title": "Info-Anzeigen", "tag": "Info", "desc": "Uhrzeit, Sitzung, RAM, Speed, Server, Weltzeit, Licht, Block-Info, Todespunkt."},
    {"title": "Fast Place & Fast Break", "tag": "Bauen", "desc": "Ohne Wartezeit bauen, Abbauen im Kreativmodus ohne Pause (auf Servern erlaubt?)."},
    {"title": "Freunde & Einladungen", "tag": "Social", "desc": "Lade Freunde in deine Welt ein - wie LAN, aber übers Internet."},
    {"title": "Komfort", "tag": "Render", "desc": "Zoom (C), Fullbright, Auto-Sprint, kein View-Bobbing, kein Schaden-Wackeln."},
]

CONFIG_TYPES = {"mode": str, "name": str, "version": str, "snapshots": bool, "fabric": bool, "ram": int,
                "java": str, "jvm_args": str, "ms_client_id": str, "onboarded": bool, "setup_done": bool, "cf_key": str, "hub_addr": str,
                "hub_key": str, "allow_offline": bool}
SECRET_KEYS = ("ms_account", "hub_secret", "hub_id")


def find_browser():
    """Sucht einen Chromium-Browser (Edge, Chrome, Brave), um die Oberfläche als App-Fenster zu öffnen."""
    cands = []
    if OS_NAME == "windows":
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            if base:
                cands += [Path(base) / "Microsoft/Edge/Application/msedge.exe",
                          Path(base) / "Google/Chrome/Application/chrome.exe",
                          Path(base) / "BraveSoftware/Brave-Browser/Application/brave.exe"]
    elif OS_NAME == "osx":
        cands = [Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
                 Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
                 Path("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"),
                 Path("/Applications/Chromium.app/Contents/MacOS/Chromium")]
    else:
        for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
            found = shutil.which(n)
            if found:
                cands.append(Path(found))
    return next((str(c) for c in cands if c.exists()), None)


WEBVIEW2_GUID = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
WEBVIEW2_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"   # offizieller Evergreen-Bootstrapper von Microsoft


def webview2_installed():
    """Ist die WebView2-Runtime (Fensterkomponente von Windows) vorhanden?"""
    if OS_NAME != "windows":
        return True
    try:
        import winreg
        for hive, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients"),
                           (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients"),
                           (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\EdgeUpdate\Clients")):
            try:
                with winreg.OpenKey(hive, path + "\\" + WEBVIEW2_GUID) as k:
                    version = winreg.QueryValueEx(k, "pv")[0]
                    if version and version != "0.0.0.0":
                        return True
            except OSError:
                continue
    except Exception:  # noqa: BLE001
        return True    # nicht prüfbar -> einfach versuchen
    return False


def install_webview2():
    """Lädt die WebView2-Runtime und installiert sie; zeigt dabei einen Fortschrittsbalken. True bei Erfolg."""
    state = {"text": "Wird heruntergeladen ...", "pct": 0.0, "done": False, "ok": False}

    def work():
        try:
            target = Path(tempfile.gettempdir()) / "deadsky-webview2-setup.exe"
            with urllib.request.urlopen(WEBVIEW2_URL, timeout=30) as r, open(target, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        state["pct"] = min(60.0, got * 60.0 / total)
            state["text"], state["pct"] = "Wird installiert (bitte Windows-Rückfrage bestätigen) ...", 60.0
            subprocess.run(["powershell", "-NoProfile", "-Command",
                            f"Start-Process -FilePath '{target}' -ArgumentList '/silent','/install' -Verb RunAs -Wait"],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=900,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            state["ok"] = webview2_installed()
            try:
                target.unlink()
            except OSError:
                pass
        except Exception:  # noqa: BLE001
            state["ok"] = False
        state["pct"], state["done"] = 100.0, True

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    try:
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
        root.title(LAUNCHER_NAME)
        root.geometry("420x130")
        root.resizable(False, False)
        root.configure(bg="#0b0820")
        tk.Label(root, text=f"{LAUNCHER_NAME}: einmalige Einrichtung", bg="#0b0820", fg="#ffffff",
                 font=("Segoe UI", 11, "bold")).pack(pady=(16, 2))
        label = tk.Label(root, text="", bg="#0b0820", fg="#b9b4e6", font=("Segoe UI", 9))
        label.pack()
        bar = ttk.Progressbar(root, length=360, maximum=100)
        bar.pack(pady=14)

        def tick():
            label.config(text=state["text"])
            bar["value"] = state["pct"]
            if state["done"]:
                root.destroy()
            else:
                root.after(150, tick)

        tick()
        root.mainloop()
    except Exception:  # noqa: BLE001
        pass
    thread.join(timeout=900)
    return state["ok"]


NATIVE_ERROR = ""
FROZEN = bool(getattr(sys, "frozen", False))   # True in der fertigen Programmdatei (.exe)


def native_window(url):
    """Eigenes App-Fenster über pywebview (Edge WebView2 / WebKit). Blockiert, bis das Fenster geschlossen wird.

    Gibt False zurück, wenn pywebview fehlt oder nicht starten kann (dann wird der Browser-Weg genutzt).
    """
    global NATIVE_ERROR
    if os.environ.get("DEADSKY_BROWSER") == "1":
        NATIVE_ERROR = "DEADSKY_BROWSER=1 gesetzt."
        return False
    try:
        import webview  # pywebview
        if not webview2_installed():
            install_webview2()
            if not webview2_installed():
                NATIVE_ERROR = ("Die Windows-Komponente WebView2 fehlt und konnte nicht installiert werden "
                                "(Windows-Rückfrage abgelehnt oder keine Internetverbindung?).")
                return False
        webview.create_window(LAUNCHER_NAME, url, width=1200, height=760, min_size=(960, 620),
                              background_color="#0b0820")
        store = ROOT / "webview"
        store.mkdir(parents=True, exist_ok=True)
        webview.start(storage_path=str(store))
        return True
    except Exception:  # noqa: BLE001
        import traceback
        NATIVE_ERROR = traceback.format_exc()
        return False


def open_window(url):
    """Öffnet die Oberfläche als eigenes App-Fenster (Edge/Chrome/Brave ohne Adressleiste)."""
    exe = find_browser()
    if exe:
        prof = ROOT / "webprofile"
        cache = Path(tempfile.gettempdir()) / "deadsky-webcache"
        for d in (prof, cache):
            try:
                d.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass
        args = [exe, f"--app={url}", f"--user-data-dir={prof}", f"--disk-cache-dir={cache}",
                "--window-size=1200,760", "--no-first-run", "--no-default-browser-check",
                "--disable-features=Translate", "--disable-extensions"]
        try:
            proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(2.5)
            # Läuft der Browser nach kurzer Zeit nicht mehr (Fehler), wird der Standardbrowser genommen.
            if proc.poll() is None or proc.returncode == 0:
                return True
        except OSError:
            pass
    webbrowser.open(url)
    return False


# ---- Replay (bestehende Replay-Mods von Modrinth, mit eigener Oberfläche im Launcher) ----
REPLAY_BACKENDS = [("replaymod", "ReplayMod"), ("flashback", "Flashback")]


def replay_dirs(mc):
    inst = instance_dir(mc, True)
    return [inst / "replay_recordings", inst / "flashback" / "replays"]


def replay_installed(mods: Path):
    """Welche Replay-Mods liegen im Mods-Ordner? (Liste der Slugs)"""
    found = []
    for slug, _title in REPLAY_BACKENDS:
        meta = meta_load(mods)
        if is_installed(mods, meta, "modrinth", slug) or (
                mods.is_dir() and any(p.name.lower().startswith(slug) for p in mods.glob("*.jar"))):
            found.append(slug)
    return found


def replay_recordings(mc):
    out = []
    for d in replay_dirs(mc):
        if d.is_dir():
            for p in d.iterdir():
                if p.is_file() and p.suffix.lower() in (".mcpr", ".zip"):
                    st = p.stat()
                    out.append({"name": p.name, "dir": d.name, "size": st.st_size, "time": int(st.st_mtime)})
    return sorted(out, key=lambda r: -r["time"])


def open_folder(path: Path):
    path.mkdir(parents=True, exist_ok=True)
    if OS_NAME == "windows":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["open" if OS_NAME == "osx" else "xdg-open", str(path)])


class LauncherApp:
    """Zustand des Launchers; wird von der Weboberfläche und von der Mod (Freunde) bedient."""

    def __init__(self):
        self.cfg = load_cfg()
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.RLock()
        self.logs = collections.deque(maxlen=4000)
        self.login = None          # {'url','code'} solange auf die Microsoft-Anmeldung gewartet wird
        self.login_busy = False
        self.login_error = ""
        self.login_cancel = False
        self.log_n = 0
        self.progress = {"label": "", "done": 0, "total": 0}
        self.phase = "idle"          # idle | preparing | running
        self.proc = None
        self.error = ""
        self.manifest, self.manifest_time = None, 0.0
        self.last_ping = time.time() + 60   # Schonfrist, bis das Fenster offen ist
        self.port = 0
        self.httpd = None
        self.hub = hub_client.HubClient(lambda: self.cfg, self._cfg_update, self.log)

    # ------------------------------------------------------------------ Grundlagen
    def _cfg_update(self, upd):
        with self.lock:
            self.cfg.update(upd)
            save_cfg(self.cfg)

    def log(self, msg):
        with self.lock:
            self.log_n += 1
            self.logs.append((self.log_n, str(msg)))

    def _progress(self, done, total, label):
        self.progress = {"label": label, "done": done, "total": total}

    def public_cfg(self):
        return {k: v for k, v in self.cfg.items() if k not in SECRET_KEYS}

    def start_server(self):
        app = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype="application/json"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self._route("GET")

            def do_POST(self):
                self._route("POST")

            def _route(self, method):
                u = urllib.parse.urlparse(self.path)
                q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
                if self.headers.get("Host", "").split(":")[0] not in ("127.0.0.1", "localhost"):
                    return self._send(403, b"{}")
                if u.path == "/" and method == "GET":
                    if not hmac.compare_digest(q.get("t", ""), app.token):
                        return self._send(403, b"Zugriff verweigert")
                    try:
                        html = (UI_DIR / "index.html").read_text(encoding="utf-8")
                    except OSError:
                        return self._send(500, "ui/index.html fehlt".encode())
                    return self._send(200, html.replace("__TOKEN__", app.token).encode("utf-8"),
                                      "text/html; charset=utf-8")
                if not u.path.startswith("/api/"):
                    return self._send(404, b"{}")
                if not hmac.compare_digest(self.headers.get("X-Token", ""), app.token):
                    return self._send(403, b'{"ok":false,"error":"token"}')
                body = {}
                if method == "POST":
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > (1 << 20):
                        return self._send(413, b"{}")
                    raw = self.rfile.read(n) if n else b""
                    try:
                        body = json.loads(raw) if raw else {}
                    except ValueError:
                        return self._send(400, b'{"ok":false,"error":"json"}')
                try:
                    res = app.api(method, u.path[5:], q, body)
                except Exception as e:  # noqa: BLE001
                    res = {"ok": False, "error": str(e) or e.__class__.__name__}
                self._send(200, json.dumps(res).encode("utf-8"))

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

        self.httpd = Server(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    # ------------------------------------------------------------------ API
    def api(self, method, route, q, body):
        if route == "ping":
            self.last_ping = time.time()
            return {"ok": True}
        if route == "state":
            return self.state(int(q.get("since", 0) or 0))
        if route == "versions":
            return self.versions(q.get("snapshots") == "1")
        if route == "config":
            return self.set_config(body) if method == "POST" else {"ok": True, "cfg": self.public_cfg()}
        if route == "login":
            return self.start_login()
        if route == "login_cancel":
            return self.cancel_login()
        if route == "logout":
            return self.logout()
        if route == "play":
            return self.play()
        if route.startswith("replay/"):
            return self.replay_api(route[7:], q, body)
        if route == "prepare":
            return self.prepare_only()
        if route == "stop":
            return self.stop_game()
        if route == "open/instance":
            open_folder(instance_dir(self.cfg.get("version") or DEFAULT_VERSION, bool(self.cfg.get("fabric"))))
            return {"ok": True}
        if route == "open/mods":
            open_folder(self.mods_dir(self.cfg.get("version") or DEFAULT_VERSION))
            return {"ok": True}
        if route.startswith("mods/"):
            return self.mods_api(route[5:], q, body)
        if route == "friends":
            return {"ok": True, **self.hub.snapshot()}
        if route.startswith("friends/"):
            return self.friends_api(route[8:], body)
        if route == "quit":
            threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()
            return {"ok": True}
        return {"ok": False, "error": "Unbekannte Funktion."}

    def set_login_prompt(self, info):
        self.login = info

    def start_login(self):
        """Meldet das Microsoft-Konto sofort an (Gerätecode-Fenster in der Oberfläche)."""
        with self.lock:
            if self.login_busy:
                return {"ok": True}
            self.login_busy, self.login_error, self.login_cancel = True, "", False

        def work():
            try:
                self.log("Microsoft-Login ...")
                name, _uid, _tok = ms_login(self.cfg, self.log, self.set_login_prompt, lambda: self.login_cancel)
                with self.lock:
                    self.cfg["onboarded"] = True
                    save_cfg(self.cfg)
                self.log(f"Angemeldet als {name}")
            except Exception as e:  # noqa: BLE001
                if not self.login_cancel:
                    self.login_error = str(e)
                    self.log(f"Microsoft-Login fehlgeschlagen: {e}")
            finally:
                self.login, self.login_busy = None, False

        threading.Thread(target=work, daemon=True).start()
        return {"ok": True}

    def cancel_login(self):
        """Anmeldung abbrechen und offline weiterspielen (merkt sich, dass die Ersteinrichtung erledigt ist)."""
        self.login_cancel = True
        self.login = None
        with self.lock:
            self.cfg["mode"], self.cfg["onboarded"] = "offline", True
            save_cfg(self.cfg)
        return {"ok": True, "cfg": self.public_cfg()}

    def logout(self):
        with self.lock:
            self.cfg.pop("ms_account", None)
            save_cfg(self.cfg)
        return {"ok": True}

    def state(self, since):
        with self.lock:
            logs = [[n, t] for n, t in self.logs if n > since]
            return {"ok": True, "phase": self.phase, "progress": self.progress, "error": self.error,
                    "log_n": self.log_n, "logs": logs, "cfg": self.public_cfg(), "hub": self.hub.snapshot(),
                    "bundled": sorted(bundled_versions()), "features": FEATURES, "version": LAUNCHER_VERSION,
                    "os": OS_NAME, "default_version": DEFAULT_VERSION,
                    "login": self.login, "login_busy": self.login_busy, "login_error": self.login_error,
                    "ms_builtin": bool(ms_builtin_id()), "ms_name": (self.cfg.get("ms_account") or {}).get("name", "")}

    def manifest_cached(self):
        if self.manifest and time.time() - self.manifest_time < 600:
            return self.manifest
        try:
            self.manifest, self.manifest_time = fetch_json(MANIFEST_URL), time.time()
        except Exception:  # noqa: BLE001
            pass
        return self.manifest

    def versions(self, snapshots):
        m = self.manifest_cached()
        if m:
            kinds = {"release"} | ({"snapshot"} if snapshots else set())
            return {"ok": True, "offline": False, "latest": m["latest"]["release"],
                    "versions": [v["id"] for v in m["versions"] if v["type"] in kinds]}
        local = sorted((d.name for d in VERSIONS.glob("*")
                        if (d / f"{d.name}.json").exists() and not d.name.startswith("fabric-loader")), reverse=True)
        return {"ok": True, "offline": True, "latest": local[0] if local else "", "versions": local}

    def set_config(self, body):
        changed = set()
        for k, v in body.items():
            typ = CONFIG_TYPES.get(k)
            if typ is None:
                continue
            if typ is int:
                v = max(1024, min(65536, int(v)))
            elif typ is bool:
                v = None if (k == "allow_offline" and v is None) else bool(v)
            else:
                v = str(v).strip()
            if k == "mode" and v not in ("offline", "microsoft"):
                continue
            if self.cfg.get(k) != v:
                changed.add(k)
            self.cfg[k] = v
        with self.lock:
            save_cfg(self.cfg)
        if changed & {"hub_addr", "hub_key", "name"}:
            if self.cfg.get("hub_addr"):
                self.hub.start()
            self.hub.reload()
        return {"ok": True, "cfg": self.public_cfg()}

    # ------------------------------------------------------------------ Spiel
    def play(self):
        with self.lock:
            if self.phase != "idle":
                return {"ok": False, "error": "Das Spiel startet oder läuft bereits."}
            self.phase, self.error = "preparing", ""
            self.progress = {"label": "Vorbereitung", "done": 0, "total": 0}
        threading.Thread(target=self._run_game, daemon=True).start()
        return {"ok": True}

    def _run_game(self):
        try:
            cfg = dict(self.cfg)
            allow = cfg.get("allow_offline")
            allow = (cfg.get("mode") == "offline") if allow is None else bool(allow)
            extra = [f"-Ddeadsky.api=http://127.0.0.1:{self.port}", f"-Ddeadsky.token={self.token}",
                     f"-Ddeadsky.offline={'true' if allow else 'false'}"]
            core = Core(cfg, self.log, self._progress, extra_jvm=extra)
            core.on_login = self.set_login_prompt
            proc = core.launch()
            self.proc = proc
            self.phase = "running"
            self.progress = {"label": "Spiel läuft", "done": 1, "total": 1}
            for line in proc.stdout:
                self.log(line.rstrip())
            self.log(f"Minecraft beendet (Exit-Code {proc.wait()}).")
        except Exception as e:  # noqa: BLE001
            self.error = str(e) or e.__class__.__name__
            self.log(f"FEHLER: {self.error}")
        finally:
            with self.lock:
                save_cfg(self.cfg)
            self.proc, self.phase = None, "idle"
            self.progress = {"label": "", "done": 0, "total": 0}
            try:
                self.hub.unhost()
                self.hub.leave()
            except Exception:  # noqa: BLE001
                pass

    def prepare_only(self):
        """Ersteinrichtung: Standardversion samt Java, Fabric und Mod herunterladen, ohne das Spiel zu starten."""
        with self.lock:
            if self.phase != "idle":
                return {"ok": True}
            self.phase, self.error = "preparing", ""
            self.progress = {"label": "Ersteinrichtung", "done": 0, "total": 0}
            if not self.cfg.get("version"):
                self.cfg["version"] = DEFAULT_VERSION
        threading.Thread(target=self._run_prepare, daemon=True).start()
        return {"ok": True}

    def _run_prepare(self):
        try:
            self.log("Ersteinrichtung: Minecraft, Java und DeadSky-Mod werden installiert ...")
            Core(dict(self.cfg), self.log, self._progress).prepare()
            with self.lock:
                self.cfg["setup_done"] = True
                save_cfg(self.cfg)
            self.log("Ersteinrichtung abgeschlossen. Du kannst jetzt spielen.")
        except Exception as e:  # noqa: BLE001
            self.error = str(e) or e.__class__.__name__
            self.log(f"Ersteinrichtung nicht abgeschlossen: {self.error} (wird beim ersten Spielstart nachgeholt)")
        finally:
            self.phase = "idle"
            self.progress = {"label": "", "done": 0, "total": 0}

    def replay_api(self, what, q, body):
        mc = (body.get("mc") or q.get("mc") or self.cfg.get("version") or "").strip() or DEFAULT_VERSION
        mods = self.mods_dir(mc)
        if what == "status":
            have = replay_installed(mods)
            return {"ok": True, "mc": mc, "backends": [{"slug": s_, "title": t, "installed": s_ in have} for s_, t in REPLAY_BACKENDS],
                    "recordings": replay_recordings(mc)}
        if what == "install":
            want = str(body.get("slug") or "")
            order = [b for b in REPLAY_BACKENDS if not want or b[0] == want] or REPLAY_BACKENDS
            errors = []
            for slug, title in order:
                try:
                    install_mod({"source": "modrinth", "id": slug, "title": title}, mc, mods, "", self.log)
                    return {"ok": True, "title": title}
                except Exception as e:  # noqa: BLE001
                    errors.append(f"{title}: {e}")
            return {"ok": False, "error": "Kein Replay-Mod für Minecraft " + mc + " gefunden. " + " | ".join(errors)}
        if what == "folder":
            dirs = replay_dirs(mc)
            open_folder(next((d for d in dirs if d.is_dir()), dirs[0]))
            return {"ok": True}
        if what == "delete":
            name = os.path.basename(str(body.get("name", "")))
            for d in replay_dirs(mc):
                target = d / name
                if name and target.is_file() and target.suffix.lower() in (".mcpr", ".zip"):
                    target.unlink()
                    return {"ok": True}
            return {"ok": False, "error": "Aufnahme nicht gefunden."}
        return {"ok": False, "error": "Unbekannt."}

    def stop_game(self):
        proc = self.proc
        if proc and proc.poll() is None:
            proc.terminate()
            return {"ok": True}
        return {"ok": False, "error": "Das Spiel läuft nicht."}

    # ------------------------------------------------------------------ Mods
    @staticmethod
    def mods_dir(mc):
        return instance_dir(mc, True) / "mods"

    def mods_api(self, what, q, body):
        mc = (body.get("mc") or q.get("mc") or self.cfg.get("version") or "").strip()
        if not mc:
            return {"ok": False, "error": "Bitte zuerst eine Version wählen."}
        if what == "search":
            source, query = q.get("source", "modrinth"), q.get("q", "").strip()
            if source == "modrinth":
                hits = mr_search(query, mc)
            else:
                hits = cf_search(query, mc, self.cfg.get("cf_key", ""))
            mods = self.mods_dir(mc)
            meta = meta_load(mods)
            for h in hits:
                h["installed"] = is_installed(mods, meta, h.get("source", source), h.get("id"))
            return {"ok": True, "hits": hits}
        if what == "install":
            hit = {k: body.get(k) for k in ("source", "id", "title", "page", "desc", "author")}
            if hit["source"] not in ("modrinth", "curseforge") or hit["id"] in (None, ""):
                return {"ok": False, "error": "Ungültige Mod."}
            try:
                install_mod(hit, mc, self.mods_dir(mc), self.cfg.get("cf_key", ""), self.log)
            except ManualDownload as e:
                return {"ok": False, "error": str(e), "page": e.page}
            return {"ok": True}
        if what == "installed":
            items = [{"file": f, "title": t, "source": s_} for f, t, s_ in list_installed(self.mods_dir(mc))]
            return {"ok": True, "mods": items, "mc": mc}
        if what == "remove":
            remove_mod(self.mods_dir(mc), str(body.get("file", "")))
            return {"ok": True}
        return {"ok": False, "error": "Unbekannt."}

    # ------------------------------------------------------------------ Freunde
    def friends_api(self, what, body):
        h = self.hub
        if what == "add":
            return h.add(str(body.get("code", "")))
        if what in ("accept", "decline", "cancel", "remove"):
            return getattr(h, what)(str(body.get("id", "")))
        if what == "dismiss":
            return h.dismiss(str(body.get("iid", "")))
        if what == "invite":
            port = int(body.get("port") or 0)
            if not 1 <= port <= 65535:
                return {"ok": False, "error": "Die Welt ist nicht für LAN geöffnet."}
            return h.invite(str(body.get("friend", "")), str(body.get("world") or "Welt")[:40], port)
        if what == "unhost":
            return h.unhost()
        if what == "join":
            return h.join(str(body.get("iid", "")))
        if what == "leave":
            h.leave()
            return {"ok": True}
        return {"ok": False, "error": "Unbekannt."}

    # ------------------------------------------------------------------ Lebensdauer
    def idle_expired(self):
        busy = self.phase != "idle" or self.hub.room or self.hub.joined
        return (not busy) and time.time() - self.last_ping > 25


def existing_instance():
    """Läuft schon ein Launcher? Dann dessen Fenster nochmal öffnen statt einen zweiten zu starten."""
    try:
        info = json.loads((ROOT / "instance.json").read_text(encoding="utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/ping", headers={"X-Token": info["token"]})
        with urllib.request.urlopen(req, timeout=1.5) as r:
            if json.loads(r.read()).get("ok"):
                return info
    except Exception:  # noqa: BLE001
        pass
    return None


def choose_install_dir():
    """Erster Start: Der Spieler wählt Laufwerk/Ordner für alle Daten (Minecraft, Java, Mods). Gibt Path oder None zurück."""
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except Exception:  # noqa: BLE001
        return None
    drives = []
    if OS_NAME == "windows":
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            root_path = f"{letter}:\\"
            if os.path.exists(root_path):
                try:
                    free = shutil.disk_usage(root_path).free / 1e9
                    drives.append((root_path, f"{letter}:   ({free:.0f} GB frei)"))
                except OSError:
                    pass
    default = default_data_dir()
    if drives:
        default = Path(drives[0][0]) / "DeadSky"
        for d, _ in drives:
            if d.upper().startswith("C"):
                default = default_data_dir()
    result = {"path": None, "shortcut": True}
    win = tk.Tk()
    win.title(LAUNCHER_NAME + " - Installation")
    win.geometry("520x330")
    win.resizable(False, False)
    win.configure(bg="#0b0820")
    bg, fg, sub = "#0b0820", "#ffffff", "#b9b4e6"
    tk.Label(win, text=f"Willkommen bei {LAUNCHER_NAME}", bg=bg, fg=fg, font=("Segoe UI", 14, "bold")).pack(pady=(18, 2))
    tk.Label(win, text="Wo sollen Minecraft, Java und deine Mods gespeichert werden?\nPlanen: ca. 2-4 GB freier Platz.",
             bg=bg, fg=sub, font=("Segoe UI", 9), justify="center").pack()
    var = tk.StringVar(value=str(default))
    row = tk.Frame(win, bg=bg)
    row.pack(pady=(16, 4))
    if drives:
        combo = ttk.Combobox(row, state="readonly", width=18, values=[label for _, label in drives])
        combo.pack(side="left", padx=(0, 8))

        def pick_drive(_e=None):
            idx = combo.current()
            if idx >= 0:
                var.set(str(Path(drives[idx][0]) / "DeadSky"))
        combo.bind("<<ComboboxSelected>>", pick_drive)
    tk.Entry(win, textvariable=var, width=58).pack(pady=2)

    def browse():
        folder = filedialog.askdirectory(title="Ordner wählen")
        if folder:
            p = Path(folder)
            var.set(str(p if p.name.lower() == "deadsky" else p / "DeadSky"))
    ttk.Button(win, text="Ordner suchen ...", command=browse).pack(pady=6)
    short = tk.BooleanVar(value=True)
    if FROZEN and OS_NAME == "windows":
        tk.Checkbutton(win, text="Verknüpfung auf dem Desktop erstellen", variable=short, bg=bg, fg=sub,
                       selectcolor=bg, activebackground=bg, activeforeground=fg).pack()
    note = tk.Label(win, text="", bg=bg, fg="#ff8f8f", font=("Segoe UI", 9))
    note.pack()

    def accept():
        target = Path(var.get().strip())
        try:
            target.mkdir(parents=True, exist_ok=True)
            probe = target / ".schreibtest"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            free = shutil.disk_usage(target).free / 1e9
        except OSError as e:
            note.config(text=f"Hier kann nicht gespeichert werden: {e.strerror or e}")
            return
        if free < 2 and not messagebox.askyesno(LAUNCHER_NAME, f"Nur {free:.1f} GB frei. Trotzdem hier installieren?"):
            return
        result["path"], result["shortcut"] = target, bool(short.get())
        win.destroy()
    ttk.Button(win, text="Installieren", command=accept).pack(pady=8)
    win.protocol("WM_DELETE_WINDOW", win.destroy)
    win.mainloop()
    return (result["path"], result["shortcut"]) if result["path"] else None


def install_self(target: Path, shortcut: bool):
    """Kopiert die Programmdatei in den Installationsordner und legt auf Wunsch eine Desktop-Verknüpfung an."""
    if not FROZEN:
        return
    try:
        exe = Path(sys.executable)
        dest = target / exe.name
        if exe.resolve() != dest.resolve():
            shutil.copy2(exe, dest)
        if shortcut and OS_NAME == "windows":
            ps = ("$d=[Environment]::GetFolderPath('Desktop');"
                  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut(\"$d\\DeadSky Client.lnk\");"
                  f"$s.TargetPath='{dest}';$s.WorkingDirectory='{target}';$s.Save()")
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60,
                           stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        pass


def first_run_setup(force=False):
    """Fragt beim ersten Start nach dem Installationsordner und merkt ihn sich."""
    if not force and (pointer_file().exists() or (default_data_dir() / "launcher_config.json").exists()):
        return
    picked = choose_install_dir()
    if picked is None:
        if force:
            return
        chosen, shortcut = default_data_dir(), False   # Fenster geschlossen oder tkinter fehlt: Standardordner
    else:
        chosen, shortcut = picked
    try:
        pointer_file().parent.mkdir(parents=True, exist_ok=True)
        pointer_file().write_text(str(chosen), encoding="utf-8")
    except OSError:
        return
    set_root(chosen)


def selftest():
    """Prüft für die Build-Pipeline, dass alle Teile in der Programmdatei stecken. Ergebnis in %TEMP%/deadsky-selftest.txt."""
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            lines.append(f"OK     {name}: {fn() or ''}")
        except Exception as e:  # noqa: BLE001
            ok = False
            lines.append(f"FEHLER {name}: {e!r}")

    def need(path):
        if not path.exists():
            raise FileNotFoundError(path)
        return str(path)

    check("ui/index.html", lambda: need(UI_DIR / "index.html"))
    check("pywebview", lambda: __import__("webview").__name__)
    if OS_NAME == "windows":
        check("pythonnet (clr)", lambda: __import__("clr").__name__)
    check("hub_client", lambda: __import__("hub_client").__name__)
    jars = sorted(p.name for p in BUNDLED_MODS.glob("*.jar"))
    lines.append("OK     bundled_mods: " + (", ".join(jars) if jars else "KEINE Mod-Jar eingebaut (nur Hinweis)"))
    check("ms_client_id", lambda: "vorhanden" if ms_builtin_id() else "nicht eingebaut (nur Hinweis)")
    out = Path(tempfile.gettempdir()) / "deadsky-selftest.txt"
    out.write_text("\n".join(lines) + f"\nERGEBNIS: {'OK' if ok else 'FEHLER'}\n", encoding="utf-8")
    return 0 if ok else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--selftest" in argv:
        sys.exit(selftest())
    if "--no-window" not in argv and not existing_instance():
        first_run_setup(force="--setup" in argv)
    ROOT.mkdir(parents=True, exist_ok=True)
    info = existing_instance()
    if info:
        if FROZEN:
            _message(f"{LAUNCHER_NAME} läuft bereits.", error=False)
        else:
            open_window(f"http://127.0.0.1:{info['port']}/?t={info['token']}")
        return
    app = LauncherApp()
    app.start_server()
    (ROOT / "instance.json").write_text(json.dumps({"port": app.port, "token": app.token}), encoding="utf-8")
    if app.cfg.get("hub_addr"):
        app.hub.start()
    url = f"http://127.0.0.1:{app.port}/?t={app.token}"
    if "--no-window" in argv:
        if sys.stdout:
            print(url, flush=True)
    else:
        if native_window(url):
            app.last_ping = 0   # Fenster wurde geschlossen -> beenden, sobald nichts mehr läuft
        elif FROZEN:
            # Fertige Programmdatei: nie den Browser benutzen, sondern den Grund anzeigen.
            app.hub.stop()
            try:
                (ROOT / "instance.json").unlink()
            except OSError:
                pass
            _crash("Das Programmfenster konnte nicht geöffnet werden:\n" + NATIVE_ERROR)
            os._exit(1)
        else:
            open_window(url)
    try:
        while not app.idle_expired():
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        app.hub.stop()
        try:
            (ROOT / "instance.json").unlink()
        except OSError:
            pass


def _message(text, error=True):
    if OS_NAME == "windows":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, LAUNCHER_NAME, 0x10 if error else 0x40)
            return
        except Exception:  # noqa: BLE001
            pass
    if sys.stderr:
        print(text, file=sys.stderr)


def _crash(exc_text):
    """Fehler sichtbar machen (ohne Konsole würde ein Absturz sonst unbemerkt bleiben)."""
    try:
        ROOT.mkdir(parents=True, exist_ok=True)
        (ROOT / "launcher-fehler.log").write_text(exc_text, encoding="utf-8")
    except OSError:
        pass
    msg = "DeadSky Client konnte nicht starten:\n\n" + exc_text[-900:] + f"\n\n(Log: {ROOT / 'launcher-fehler.log'})"
    if OS_NAME == "windows":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, msg, "DeadSky Client", 0x10)
            return
        except Exception:  # noqa: BLE001
            pass
    if sys.stderr:
        print(msg, file=sys.stderr)


if __name__ == "__main__":
    try:
        if sys.version_info < (3, 9):
            raise RuntimeError("Python 3.9 oder neuer wird benötigt (installiert: %s)." % sys.version.split()[0])
        main()
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001
        import traceback
        _crash(traceback.format_exc())
        sys.exit(1)
