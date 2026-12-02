"""Three ways to give every inhabitant a voice of its own, measured on the real Tiiny: how long a line takes, and
whether the same inhabitant sounds the same from line to line.
  named      a model with voices of its own (supertonic-3): which names does it take, and are they different voices?
  copied     a voice made once from a description (…-VoiceDesign), then every line spoken in it by a model that
             copies a voice (…-Base)
  described  every line made anew from the description (what Tiiny People did until now)
"The same voice" is measured two ways: the pitch (Hz), and the colour of the sound (how loud each of 20 bands of
frequency is, averaged over a line): for one inhabitant these should differ little between lines, and much between
inhabitants. Only the name "Tiiny People" is sent; what this loads it unloads. Samples go to OUT.
usage: voicemeasure.py OUT [named] [copied] [described]"""
import array, base64, hashlib, http.client, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.dont_write_bytecode = True
from town import tiiny
out = sys.argv[1]; ways = sys.argv[2:] or ["named", "copied", "described"]
os.makedirs(out, exist_ok=True)
dev = tiiny.Device()
host, port, key = dev._where()
NAMED, DESIGN, BASE = "Supertone/supertonic-3", "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
LINES = ["Good morning! Did the rain keep you awake as well?", "I have been thinking about the store all morning, and I believe it should stand beside the well.",
         "Here, take these berries.", "You voted against me in front of everyone, and I will not forget it."]
REF = "Good morning. This is how I sound when I talk with my neighbours in the town."
WHO = {"bright": "The voice of a small creature: high, bright and quick, cheerful, a little squeaky.",
       "old": "The voice of an old creature: low, slow and gravelly, but warm.",
       "shy": "The voice of a small creature: soft and breathy, calm, a little shy."}

def speak(body, timeout=240):
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    t0 = time.time()
    try:
        conn.request("POST", "/v1/audio/speech", body=json.dumps(dict(body, app_id=tiiny.APP, response_format="wav")).encode(),
                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key, "User-Agent": "TiinyPeople"})
        r = conn.getresponse(); data = r.read()
        return r.status, data, time.time() - t0
    finally:
        conn.close()

