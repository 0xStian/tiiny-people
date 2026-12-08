"""The Tiiny, as Tiiny People uses it: decisions, chat, embeddings, and a look at what the device is doing.
docs/DEVICE_NOTES.md holds what is known about the device.

The address and the key are read from the tiiny tool's config each time; the key is never kept anywhere else.
Every request that takes a name carries "Tiiny People": that is how the device tells the town's work from other apps',
on its activity list and in its own token statistics. (Until version 6.0 the program was called Terrarium, and sent
that name. The device keeps its counts under a name for good, so what it counted then is still there: FORMER.)
"""

from __future__ import annotations

import base64
import binascii
import http.client
import json
import os
import threading
import urllib.parse

APP = "Tiiny People"
FORMER = ("Terrarium",)          # the names this program had before: what the device counted under them is the same towns' work
CONFIG = os.path.expanduser("~/.local/tiiny/config.json")
AUTH = "auth.api.tiiny.local"            # the Tiiny's account service: reached at the same address, told apart by this name
UPDATES = "hardware-upgrade.api.tiiny"   # and its update service


class Unavailable(Exception):
    """The Tiiny can't answer right now. str() says why, in words for the page. `kind` is one of: "unset" (none
    chosen yet), "off" (not reachable), "login" (this computer isn't logged in), "locked", "busy" (another app is
    using it), "model" (a model the town needs isn't there), "loading", "held" (released by the user), "error" (it
    answered, but not with what was asked for)."""

    def __init__(self, text, kind="error"):
        super().__init__(text)
        self.kind = kind


