"""Stage 6, step 1: how long does the Tiiny take to speak a line, and does a described voice stay the same from
line to line? Only the name "Tiiny People" is sent. Models loaded here are unloaded again; the device is left as found.
usage: tts_measure.py OUT MODEL [MODEL…]"""
import os
import array, http.client, json, math, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import tiiny
out, models = sys.argv[1], sys.argv[2:]
os.makedirs(f"{out}/tts", exist_ok=True)
dev = tiiny.Device()
host, port, key = dev._where()

def speak(body, timeout=240):
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    t0 = time.time()
    try:
        conn.request("POST", "/v1/audio/speech", body=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Authorization": "Bearer " + key, "User-Agent": "TiinyPeople"})
        r = conn.getresponse(); data = r.read()
        return r.status, r.getheader("Content-Type") or "", data, time.time() - t0
    finally:
        conn.close()

def wav(data):
    """(seconds, sample rate, channels, bits, samples of the first channel) of a WAV, or None."""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE": return None
    i, fmt, pcm = 12, None, None
    while i + 8 <= len(data):
        tag, size = data[i:i + 4], int.from_bytes(data[i + 4:i + 8], "little")
        if tag == b"fmt ": fmt = data[i + 8:i + 8 + size]
        if tag == b"data": pcm = data[i + 8:i + 8 + size] if size and size < 0xFFFFFFF0 else data[i + 8:]; break
        i += 8 + size + (size & 1)
    if not fmt or pcm is None: return None
    ch, rate, bits = int.from_bytes(fmt[2:4], "little"), int.from_bytes(fmt[4:8], "little"), int.from_bytes(fmt[14:16], "little")
    if bits != 16: return (len(pcm) / (rate * ch * bits / 8), rate, ch, bits, [])
    s = array.array("h"); s.frombytes(pcm[:len(pcm) // 2 * 2])
    return (len(s) / ch / rate, rate, ch, bits, s[::ch])

def pitch(samples, rate):
    """The voice's usual pitch in Hz: the middle one of the pitches found in short stretches of the loud parts."""
    step = max(1, rate // 8000); x = samples[::step]; r = rate / step
    n = int(r * 0.04); found = []
    peak = max((abs(v) for v in x), default=1) or 1
    for start in range(0, len(x) - 2 * n, n):
        w = x[start:start + n]
        if max(abs(v) for v in w) < 0.25 * peak: continue
        best, lag = 0.0, 0
        e0 = sum(v * v for v in w) or 1
        for k in range(int(r / 500), int(r / 70)):
            c = sum(w[j] * w[j + k] for j in range(n - k)) / e0
            if c > best: best, lag = c, k
        if best > 0.3 and lag: found.append(r / lag)
    found.sort()
    return found[len(found) // 2] if found else 0.0

before = dev.running()
print("before:", [m.split("/")[-1] for m in before[0]], before[1])
catalog = {m["id"]: m for m in dev.models()}
LINES = ["Good morning! Shall we build something together?", "I have been thinking about the store all morning, and I believe we should put it right beside the well.",
         "Here, take these berries."]
VOICES = {"bright": "The voice of a small, cheerful creature: high, bright and quick.", "old": "The voice of an old, careful creature: low, slow and a little gravelly."}
for mid in models:
    m = catalog.get(mid)
    if not m: print("no such model on the device:", mid); continue
    print(f"\n== {mid} | type {m.get('type')} | share {m.get('npu_usage')} | voices listed: {m.get('voices') or m.get('voice') or 'none in its entry'} | capabilities {m.get('capabilities')}")
    loaded_here = mid not in dev.running()[0]
    if loaded_here:
        t0 = time.time(); dev.load(mid)
        while time.time() - t0 < 240 and mid not in dev.running()[0]: time.sleep(1)
        print(f"   loaded in {time.time() - t0:.0f} s: {mid in dev.running()[0]}")
    design = "voicedesign" in mid.lower().replace("-", "")
    named = True
    plan = [("bright", 0), ("bright", 0), ("bright", 1), ("bright", 2), ("old", 0), ("old", 1)] if design else [(None, 0), (None, 0), (None, 1), (None, 2)]
    rows = []
    for n, (voice, li) in enumerate(plan):
        body = {"model": mid, "input": LINES[li], "response_format": "wav"}
        if voice: body["instructions"] = VOICES[voice]
        if named: body["app_id"] = tiiny.APP
        status, ctype, data, took = speak(body)
        if status >= 400 and named:              # does this route take a name? if not, ask without one
            print(f"   with app_id: {status} {data[:160]!r}"); named = False
            body.pop("app_id"); status, ctype, data, took = speak(body)
        if status >= 400:
            print(f"   request failed: {status} {data[:200]!r}"); break
        w = wav(data)
        name = f"{out}/tts/{mid.split('/')[-1]}-{n}-{voice or 'default'}-{li}.wav"
        open(name, "wb").write(data)
        if w:
            secs, rate, ch, bits, s = w
            hz = pitch(s, rate) if s else 0
            rows.append((voice, li, took, secs, hz))
            print(f"   {voice or 'default':7} line {li} ({len(LINES[li].split()):2} words): made in {took:5.2f} s, {secs:5.2f} s of speech ({rate} Hz, {ch} ch, {bits} bit, {len(data) // 1024} KB), pitch about {hz:5.0f} Hz")
        else:
            print(f"   {voice or 'default':7} line {li}: made in {took:5.2f} s, {len(data)} bytes of {ctype} (not a WAV: {data[:12]!r})")
    if rows:
        print(f"   named requests accepted: {named} | on average {sum(r[2] for r in rows) / len(rows):.2f} s to make, {sum(r[2] for r in rows) / max(0.01, sum(r[3] for r in rows)):.2f} s per second of speech")
        same = [r[4] for r in rows if r[0] == rows[0][0] and r[4]]
        other = [r[4] for r in rows if r[0] != rows[0][0] and r[4]]
        if same: print(f"   the same description: pitches {[round(v) for v in same]}" + (f" | the other description: {[round(v) for v in other]}" if other else ""))
    if loaded_here:
        dev.unload(mid); time.sleep(2)
after = dev.running()
print("\nafter:", [m.split("/")[-1] for m in after[0]], after[1], "| as found:", sorted(after[0]) == sorted(before[0]))
