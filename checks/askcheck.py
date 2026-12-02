"""Asking the town (version 6.3), in a real browser against the stand-in Tiiny: Reedwater, a town that has really
run for eight days (grown without the page first, with stand-in minds, so that its record holds something to ask
about), then served with the stand-in's chat and embedding models.
  - the Story card has the field, with three questions to try; one of them is asked at a press: the chronicler's
    answer, and under it what it was drawn from (days to go to, faces, and every sentence it was given);
  - a typed question; both are still there after a reload, the latest open;
  - a day under an answer goes back to that moment; while the past is shown, and in a town whose chat model does
    not write, nothing can be asked, and the field says why; a phone.
The stand-in's chat model answers with the weightiest sentence it was given, so the answer can be checked against it.
usage: askcheck.py OUT [DAYS]"""
import json, os, re, shutil, subprocess, sys, time, urllib.request
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny
from playwright.sync_api import sync_playwright
out = sys.argv[1]; days = int(sys.argv[2]) if len(sys.argv) > 2 else 8; PORT = 18865
os.makedirs(out, exist_ok=True)
data = f"{out}/aw"
shutil.rmtree(data, ignore_errors=True)
run = [sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--world", "Reedwater", "--data", data, "--no-browser"]
grown = subprocess.run(run + ["--seed", "14", "--minds", "stand-in", "--days", str(days)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
print("prepared:", (grown.stdout.strip().splitlines() or ["?"])[-1][:160], flush=True)
fake = FakeTiiny(running=())
fake.vary = True
fake.delay = {"/v1/systemone": 0.05, "/v1/chat/completions": 0.6}
cfg = fake.config(out)
srv = subprocess.Popen(run + ["--minds", "tiiny", "--port", str(PORT), "--pace", "2", "--tiiny-config", cfg], stdout=open(f"{out}/ask-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=10))
errs, results = [], []
def check(what, ok, *more):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + what, *([] if ok and not more else more), flush=True)
def until(fn, secs, every=0.5):
    t0 = time.time()
    while time.time() - t0 < secs:
        got = fn()
        if got: return got
        time.sleep(every)
    return fn()
try:
    for _ in range(160):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    until(lambda: not get("/api/world").get("paused") and get("/api/world").get("thoughts"), 120)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, bypass_csp=True).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
        A = lambda expr: pg.evaluate(f"import('/static/js/util.js').then(m => {{ const A = m.A; return {expr}; }})")
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3000)
        pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1500)
        # ---- the field, and three questions to try
        q = pg.locator(".card.right .asktown input")
        tries = pg.evaluate("() => [...document.querySelectorAll('.card.right .asktown .tries button')].map(b => b.textContent)")
        check("the Story card has a field to ask about the town, and three questions to try", q.count() == 1 and q.get_attribute("placeholder") == "Ask about the town…" and not q.is_disabled() and len(tries) == 3, tries)
        asked0 = len(fake.asked("/v1/chat/completions"))
        pg.locator(".card.right .asktown .tries button", has_text="come close to death").click()
        note = pg.inner_text(".card.right .asktown > .tiny")
        check("at a press one of them is asked, and the page says that the chronicler is looking", "The chronicler looks through the town’s record" in note, note)
        got = until(lambda: pg.locator(".card.right .town-answer").count() == 1, 30)
        ans = pg.locator(".card.right .town-answer").first
        text = ans.locator(".town-a").inner_text() if got else ""
        sent = [r["body"]["messages"][1]["content"] for r in fake.asked("/v1/chat/completions")[asked0:] if "What the town's record tells that may bear on it:" in r["body"]["messages"][1]["content"]]
        listed = re.findall(r"^- (.+)$", sent[0], re.M) if sent else []
        check("the chronicler answers from what the record holds", got and len(sent) == 1 and text == "As the record tells: " + (listed[1] if len(listed) > 1 else "") and "Has anyone come close to death?" in ans.locator("summary").first.inner_text(), text[:160], len(listed))
        check("what it was asked about: nobody has come close to death here, and the record says so in numbers", "come to death" in text and re.search(r"\d+ of 100", text), text[:200])
        told = ans.locator("details.told")
        told.locator("summary").click(); pg.wait_for_timeout(300)
        lines = told.locator("p").all_inner_texts()
        check("under it stands every sentence the chronicler was given, the town's own line first", lines == listed and lines and lines[0].startswith("Reedwater is ") and re.search(rf"\({len(listed)} of \d+ things the record holds\)", told.locator("summary").inner_text()), len(lines), len(listed))
        drawn = ans.locator(".drawn")
        check("and what it was drawn from, to go and look: days and faces", drawn.locator("button.link").count() + drawn.locator(".chipb").count() >= 1 and "from the town’s record:" in drawn.inner_text(), drawn.inner_text().replace("\n", " | ")[:160])
        check("the three to try have made way for the answers", pg.locator(".card.right .asktown .tries").is_hidden())
        pg.screenshot(path=f"{out}/ask-01.png")
        # ---- a typed question; kept in this browser
        q.fill("Who builds this town, and who is its builder?"); q.press("Enter")
        until(lambda: pg.locator(".card.right .town-answer").count() == 2, 30)
        heads = pg.evaluate("() => [...document.querySelectorAll('.card.right .town-answer')].map(d => [d.querySelector('summary').textContent, d.open])")
        check("a typed question is answered too; the latest stands first and open", heads == [["Who builds this town, and who is its builder?", True], ["Has anyone come close to death?", False]], heads)
        second = pg.locator(".card.right .town-answer").first.locator(".town-a").inner_text()
        check("its answer is about who builds", "build" in second.lower(), second[:200])
        q.fill("What happened on day 3?"); q.press("Enter")
        until(lambda: pg.locator(".card.right .town-answer").count() == 3, 30)
        third = pg.locator(".card.right .town-answer").first
        days3 = third.locator(".drawn button.link").all_inner_texts()
        check("a day that is named brings that day: what happened on it stands under the answer, to go to", "day 3" in days3 and "day 3" in (third.locator("details.told").text_content() or "").lower(), days3)
        pg.locator(".card.right").screenshot(path=f"{out}/ask-02-card.png")
        heads = pg.evaluate("() => [...document.querySelectorAll('.card.right .town-answer')].map(d => [d.querySelector('summary').textContent, d.open])")
        pg.reload(); pg.wait_for_timeout(3000); pg.click("#dock .btn[data-card='story']"); pg.wait_for_timeout(1500)
        heads2 = pg.evaluate("() => [...document.querySelectorAll('.card.right .town-answer')].map(d => [d.querySelector('summary').textContent, d.open])")
        check("after a reload all three are still there", heads2 == heads and len(heads2) == 3, heads2)
        # ---- a day under an answer: the past from that moment; nothing is asked of the past
        day = pg.locator(".card.right .town-answer").first.locator(".drawn button.link", has_text="day 3").first
        label = day.inner_text(); day.click(); pg.wait_for_timeout(2200)
        t = A("A.cur.t")
        check("a day under an answer goes back to that moment", A("A.live") is False and t // 1440 + 1 == int(label.split()[1]), label, t)
        q = pg.locator(".card.right .asktown input")
        check("while the past is shown nothing can be asked, and the field says why", q.is_disabled() and q.get_attribute("placeholder") == "Back to now to ask about the town", q.get_attribute("placeholder"))
        pg.click("#live"); pg.wait_for_timeout(1500)
        q = pg.locator(".card.right .asktown input")
        check("back at now it can", A("A.live") is True and not q.is_disabled() and q.get_attribute("placeholder") == "Ask about the town…")
        off = pg.evaluate("import('/static/js/util.js').then(m => { m.A.S.thoughts = false; m.bus.emit('status'); const q = document.querySelector('.card.right .asktown input'); return [q.disabled, q.placeholder]; })")      # (looked at in the same breath: the town's next word on itself puts it right again)
        check("a town whose chat model does not write cannot be asked, and the field says so", off[0] is True and "runs without the Tiiny’s chat model" in off[1], off)
        names = {r["body"].get("app_id") for r in fake.asked("/v1/chat/completions") + fake.asked("/v1/embeddings")}
        check("the Tiiny was asked under the town's name only", names == {"Tiiny People"}, names)
        events = get("/api/events?from=0&kinds=say,note,plan&limit=400")["events"]
        check("nothing of it reached the town: no line of the story holds a question or an answer", not any("As the record tells" in json.dumps(e) or "come close to death" in json.dumps(e) for e in events), len(events))
        # ---- a phone
        ph = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, bypass_csp=True).new_page()
        ph.on("pageerror", lambda e: errs.append("phone pageerror: " + str(e)))
        ph.goto(f"http://127.0.0.1:{PORT}/"); ph.wait_for_timeout(3000)
        ph.evaluate("() => document.querySelector(\"#dock .btn[data-card='story']\").click()"); ph.wait_for_timeout(1500)
        ph.locator(".card.right .asktown .tries button").first.click()
        until(lambda: ph.locator(".card.right .town-answer").count() == 1, 30)
        wide = ph.evaluate("() => [document.documentElement.scrollWidth > innerWidth + 1, [...document.querySelectorAll('.card.right .asktown *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).length]")
        check("on a phone the field and an answer fit", wide == [False, 0] and ph.locator(".card.right .town-answer").count() == 1, wide)
        ph.screenshot(path=f"{out}/ask-03-phone.png")
        check("no errors on the page", not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
    try: srv.wait(20)
    except Exception: srv.kill()
    fake.close()
print(f"{sum(results)} of {len(results)} checks passed")
sys.exit(0 if results and all(results) else 1)
