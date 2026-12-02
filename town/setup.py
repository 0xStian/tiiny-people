"""Getting a Tiiny ready for a town: finding it on the network, telling a locked one from a logged-out one, logging
in, unlocking, and seeing whether it has the models a town needs.

Where the Tiiny is and the key to it are kept where Tiiny's own tool keeps them (~/.local/tiiny/config.json), so
that tool and Tiiny People share one login. The device's password is never kept, here or anywhere: it goes to the
Tiiny's account service once, which answers with the key.

The key is the Tiiny's at the address it was given by. Choosing another address here never sends it there: whatever
answers at an address somebody typed or found on the network gets no key it did not give out itself.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import tempfile
import threading
import time

from . import scheduler
from .tiiny import Unavailable

AUTH = "auth.api.tiiny.local"          # the Tiiny's account service, told apart by this name
DISCOVERY_PORT = 39217
TOKEN = b"GADGET_DISCOVER_V1"
TRIES = 2                              # passwords Tiiny People lets the Tiiny refuse before it stops asking: the Tiiny locks after three
WANT = {"decision": "PelaAI/KnowLine-4B-Gen5.5", "chat": "Qwen/Qwen3-8B", "embedding": "Qwen/Qwen3-Embedding-0.6B",      # what to get when a job has no model:
        "voice": "Supertone/supertonic-3"}                                                                              # the ones Tiiny People was built with
JOBS = ("decision", "chat", "embedding", "voice")       # the last is one a town can do without


class Refused(Exception):
    """Something couldn't be done; str() says why, in words for the page."""


# -- the config file both programs share ------------------------------------------------------------------------------
def read_config(path: str) -> dict:
    try:
        with open(path, encoding="utf-8-sig") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def write_config(path: str, change) -> dict:
    """Change the config with `change(cfg)` and write it so that nobody ever reads half a file; only its owner may
    read it (it holds the key). Whatever else is in it stays."""
    cfg = read_config(path)
    change(cfg)
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".config.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
            f.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    return cfg


