"""Pictures of a recorded town's drama, as the page shows it: the story, who stands with whom, and an inhabitant's
friends. Opens a COPY of the world with stand-in minds (no Tiiny is asked) and pauses it.
usage: dramashots.py WORLD.db OUT"""
import json, os, shutil, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright
src, out = sys.argv[1], sys.argv[2]; PORT = 18799
os.makedirs(f"{out}/dw", exist_ok=True)
name = os.path.splitext(os.path.basename(src))[0]
shutil.copyfile(src, f"{out}/dw/{name}.db")
srv = subprocess.Popen([sys.executable, "-B", os.path.join(os.environ.get("TIINY_PEOPLE_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tiiny_people.py"), "--world", name, "--port", str(PORT), "--minds", "stand-in", "--data", f"{out}/dw", "--no-browser"],
                       stdout=open(f"{out}/drama-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
post = lambda p, body: json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{PORT}{p}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")))
errs = []
try:
    for _ in range(80):
        try: get("/api/world"); break
        except Exception: time.sleep(0.25)
    try: post("/api/pace", {"hold": True})
    except Exception as e: print("(not paused:", e, ")")
    w = get("/api/world")
    frame = get("/api/frame")
    sore = [b for b in frame["bots"] if any(f.get("sore") for f in (get(f"/api/bot?id={b['id']}").get("bonds") or []))]
    print("day", w["last"] // w["day"] + 1, "| sore:", [b["name"] for b in sore])
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = br.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(3500)
        pg.click("#dock [data-card=story]"); pg.wait_for_timeout(1500)
        talk = pg.locator(".card.right .filters .btn", has_text="Talk")
        if talk.count(): talk.first.click(); pg.wait_for_timeout(900)
        pg.screenshot(path=f"{out}/drama-story.png")
        marked = pg.evaluate("[...document.querySelectorAll('.card.right .item .line')].map(l => l.textContent).filter(t => /quarrelled|had words|had it out|made up/.test(t)).slice(0, 12)")
        print("told in the story:", marked)
        first = pg.locator(".card.right .item", has_text="quarrelled").or_(pg.locator(".card.right .item", has_text="had words")).or_(pg.locator(".card.right .item", has_text="had it out"))
        if first.count():
            pg.evaluate("t => { const it = [...document.querySelectorAll('.card.right .item')].find(i => /quarrelled|had words|had it out|made up/.test(i.textContent)); if (it) it.scrollIntoView({block: 'start'}); }", None)
            pg.wait_for_timeout(400); pg.screenshot(path=f"{out}/drama-story-quarrel.png")
        pg.click("#dock [data-card=town]"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { const h = [...document.querySelectorAll('.card.right .what')].find(x => /At odds|friends/.test(x.textContent)); if (h) h.scrollIntoView({block: 'center'}); }")
        pg.wait_for_timeout(400); pg.screenshot(path=f"{out}/drama-town.png")
        print("town card says:", pg.evaluate("[...document.querySelectorAll('.card.right .house .what')].map(x => x.textContent).filter(t => /odds|friends|own/.test(t))"))
        if sore:
            i = [b["id"] for b in sorted(frame["bots"], key=lambda b: int(b["id"][1:]))].index(sore[0]["id"]) + 1
            pg.click(f"#roster .face:nth-child({i})"); pg.wait_for_timeout(1300)
            tab = pg.locator(".card.left .tab", has_text="Friends")
            if tab.count(): tab.first.click(); pg.wait_for_timeout(900)
            pg.screenshot(path=f"{out}/drama-friends.png")
            tab = pg.locator(".card.left .tab", has_text="Talks")
            if tab.count(): tab.first.click(); pg.wait_for_timeout(900)
            pg.screenshot(path=f"{out}/drama-talks.png")
        br.close()
    print("page errors:", errs or "none")
finally:
    srv.terminate()
    try: srv.wait(15)
    except Exception: srv.kill()