def wav(data):
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE": return None
    i, fmt, pcm = 12, None, None
    while i + 8 <= len(data):
        tag, size = data[i:i + 4], int.from_bytes(data[i + 4:i + 8], "little")
        if tag == b"fmt ": fmt = data[i + 8:i + 8 + size]
        if tag == b"data": pcm = data[i + 8:i + 8 + size] if size and size < 0xFFFFFFF0 else data[i + 8:]; break
        i += 8 + size + (size & 1)
    if not fmt or pcm is None: return None
    ch, rate, bits = int.from_bytes(fmt[2:4], "little"), int.from_bytes(fmt[4:8], "little"), int.from_bytes(fmt[14:16], "little")
    if bits != 16: return None
    s = array.array("h"); s.frombytes(pcm[:len(pcm) // 2 * 2])
    return rate, list(s[::ch])

def pitch(x, rate):
    step = max(1, rate // 8000); x = x[::step]; r = rate / step
    n = int(r * 0.04); found = []
    peak = max((abs(v) for v in x), default=1) or 1
    for start in range(0, len(x) - 2 * n, n):
        w = x[start:start + n]
        if max(abs(v) for v in w) < 0.25 * peak: continue
        best, lag, e0 = 0.0, 0, sum(v * v for v in w) or 1
        for k in range(int(r / 500), int(r / 70)):
            c = sum(w[j] * w[j + k] for j in range(n - k)) / e0
            if c > best: best, lag = c, k
        if best > 0.3 and lag: found.append(r / lag)
    found.sort()
    return found[len(found) // 2] if found else 0.0

BANDS = [150 * (6000 / 150) ** (i / 19) for i in range(20)]
def colour(x, rate):
    """The colour of a voice: how loud each of 20 bands is over the loud parts of the line (log, with the overall loudness taken out)."""
    n, peak, acc, frames = 1024, max((abs(v) for v in x), default=1) or 1, [0.0] * len(BANDS), 0
    for start in range(0, len(x) - n, 2048):
        w = x[start:start + n]
        if max(abs(v) for v in w) < 0.2 * peak: continue
        frames += 1
        for b, f in enumerate(BANDS):
            k = 2 * math.cos(2 * math.pi * f / rate); s1 = s2 = 0.0
            for v in w:
                s1, s2 = v + k * s1 - s2, s1
            acc[b] += math.log10(max(1.0, s1 * s1 + s2 * s2 - k * s1 * s2))
    if not frames: return None
    v = [a / frames for a in acc]; m = sum(v) / len(v)
    return [a - m for a in v]
dist = lambda a, b: math.sqrt(sum((p - q) ** 2 for p, q in zip(a, b)) / len(a))

def load(mid):
    if mid in dev.running()[0]: return False
    t0 = time.time(); dev.load(mid)
    while time.time() - t0 < 240 and mid not in dev.running()[0]: time.sleep(1)
    print(f"   loaded {mid.split('/')[-1]} in {time.time() - t0:.0f} s", flush=True)
    return True

def report(way, clips):
    """clips: {voice: [(seconds to make, seconds of sound, pitch, colour)]}"""
    took = [c[0] for v in clips.values() for c in v]; long = [c[1] for v in clips.values() for c in v]
    print(f"   {way}: a line takes {sum(took) / len(took):.2f} s to make on average ({sum(took) / max(0.01, sum(long)):.2f} s per second of speech)")
    within, between = [], []
    names = sorted(clips)
    for i, a in enumerate(names):
        print(f"     {a:10} pitch per line: {[round(c[2]) for c in clips[a]]} Hz")
        for x in range(len(clips[a])):
            for y in range(x + 1, len(clips[a])):
                if clips[a][x][3] and clips[a][y][3]: within.append(dist(clips[a][x][3], clips[a][y][3]))
        for b in names[i + 1:]:
            for ca in clips[a]:
                for cb in clips[b]:
                    if ca[3] and cb[3]: between.append(dist(ca[3], cb[3]))
    if within and between:
        w, b = sum(within) / len(within), sum(between) / len(between)
        print(f"     colour of the sound: lines of one voice differ by {w:.3f}, lines of different voices by {b:.3f}  (the smaller the first against the second, the more each keeps a voice of its own: ratio {w / b:.2f})")

def clip(way, voice, i, body):
    status, data, took = speak(body)
    got = wav(data) if status < 400 else None
    if not got:
        print(f"     {way} {voice} line {i}: no sound ({status}): {data[:200]!r}"); return None
    rate, x = got
    open(os.path.join(out, f"{way}-{voice}-{i + 1}.wav"), "wb").write(data)
    return (took, len(x) / rate, pitch(x, rate), colour(x, rate))

before, pending = dev.running()
busy = dev.others_busy()
print("loaded before:", [m.split("/")[-1] for m in before], "| others at work:", busy)
if busy or pending: sys.exit("the Tiiny is in use: not now")
mine = []
try:
    if "named" in ways:
        print("\n== named voices:", NAMED, flush=True)
        if load(NAMED): mine.append(NAMED)
        seen = {}
        for name in ["", "M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5", "alloy", "nova", "onyx", "shimmer", "default", "1", "nobody-at-all"]:
            status, data, took = speak(dict({"model": NAMED, "input": LINES[2]}, **({"voice": name} if name else {})))
            got = wav(data) if status < 400 else None
            if not got: print(f"   voice {name!r}: {status} {data[:220]!r}"); continue
            h = hashlib.md5(data).hexdigest()[:8]
            seen.setdefault(h, []).append(name or "(none given)")
            print(f"   voice {name!r:16}: {len(got[1]) / got[0]:.1f} s of sound in {took:.2f} s, pitch {pitch(got[1], got[0]):.0f} Hz, sound {h}")
        distinct = [v[0] for v in seen.values()]
        print("   names that give the very same sound:", [v for v in seen.values() if len(v) > 1], "| different sounds:", len(seen))
        pick = [n for n in distinct if n not in ("(none given)",)][:3] or [""]
        clips = {}
        for name in pick:
            clips[name or "default"] = [c for c in (clip("named", name or "default", i, dict({"model": NAMED, "input": line}, **({"voice": name} if name else {}))) for i, line in enumerate(LINES)) if c]
        report("named", {k: v for k, v in clips.items() if v})
    if "described" in ways or "copied" in ways:
        print("\n== a voice from a description:", DESIGN, flush=True)
        if load(DESIGN): mine.append(DESIGN)
    if "described" in ways:
        clips = {who: [c for c in (clip("described", who, i, {"model": DESIGN, "input": line, "instructions": text}) for i, line in enumerate(LINES)) if c] for who, text in WHO.items()}
        report("described anew for every line", {k: v for k, v in clips.items() if v})
    if "copied" in ways:
        refs = {}
        for who, text in WHO.items():
            status, data, took = speak({"model": DESIGN, "input": REF, "instructions": text})
            if status < 400 and wav(data):
                refs[who] = data; open(os.path.join(out, f"copied-{who}-sample.wav"), "wb").write(data)
                print(f"   the sample for {who}: {len(data) // 1000} KB, made in {took:.1f} s")
        print("\n== every line in a copied voice:", BASE, flush=True)
        if load(BASE): mine.append(BASE)
        first = next(iter(refs.values()))
        b64 = lambda d: base64.b64encode(d).decode()
        shapes = {"ref_audio (base64) + ref_text": lambda d: {"ref_audio": b64(d), "ref_text": REF},
                  "ref_audio (data URL) + ref_text": lambda d: {"ref_audio": "data:audio/wav;base64," + b64(d), "ref_text": REF},
                  "ref_audio_base64 + ref_text": lambda d: {"ref_audio_base64": b64(d), "ref_text": REF},
                  "prompt_audio + prompt_text": lambda d: {"prompt_audio": b64(d), "prompt_text": REF}}
        works = None
        for name, make in shapes.items():
            status, data, took = speak(dict({"model": BASE, "input": LINES[2]}, **make(first)))
            ok = status < 400 and bool(wav(data))
            print(f"   {name}: {'works' if ok else 'refused'} ({status}, {took:.1f} s){'' if ok else ' ' + repr(data[:200])}")
            if ok and not works: works = make
        if works:
            clips = {who: [c for c in (clip("copied", who, i, dict({"model": BASE, "input": line}, **works(ref))) for i, line in enumerate(LINES)) if c] for who, ref in refs.items()}
            report("copied from one sample", {k: v for k, v in clips.items() if v})
finally:
    for mid in mine:
        try: dev.unload(mid)
        except Exception as e: print("could not unload", mid, e)
    time.sleep(2)
    after, _ = dev.running()
    print("\nunloaded:", [m.split("/")[-1] for m in mine], "| loaded after:", [m.split("/")[-1] for m in after], "| as found:", sorted(after) == sorted(before))