def picture_of(data: bytes) -> bytes:
    """The picture in what a picture model sent: the bytes themselves (PNG, JPEG, WebP), or base64 in JSON
    ({"data": [{"b64_json": …}]} and the like); b"" when there is none."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        return data
    try:
        j = json.loads(data)
        item = (j.get("data") or [{}])[0] if isinstance(j.get("data"), list) else j
        b = item.get("b64_json") or item.get("image") or item.get("b64") or ""
        pic = base64.b64decode(str(b).split(",", 1)[-1]) if b else b""
    except (ValueError, AttributeError, TypeError, binascii.Error):
        return b""
    return pic if pic[:8] == b"\x89PNG\r\n\x1a\n" or pic[:3] == b"\xff\xd8\xff" or pic[:4] == b"RIFF" else b""


class Device:
    def __init__(self, config: str = CONFIG):
        self.config = config
        self._asked = threading.local()        # what the last decision of this thread read (two may be asked at once)

    def _where(self):
        try:
            with open(self.config, encoding="utf-8") as f:
                c = json.load(f)
            addr = str(c["deviceAddress"])
            key = (c.get("account") or {}).get("authKey") or ""
        except (OSError, ValueError, KeyError, AttributeError):
            raise Unavailable("No Tiiny has been chosen yet. Open “Tiiny” on the welcome page to find yours and log in.", "unset")
        host, _, port = addr.partition(":")
        return host, int(port) if port.isdigit() else 80, key

    def call(self, method, path, body=None, timeout=60, host=None, raw=False, keyed=False):
        """One request. Returns (status, parsed JSON or None); with `raw`, (status, the answer's bytes). Raises
        Unavailable only when nothing answers. A service named by `host` gets the key only when `keyed` says so (the
        account service is told the key in the question itself, or not at all)."""
        addr, port, key = self._where()
        as_bytes = raw
        headers = {"Accept": "application/json", "Host": host or addr, "User-Agent": "TiinyPeople"}
        if key and (keyed or not host):
            headers["Authorization"] = "Bearer " + key
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPConnection(addr, port, timeout=timeout)
        try:
            conn.request(method, path, body=data, headers=headers)
            resp = conn.getresponse()
            data_in = resp.read()
        except (OSError, http.client.HTTPException) as e:
            raise Unavailable(f"The Tiiny isn't answering ({e.__class__.__name__}). Is it switched on?", "off")
        finally:
            conn.close()
        if as_bytes:
            return resp.status, data_in
        try:
            return resp.status, json.loads(data_in) if data_in.strip() else None
        except ValueError:
            return resp.status, None

    def ok(self, method, path, body=None, timeout=60):
        """A request that has to succeed: the parsed answer, or Unavailable saying what went wrong."""
        status, data = self.call(method, path, body, timeout)
        if 200 <= status < 300:
            return data
        self._refused(status, data)

    def _refused(self, status, data):
        """Says why a request wasn't answered as asked, by raising Unavailable."""
        if status in (502, 503):
            if self.locked():
                raise Unavailable("The Tiiny is locked: it was restarted, and keeps its data locked until someone unlocks it. The town goes on by itself afterwards.", "locked")
            raise Unavailable("The Tiiny is still starting.", "off")
        if status in (401, 403):
            raise Unavailable("This computer isn't logged in to the Tiiny (any more). Open “Tiiny” and log in; the town goes on by itself afterwards.", "login")
        msg = ""
        if isinstance(data, dict):
            err = data.get("error")
            msg = (err.get("message") if isinstance(err, dict) else err) or data.get("detail") or data.get("message") or ""
        if status == 404 and "not loaded" in str(msg):
            raise Unavailable(str(msg)[:160], "model")
        raise Unavailable(f"The Tiiny answered {status}{': ' + str(msg)[:160] if msg else ''}")

    # -- what the device is doing --------------------------------------------------------------------------------------
    def locked(self) -> bool:
        try:
            status, data = self.call("POST", "/api/v1/connect", {}, timeout=8, host=AUTH)
        except Unavailable:
            return False
        return isinstance(data, dict) and data.get("data_state") == "locked"

    def models(self) -> list:
        """Every model on the device: [{"id", "type", "npu_usage" (its listed share of the NPU, percent), ...}]."""
        return [m for m in (self.ok("GET", "/api/v1/models/", timeout=30) or {}).get("data", []) if isinstance(m, dict) and m.get("id")]

    def store(self) -> list:
        """Every model the Tiiny's store offers, on the device or not: [{"id", "type", "status" ("not_downloaded",
        "downloading", "downloaded", "running", …), "npu_usage" (percent), "params", "size" (bytes), "can" (what a
        voice model can do: "Voice Design", "Voice Clone", "Custom Voice"), "progress" (of a download, percent)}]."""
        rows = self.ok("GET", "/api/v1/models/online_models", timeout=40)
        rows = rows.get("data") if isinstance(rows, dict) else rows
        num = lambda v: float(v) if isinstance(v, (int, float)) or str(v).replace(".", "", 1).isdigit() else 0.0
        out = []
        for r in rows if isinstance(rows, list) else []:
            mid = isinstance(r, dict) and (r.get("model_id") or r.get("id"))
            if not mid:
                continue
            tags = r.get("tags") if isinstance(r.get("tags"), list) else []
            size = next((t.get("size") for t in tags if isinstance(t, dict) and t.get("size")), 0)
            out.append({"id": str(mid), "type": str(r.get("type") or ""), "status": str(r.get("status") or ""), "npu_usage": num(r.get("npu_usage")),
                        "params": str(r.get("params") or ""), "size": int(num(size)), "progress": num(r.get("progress")),
                        "can": [str(x) for x in r.get("supported")] if isinstance(r.get("supported"), list) else []})
        return out

    def download(self, model, on_event=None, timeout=6 * 3600):
        """Have the Tiiny fetch a model from its store (what `tiiny download` does). The device answers for as long as
        the download runs; `on_event` is called with whatever it says on the way (a dict each time). Returns when the
        device has said its last word; raises Unavailable when it refuses or breaks off."""
        addr, port, key = self._where()
        headers = {"Accept": "text/event-stream, application/json", "Host": addr, "User-Agent": "TiinyPeople", "Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        conn = http.client.HTTPConnection(addr, port, timeout=timeout)
        try:
            conn.request("POST", f"/api/v1/models/{urllib.parse.quote(model, safe='/')}/download/stream", body=b"{}", headers=headers)
            resp = conn.getresponse()
            if not 200 <= resp.status < 300:
                raw = resp.read()
                try:
                    self._refused(resp.status, json.loads(raw) if raw.strip() else None)
                except ValueError:
                    self._refused(resp.status, None)
            for raw in resp:
                line = raw.strip()
                line = line[5:].strip() if line.startswith(b"data:") else line
                if not line or line == b"[DONE]":
                    continue
                try:
                    said = json.loads(line)
                except ValueError:
                    continue
                if isinstance(said, dict) and on_event:
                    on_event(said)
        except (OSError, http.client.HTTPException) as e:
            raise Unavailable(f"The Tiiny broke off ({e.__class__.__name__}).", "off")
        finally:
            conn.close()

    def running(self) -> tuple:
        """(the models that are loaded, the ones still loading)."""
        data = self.ok("GET", "/api/v1/models/running", timeout=20) or {}
        return list(data.get("running") or []), list(data.get("pending") or [])

    def in_use(self) -> dict:
        """The loaded models another app is working with right now: {model: [the apps]}. (Seen on a real device: the
        Tiiny's own software ran a job on the chat model a town had loaded.)"""
        data = self.ok("GET", "/api/v1/npu/status", timeout=20) or {}
        out = {}
        for occ in data.get("occupants") or []:
            for m in (occ.get("activate_model") or []) if isinstance(occ, dict) else []:
                if not isinstance(m, dict) or not (m.get("model_name") or m.get("model_id")):
                    continue
                tasks = [t for t in m.get("active_tasks") or [] if isinstance(t, dict)]
                apps = [str(t.get("app_id") or occ.get("app_id") or "API") for t in tasks] or ([str(occ.get("app_id") or "API")] if m.get("active_request_count") else [])
                apps = sorted({a for a in apps if a != APP})
                if apps:
                    out[str(m.get("model_name") or m.get("model_id"))] = apps
        return out

    def others_busy(self) -> list:
        """The apps other than Tiiny People that are working on the Tiiny right now. A program that doesn't name itself
        shows as "API"."""
        data = self.ok("GET", "/api/v1/npu/status", timeout=20) or {}
        out = []
        for occ in data.get("occupants") or []:
            if not isinstance(occ, dict):
                continue
            for m in occ.get("activate_model") or []:
                if not isinstance(m, dict):
                    continue
                tasks = [t for t in m.get("active_tasks") or [] if isinstance(t, dict)]
                names = [str(t.get("app_id") or occ.get("app_id") or "API") for t in tasks]
                if not tasks and m.get("active_request_count"):
                    names = [str(occ.get("app_id") or "API")]
                out += [n for n in names if n != APP and n not in out]
        return out

    def npu(self) -> dict:
        """The device's own report on its NPU: who is working on it, its memory."""
        data = self.ok("GET", "/api/v1/npu/status", timeout=20)
        return data if isinstance(data, dict) else {}

    def info(self) -> dict:
        """What the device says about itself: its name, its software. Since the update of late November 2026 (TiinyOS
        0.1.56 and later) a Tiiny leaves the name its owner gave it and its own version out of this answer: the name
        is then asked of its account service, the version of its update service."""
        data = self.ok("GET", "/api/v1/sys/device_info", timeout=20)
        data = dict(data) if isinstance(data, dict) else {}
        if not data.get("tiiny_os"):
            data["tiiny_os"] = self._version()
        if not data.get("device_name"):
            data["device_name"] = self._given_name()
        return data

    def _version(self) -> str:
        """The version of the Tiiny's own software as its update service tells it ("0.1.60"); "" when it doesn't."""
        try:
            status, data = self.call("GET", "/api/v2/device", timeout=10, host=UPDATES, keyed=True)
        except Unavailable:
            return ""
        if status != 200 or not isinstance(data, dict):
            return ""
        data = data["data"] if isinstance(data.get("data"), dict) else data
        versions = data.get("versions")
        return str((versions.get("current") if isinstance(versions, dict) else "") or "")[:20]

    def _given_name(self) -> str:
        """The name its owner gave the Tiiny, as its account service tells whoever holds the key; "" when it doesn't."""
        try:
            key = self._where()[2]
            status, data = self.call("POST", "/api/v1/connect", {"auth_key": key} if key else {}, timeout=8, host=AUTH)
        except Unavailable:
            return ""
        user = data.get("user_info") if status == 200 and isinstance(data, dict) else None
        return str((user.get("device_name") if isinstance(user, dict) else "") or "")[:60]

    def counted(self) -> dict:
        """The Tiiny's own count of what its chat models read and wrote for Tiiny People: {"today": {"read", "written",
        "requests"}, "ever": tokens, "former": tokens}. It counts chat only, and every town that ever used this device.
        "ever" holds what was counted under the program's earlier name too ("former": that part of it), so that the
        count does not begin anew with the new name."""
        num = lambda d, k: int(d.get(k) or 0) if isinstance(d, dict) else 0
        totals = self.ok("GET", "/api/v1/statistics/app_total", timeout=20) or {}
        today = self.ok("GET", "/api/v1/statistics/app_usage?app_id=" + urllib.parse.quote(APP), timeout=20) or {}
        out = {"read": num(today, "prompt_tokens"), "written": num(today, "completion_tokens"), "requests": num(today, "request_count")}
        former = sum(num(totals.get(name), "total_tokens") for name in FORMER if isinstance(totals, dict))
        for name in FORMER if former else ():      # (a device that never saw the old name is not asked about it)
            was = self.ok("GET", "/api/v1/statistics/app_usage?app_id=" + urllib.parse.quote(name), timeout=20) or {}
            out = {"read": out["read"] + num(was, "prompt_tokens"), "written": out["written"] + num(was, "completion_tokens"), "requests": out["requests"] + num(was, "request_count")}
        return {"today": out, "ever": num(totals.get(APP) if isinstance(totals, dict) else None, "total_tokens") + former, "former": former}

    def load(self, model):
        self.ok("POST", f"/api/v1/models/{urllib.parse.quote(model, safe='/')}/start", timeout=180)

    def unload(self, model):
        self.ok("POST", f"/api/v1/models/{urllib.parse.quote(model, safe='/')}/stop", timeout=60)

    # -- asking ------------------------------------------------------------------------------------------------------
    def paint(self, model, prompt: str, width: int, height: int, timeout=300) -> bytes:
        """A picture made by a picture model (a "Text-to-Image" one), as the bytes the Tiiny sends (a PNG). Raises
        Unavailable when no picture comes back. (Measured on a Tiiny with Z-Image-Turbo: 576x384 in about 8 s, a
        PNG of about 500 KB; from 640x432 up, 43 s and more.)"""
        status, data = self.call("POST", "/v1/image/generate", {"model": model, "prompt": prompt, "width": int(width), "height": int(height), "app_id": APP}, timeout, raw=True)
        if not 200 <= status < 300:
            try:
                answer = json.loads(data)
            except ValueError:
                answer = None
            self._refused(status, answer)
        pic = picture_of(data)
        if not pic:
            raise Unavailable("The Tiiny's picture model sent no picture.")
        return pic

    def decide(self, model, state: str, questions: dict, timeout=60) -> dict:
        """Ask a decision model. `questions` is {id: {"type": "choice", "instructions", "criteria": {label: text}}} or
        {id: {"type": "noul", "instructions"}} (yes or no). Returns {id: {label: probability}}; a yes/no question gives
        {"yes": p, "no": 1 - p}. The model writes nothing: it answers with the odds, in one pass."""
        data = self.ok("POST", "/v1/systemone", {"model": model, "state": state, "questions": questions, "app_id": APP}, timeout) or {}
        answers = data.get("answers") if isinstance(data, dict) else None
        if not isinstance(answers, dict):
            raise Unavailable("The Tiiny's decision model gave no answer.")
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        self.read_last = self._asked.read = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)       # what it read for this answer, for the count
        out = {}
        for qid, q in questions.items():
            a = answers.get(qid)
            a = a if isinstance(a, dict) else {}
            if q["type"] == "noul":
                p = a.get("noul", a.get("probability"))
                out[qid] = {"yes": float(p), "no": 1 - float(p)} if isinstance(p, (int, float)) else {}
                continue
            raw = a.get("probabilities")
            labels = list(q["criteria"])
            if isinstance(raw, list):
                raw = {labels[i]: v for i, v in enumerate(raw) if i < len(labels)}
            got = {}
            for k, v in (raw if isinstance(raw, dict) else {}).items():
                if isinstance(v, (int, float)):
                    k = labels[int(k)] if str(k).isdigit() and k not in q["criteria"] and int(k) < len(labels) else str(k)
                    if k in q["criteria"]:
                        got[k] = float(v)
            out[qid] = got
        return out

    def read_now(self) -> int:
        """What the decision model read for the answer this thread has just been given."""
        return getattr(self._asked, "read", 0)

    def chat(self, model, system: str, user: str, max_tokens=60, thinking=False, timeout=200, temperature=0.8, on_text=None, more=None) -> tuple:
        """One short answer from a chat model: (text, {"read", "written"}). What every request shares goes in
        `system`: the device keeps a start it has just read, so only what differs costs time. With `on_text` the
        answer is handed over piece by piece as it is written (a talk's first line can be said while the next is
        still being written). `more`: further fields for the request (how freely it draws its words)."""
        body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "max_tokens": max_tokens,
                "temperature": temperature, "stream": bool(on_text), "chat_template_kwargs": {"enable_thinking": bool(thinking)}, "app_id": APP}
        body.update(more or {})
        if on_text:
            return self._stream(body, timeout, on_text)
        data = self.ok("POST", "/v1/chat/completions", body, timeout) or {}
        choices = data.get("choices") if isinstance(data, dict) else None
        msg = (choices[0].get("message") or {}) if choices and isinstance(choices[0], dict) else {}
        text = str(msg.get("content") or "").split("</think>")[-1].strip()
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return text, {"read": int(usage.get("prompt_tokens") or 0), "written": int(usage.get("completion_tokens") or 0)}

    def _stream(self, body, timeout, on_text) -> tuple:
        """A chat answer as it is written: server-sent events, each with a piece of the text."""
        addr, port, key = self._where()
        headers = {"Accept": "text/event-stream", "Host": addr, "User-Agent": "TiinyPeople", "Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        conn = http.client.HTTPConnection(addr, port, timeout=timeout)
        text, usage, thinking = "", {}, False
        try:
            conn.request("POST", "/v1/chat/completions", body=json.dumps(body).encode(), headers=headers)
            resp = conn.getresponse()
            if not 200 <= resp.status < 300:
                raw = resp.read()
                try:
                    self._refused(resp.status, json.loads(raw) if raw.strip() else None)
                except ValueError:
                    self._refused(resp.status, None)
            for raw in resp:
                line = raw.strip()
                if not line.startswith(b"data:"):
                    continue
                line = line[5:].strip()
                if line == b"[DONE]":
                    break
                try:
                    chunk = json.loads(line)
                except ValueError:
                    continue
                if isinstance(chunk.get("error"), (dict, str)):
                    err = chunk["error"]
                    raise Unavailable("The Tiiny broke off its answer: " + str(err.get("message") if isinstance(err, dict) else err)[:160])
                if isinstance(chunk.get("usage"), dict):
                    usage = chunk["usage"]
                choices = chunk.get("choices") or [{}]
                piece = ((choices[0] or {}).get("delta") or {}).get("content") or ""
                if not piece:
                    continue
                text += piece
                if "<think>" in text and "</think>" not in text:
                    thinking = True                     # a model that thinks aloud first: what it thinks isn't what it says
                    continue
                if thinking:                            # the thinking has just ended: hand over what came after it
                    thinking, piece = False, text.split("</think>")[-1]
                if piece:
                    on_text(piece)
        except (OSError, http.client.HTTPException) as e:
            raise Unavailable(f"The Tiiny isn't answering ({e.__class__.__name__}). Is it switched on?", "off")
        finally:
            conn.close()
        return text.split("</think>")[-1].strip(), {"read": int(usage.get("prompt_tokens") or 0), "written": int(usage.get("completion_tokens") or 0)}

    def speak(self, model, text: str, describe: str = "", voice: str = "", sample: bytes = b"", said: str = "", timeout=120) -> bytes:
        """A line spoken aloud by a voice model, as a WAV. `describe` says in words how the voice sounds (for a model
        that makes a voice from a description), `voice` names one (for a model with voices of its own), `sample` is
        a recording of the voice to speak in, with `said`, the words spoken in it (for a model that copies a voice)."""
        body = {"model": model, "input": text, "response_format": "wav", "app_id": APP}
        if describe:
            body["instructions"] = describe
        if voice:
            body["voice"] = voice
        if sample:
            body.update(ref_audio=base64.b64encode(sample).decode(), ref_text=said)
        status, data = self.call("POST", "/v1/audio/speech", body, timeout, raw=True)
        if not 200 <= status < 300 or data[:4] != b"RIFF":
            if status in (502, 503):
                raise Unavailable("The Tiiny is locked or still starting.", "locked" if self.locked() else "off")
            raise Unavailable(f"The Tiiny's voice model gave no sound (it answered {status}).", "model" if status == 404 else "error")
        return data

    def embed(self, model, texts: list, timeout=60) -> list:
        # named like every other request: unnamed work shows on the device as "API", and the town would step aside for itself
        data = self.ok("POST", "/v1/embeddings", {"model": model, "input": list(texts), "app_id": APP}, timeout) or {}
        rows = sorted((d for d in data.get("data") or [] if isinstance(d, dict)), key=lambda d: d.get("index", 0))
        if len(rows) != len(texts):
            raise Unavailable("The Tiiny's embedding model gave no answer.")
        return [r.get("embedding") or [] for r in rows]