# -- finding it -------------------------------------------------------------------------------------------------------------
def home_hosts() -> list:
    """Every other address in this computer's /24 on its home network. Some answers to a call to everyone never
    come back (a firewall drops them, some Wi-Fi filters them), but an answer to a message sent to one address does.
    Private networks only: on a public network nobody's neighbours are asked."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))        # picks the way out to the network; nothing is sent
            me = s.getsockname()[0]
        finally:
            s.close()
        ip = ipaddress.ip_address(me)
    except (OSError, ValueError):
        return []
    if not ip.is_private or ip.is_loopback or ip.is_link_local:
        return []
    return [str(h) for h in ipaddress.ip_network(f"{me}/24", strict=False).hosts() if str(h) != me]


def discover(wait: float = 2.0, port: int = DISCOVERY_PORT, targets=None) -> list:
    """The Tiinys that answer on this network, the way Tiiny's own tool finds them: [{"name", "address", "serial"}].
    `targets`: the addresses to ask instead of everyone (for tests)."""
    found = {}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    except OSError:
        return []
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(0.25)
        ask = list(targets) if targets is not None else ["255.255.255.255", "255.255.255.255"] + home_hosts()
        for t in ask:
            try:
                s.sendto(TOKEN, (t, port))
            except OSError:
                pass
        end = time.time() + wait
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(65535)
            except socket.timeout:
                continue
            except (ConnectionRefusedError, ConnectionResetError):      # a "nobody here" from one of the addresses
                continue
            except OSError:
                break
            try:
                info = json.loads(data.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(info, dict):
                key = str(info.get("device_id") or info.get("serial_number") or ip)
                found.setdefault(key, {"name": str(info.get("device_name") or info.get("hostname") or "Tiiny")[:60], "address": ip, "serial": str(info.get("serial_number") or "")[:40]})
    finally:
        s.close()
    return sorted(found.values(), key=lambda d: (d["name"], d["address"]))


def clean_address(text) -> str:
    """An address someone typed, if it can be one: a name or numbers, with a port if they gave one."""
    addr = str(text or "").strip().lower()
    addr = re.sub(r"^https?://", "", addr).strip("/")
    return addr if re.fullmatch(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:\d{1,5})?", addr) else ""


class Setup:
    def __init__(self, device, prefs: dict = None, save=None):
        self.device = device
        self.refused = {}              # address -> passwords the Tiiny refused in this run
        self.prefs = prefs if prefs is not None else {}        # what this computer prefers: {"models": {job: model}}; whoever made this keeps it (`save`)
        self.save = save or (lambda: None)
        self.fetching = {}             # model -> {"state": "fetching" | "done" | "failed", "progress": percent, "why"}: downloads started here
        self.keys = {}                 # address -> the key its Tiiny gave: for this run, so that going back to an address needs no password again
        self.lock = threading.Lock()

    def _config(self) -> tuple:
        cfg = read_config(self.device.config)
        acct = cfg.get("account") if isinstance(cfg.get("account"), dict) else {}
        return str(cfg.get("deviceAddress") or ""), str(acct.get("authKey") or "")

    def _connect(self, key: str):
        return self.device.call("POST", "/api/v1/connect", {"auth_key": key} if key else {}, timeout=6, host=AUTH)

    def status(self) -> dict:
        """Where things stand, in one word and one sentence: "unset" (no Tiiny chosen), "off" (nothing answers),
        "new" (never set up), "login" (it doesn't know this computer), "locked" (restarted: its data is locked),
        "ok". Never raises."""
        addr, key = self._config()
        out = {"state": "unset", "address": addr, "has_key": bool(key), "name": "", "why": "No Tiiny has been chosen yet.", "tries_left": TRIES - self.refused.get(addr, 0)}
        if not addr:
            return out
        try:
            status, data = self._connect(key)
        except Unavailable:
            return dict(out, state="off", why=f"Nothing answers at {addr}. Is the Tiiny switched on, and on this network?")
        if status >= 500 or not isinstance(data, dict):
            return dict(out, state="off", why="The Tiiny is still starting.")
        user = data.get("user_info") if isinstance(data.get("user_info"), dict) else {}
        out["name"] = str(user.get("device_name") or "")[:60]
        said = str(data.get("status") or "")
        if "activ" in said.lower():
            return dict(out, state="new", why="This Tiiny hasn't been set up yet. Do that first, with Tiiny's own app or tool.")
        if said != "ok":
            was = next((a for a in self.keys if a and a != clean_address(addr)), "")
            return dict(out, state="login", why="The Tiiny doesn't accept the key this computer has. Log in again with the Tiiny's password." if key
                        else f"The key this computer has is for the Tiiny at {was}, and is not sent to another address. Log in here with the Tiiny's password." if was
                        else "The Tiiny doesn't know this computer yet. Log in with the Tiiny's password.")
        if data.get("data_state") == "locked":
            return dict(out, state="locked", why="The Tiiny was restarted and keeps its data locked until someone unlocks it.")
        return dict(out, state="ok", why="The Tiiny is ready.")

    def use(self, address: str) -> dict:
        """Choose the Tiiny at this address. Tiiny's own tool on this computer talks to the same one from now on.
        A key this computer has belongs to the Tiiny at the address it had: with another address it leaves the
        config (and is kept for this run, should the old address be chosen again), so it is never sent to whatever
        answers at the new one. That Tiiny is logged in to with its password."""
        addr = clean_address(address)
        if not addr:
            raise Refused("That doesn't look like an address. A Tiiny's address looks like 192.168.1.50.")
        with self.lock:
            old, key = self._config()
            old = clean_address(old)
            if key:
                self.keys[old] = key
            mine = self.keys.get(addr, "")

            def change(cfg):
                cfg["deviceAddress"] = addr
                if addr == old:
                    return
                acct = cfg.get("account") if isinstance(cfg.get("account"), dict) else None
                if mine:
                    cfg["account"] = dict(acct or {}, authKey=mine)
                elif acct is not None:
                    acct.pop("authKey", None)
            write_config(self.device.config, change)
        return self.status()

    def login(self, password: str) -> dict:
        """Log in with the Tiiny's password. It goes to the Tiiny's account service and nowhere else; the key the
        Tiiny answers with is kept in the config, readable only by its owner."""
        addr, _ = self._config()
        if not addr:
            raise Refused("Choose a Tiiny first.")
        if not password:
            raise Refused("Type the Tiiny's password.")
        if self.refused.get(addr, 0) >= TRIES:
            raise Refused("Two passwords were refused. Tiiny People stops here: a Tiiny locks itself after three wrong tries. "
                          "Make sure of the password with Tiiny's own app, then start Tiiny People again.")
        try:
            status, data = self.device.call("POST", "/api/v1/account/auth", {"password": password}, timeout=30, host=AUTH)
        except Unavailable as e:
            raise Refused(str(e))
        data = data if isinstance(data, dict) else {}
        key = data.get("auth_key")
        if not (200 <= status < 300 and isinstance(key, str) and key):
            if "activ" in str(data.get("status") or "").lower():
                raise Refused("This Tiiny hasn't been set up yet. Do that first, with Tiiny's own app or tool.")
            if status in (404, 405) or status >= 500:
                raise Refused(f"The Tiiny couldn't take a login just now (it answered {status}). Nothing was counted as a wrong try.")
            self.refused[addr] = self.refused.get(addr, 0) + 1
            left = TRIES - self.refused[addr]
            raise Refused("The Tiiny didn't accept that password. " + ("You can try once more here; a Tiiny locks itself after three wrong tries." if left > 0
                          else "Tiiny People stops here: a Tiiny locks itself after three wrong tries. Make sure of the password with Tiiny's own app, then start Tiiny People again."))
        self.refused.pop(addr, None)

        def keep(cfg):
            acct = cfg.get("account") if isinstance(cfg.get("account"), dict) else {}
            acct["authKey"] = key
            cfg["account"] = acct
        write_config(self.device.config, keep)
        with self.lock:
            self.keys[clean_address(addr)] = key
        now = self.status()
        return self.unlock() if now["state"] == "locked" else now

    def unlock(self) -> dict:
        """Unlock a Tiiny that was restarted, with the key this computer already has (no password is needed)."""
        addr, key = self._config()
        if not key:
            raise Refused("This computer has no key for the Tiiny yet. Log in first.")
        try:
            self.device.call("POST", "/api/v1/account/unlock_with_auth_key", {"auth_key": key}, timeout=60, host=AUTH)
        except Unavailable as e:
            raise Refused(str(e))
        return self.status()

    def _fits(self, role: str, model: dict) -> bool:
        kind = str(model.get("type") or "").lower()
        if not any(k in kind for k in scheduler.KIND[role]):
            return False
        if role == "voice" and scheduler.voice_kind(dict(model, supported=model.get("supported") or model.get("can") or [])) == "copies":
            return False               # one that only copies a voice from a recording can't be the town's voice (it serves beside one that describes voices)
        return role != "chat" or scheduler.chats(model)                                    # a model that only rewrites picture prompts writes no talk

    def models(self) -> dict:
        """Does the Tiiny have a model for each of a town's jobs, and do they fit on it together? Never raises.
        {"ok", "why", "roles": [{"role", "needed", "pick", "share", "have", "get", "all"}], "share", "others", "fits",
        "fetching", "store"}. "all" lists every model that could do the job, on the device or in its store:
        {"id", "share", "params", "size", "status", "can", "ours" (the one Tiiny People was built with), "about" (what was
        measured of it, for a chat model that was tried)}."""
        try:
            models = self.device.models()
            run, pend = self.device.running()
        except Unavailable as e:
            return {"ok": False, "why": str(e), "roles": [], "share": 0, "fits": True, "fetching": dict(self.fetching), "store": False}
        try:
            shop = self.device.store()
        except Unavailable:
            shop = []                  # the store can't be reached (the Tiiny is offline): what is on the device is still there
        here = {m["id"] for m in models}
        offered = {m["id"]: m for m in shop}
        shares = {m["id"]: float(m.get("npu_usage") or 0) for m in models}
        want = self.prefs.get("models") if isinstance(self.prefs.get("models"), dict) else {}
        chooser = scheduler.Scheduler(self.device, roles=JOBS, models={r: m for r, m in want.items() if m in here})
        chooser._list, chooser._list_at = models, chooser.clock()
        roles, total = [], 0.0
        for role in JOBS:
            have = sorted(m["id"] for m in models if self._fits(role, dict(m, can=offered.get(m["id"], {}).get("can", []))))
            try:
                pick = chooser.model(role, run)
            except Unavailable:
                pick = ""
            every = [{"id": mid, "share": shares[mid], "params": offered.get(mid, {}).get("params", ""), "size": offered.get(mid, {}).get("size", 0),
                      "status": "running" if mid in run else "downloaded", "can": offered.get(mid, {}).get("can", []), "ours": mid == WANT[role], "about": scheduler.ABOUT.get(mid, "") if role == "chat" else ""} for mid in have]
            every += [{"id": m["id"], "share": m["npu_usage"], "params": m["params"], "size": m["size"], "status": m["status"] if m["status"] != "downloaded" else "not_downloaded",
                       "can": m["can"], "ours": m["id"] == WANT[role], "about": scheduler.ABOUT.get(m["id"], "") if role == "chat" else ""} for m in shop if m["id"] not in here and self._fits(role, m)]
            every.sort(key=lambda m: (m["id"] not in here, not m["ours"], m["share"], m["id"]))
            if role != "voice" or pick in want.values():
                total += shares.get(pick, 0)
            roles.append({"role": role, "needed": role != "voice", "pick": pick, "share": shares.get(pick, 0), "have": have, "get": "" if have else WANT[role], "all": every,
                          "chosen": bool(want.get(role)) and want.get(role) == pick})
            if role == "voice" and pick:
                # How its voices come about. One that makes a voice from a description makes it anew for every line, unless a
                # model that copies a voice stands beside it: then each inhabitant's is made once and kept. That one is offered too.
                kind = scheduler.voice_kind(next((m for m in models if m["id"] == pick), pick))
                roles[-1]["voices"] = {"named": "named", "described": "described"}.get(kind, "one")
                if kind == "described":
                    voice = lambda m: any(k in str(m.get("type") or "").lower() for k in scheduler.KIND["voice"]) and scheduler.voice_kind(dict(m, supported=m.get("supported") or m.get("can") or [])) == "copies"
                    near = lambda m: (m["id"].split("/")[0] != pick.split("/")[0], float(m.get("npu_usage") or 999), m["id"])
                    on = sorted((m for m in models if voice(m)), key=near)
                    off = sorted((m for m in shop if m["id"] not in here and voice(m)), key=near)
                    if on:
                        roles[-1].update(voices="copied", beside={"id": on[0]["id"], "share": shares[on[0]["id"]], "status": "downloaded", "size": 0})
                    elif off:
                        roles[-1]["beside"] = {"id": off[0]["id"], "share": off[0]["npu_usage"], "status": off[0]["status"] if off[0]["status"] != "downloaded" else "not_downloaded", "size": off[0]["size"]}
        others = sum(shares.get(m, 0) for m in set(run) | set(pend) if m not in {r["pick"] for r in roles})
        for mid, f in self.fetching.items():           # how far a download is, as the store's own list says it
            if f["state"] == "fetching" and mid in offered:
                if offered[mid]["status"] in ("downloaded", "running") or mid in here:
                    f.update(state="done", progress=100.0)
                else:
                    f["progress"] = max(f["progress"], min(99.0, offered[mid]["progress"]))
        return {"ok": all(r["pick"] for r in roles if r["needed"]), "why": "", "roles": roles, "share": total, "others": others, "fits": total + others <= 100,
                "fetching": {k: dict(v) for k, v in self.fetching.items()}, "store": bool(shop)}

    def prefer(self, role: str, model: str) -> dict:
        """Use this model for a job from now on, on this computer: for new worlds, and for every world that hasn't
        chosen one of its own. An empty name lets Tiiny People choose again."""
        if role not in JOBS:
            raise Refused("There is no such job.")
        if model:
            try:
                fits = [m for m in self.device.models() if m["id"] == model and self._fits(role, m)]
            except Unavailable as e:
                raise Refused(str(e))
            if not fits:
                raise Refused("The Tiiny has no such model for that job. Get it first.")
        chosen = self.prefs.setdefault("models", {})
        if model:
            chosen[role] = model
        else:
            chosen.pop(role, None)
        self.save()
        return self.models()

    def fetch(self, model: str) -> dict:
        """Have the Tiiny download a model from its store. It goes on by itself; models() says how far it is."""
        try:
            offered = {m["id"]: m for m in self.device.store()}
        except Unavailable as e:
            raise Refused(str(e))
        if model not in offered:
            raise Refused("The Tiiny's store has no such model.")
        if offered[model]["status"] in ("downloaded", "running"):
            raise Refused("That model is on the Tiiny already.")
        with self.lock:
            if self.fetching.get(model, {}).get("state") == "fetching":
                return self.models()
            self.fetching[model] = {"state": "fetching", "progress": 0.0, "why": ""}

        def said(ev):                  # whatever the device says on the way: how far it is, or what went wrong
            p = next((ev[k] for k in ("progress", "percent", "percentage") if isinstance(ev.get(k), (int, float)) and not isinstance(ev.get(k), bool)), None)
            if p is not None:          # a share of 1, or a number out of 100: both are seen in the wild
                self.fetching[model]["progress"] = max(self.fetching[model]["progress"], min(100.0, float(p) * 100 if isinstance(p, float) and p <= 1 else float(p)))
            err = ev.get("error") or (ev.get("message") if str(ev.get("status", "")).lower() in ("error", "failed") else None)
            if err:
                self.fetching[model].update(state="failed", why=str(err.get("message") if isinstance(err, dict) else err)[:200])

        def run():
            try:
                self.device.download(model, said)
                now = {m["id"]: m for m in self.device.store()}.get(model, {})
                if self.fetching[model]["state"] != "failed":
                    if now.get("status") in ("downloaded", "running"):
                        self.fetching[model].update(state="done", progress=100.0)
                    else:
                        self.fetching[model].update(state="failed", why=self.fetching[model]["why"] or "The Tiiny stopped before the model was there.")
            except Unavailable as e:
                self.fetching[model].update(state="failed", why=str(e))
            except Exception as e:           # nothing that goes wrong here may stop the program
                self.fetching[model].update(state="failed", why=f"{e.__class__.__name__}: {e}"[:200])
        threading.Thread(target=run, daemon=True, name="fetch").start()
        return self.models()
