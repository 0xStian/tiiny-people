"""Setting up a Tiiny from the page, on a computer that has never heard of one: find it, choose it, a wrong password,
the right one, a locked Tiiny, a missing model. Only the stand-in Tiiny; no password ever goes to a real device."""
import json, os, subprocess, sys, time, urllib.request, shutil
ROOT = os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))       # (a copy of the program can be checked instead of the one in the folder)
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True
from tests.fake_tiiny import FakeTiiny, PASSWORD, DECISION
from playwright.sync_api import sync_playwright
out = sys.argv[1]; PORT = 18803
fake = FakeTiiny(running=())
shutil.rmtree(f"{out}/sw", ignore_errors=True); shutil.rmtree(f"{out}/scfg", ignore_errors=True)
cfg = f"{out}/scfg/tiiny/config.json"          # nothing there yet
srv = subprocess.Popen([sys.executable, "-B", f"{ROOT}/tiiny_people.py", "--port", str(PORT), "--data", f"{out}/sw", "--tiiny-config", cfg],
                       stdout=open(f"{out}/setup-server.log", "w"), stderr=subprocess.STDOUT)
get = lambda p: json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}{p}", timeout=8))
checks, errs = [], []
def check(name, ok, extra=""):
    checks.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f" | {extra}" if extra and not ok else ""), flush=True)
try:
    for _ in range(80):
        try: get("/api/app"); break
        except Exception: time.sleep(0.25)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
        pg = b.new_context(viewport={"width": 1280, "height": 860}, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" and "400" not in m.text else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(2500)
        txt = lambda sel: pg.inner_text(sel)
        check("the welcome page says the Tiiny isn't set up", "Tiiny: not set up" in txt(".tiinychip"), txt(".tiinychip"))
        pg.click(".tiinychip"); pg.wait_for_timeout(1200)
        check("the Tiiny card: nothing chosen yet", "No Tiiny chosen yet" in txt(".setup") and "Search the network" in txt(".setup"), txt(".setup")[:200])
        pg.screenshot(path=f"{out}/s-unset.png")
        pg.fill(".setup input[type=text]", f"127.0.0.1:{fake.port}"); pg.click(".setup .btn:has-text('Use')"); pg.wait_for_timeout(1500)
        check("an address typed in: the Tiiny answers and wants a login", "Log in to the Tiiny" in txt(".setup") and pg.locator(".setup input[type=password]").count() == 1 and json.load(open(cfg)) == {"deviceAddress": f"127.0.0.1:{fake.port}"}, txt(".setup")[:200])
        pg.fill(".setup input[type=password]", "not-the-password"); pg.click(".setup .btn:has-text('Log in')"); pg.wait_for_timeout(1500)
        check("a refused password is said plainly, with the warning about three tries", "didn't accept that password" in txt(".setup") and "One more try here" in txt(".setup") and pg.input_value(".setup input[type=password]") == "", txt(".setup")[:400])
        pg.screenshot(path=f"{out}/s-refused.png")
        pg.fill(".setup input[type=password]", PASSWORD); pg.keyboard.press("Enter"); pg.wait_for_timeout(2500)
        saved = json.load(open(cfg))
        check("the right password: ready, the key saved for its owner only, the password nowhere", "The Tiiny is ready" in txt(".setup") and saved.get("account", {}).get("authKey") and PASSWORD not in open(cfg).read()
              and oct(os.stat(cfg).st_mode & 0o777) == "0o600" and PASSWORD not in open(f"{out}/setup-server.log").read(), txt(".setup")[:200])
        check("and what it has for a town: a model for each job, and one for voices", "KnowLine-4B-Gen5.5" in txt(".setup") and "Qwen3-8B" in txt(".setup") and "This Tiiny can run a town" in txt(".setup")
              and "if you want voices" in txt(".setup") and pg.locator(".setup .house .btn:has-text('Change')").count() == 4, txt(".setup")[-500:])
        pg.screenshot(path=f"{out}/s-ready.png")
        # another model for a job: the ones on the Tiiny, and the ones its store has
        pg.locator(".setup .house:has-text('Writes') .btn:has-text('Change')").click(); pg.wait_for_timeout(900)
        models = txt(".setup .models")
        check("Change lists every chat model: on the device with Use, in the store with its size and Get it; none that can't write talk",
              "Small-Chat" in models and "Fine-Chat" in models and "13.0 GB" in models and "Picture-Words" not in models and "Tiiny People was built with it" in models
              and pg.locator(".setup .model:has-text('Small-Chat') .btn:has-text('Use')").count() == 1 and pg.locator(".setup .model:has-text('Fine-Chat') .btn:has-text('Get it')").count() == 1
              and pg.locator(".setup .model:has-text('Qwen3-8B') .chip:has-text('in use')").count() == 1, models)
        pg.locator(".setup .model:has-text('Small-Chat') .btn:has-text('Use')").click(); pg.wait_for_timeout(1500)
        kept = json.load(open(f"{out}/sw/settings.json"))
        check("Use: that model writes from now on, the choice is kept for this computer, and the NPU share is counted anew",
              kept == {"models": {"chat": "Other/Small-Chat"}} and "your choice" in txt(".setup .house:has-text('Writes')") and "Together they take 38%" in txt(".setup"), str(kept) + txt(".setup")[-300:])
        fake.fetch_time = 3.0
        pg.locator(".setup .model:has-text('Fine-Chat') .btn:has-text('Get it')").click(); pg.wait_for_timeout(1500)
        check("Get it: the Tiiny downloads the model, and a bar shows how far it is", pg.locator(".setup .model:has-text('Fine-Chat') .fetching .meter").count() == 1, txt(".setup .models"))
        pg.screenshot(path=f"{out}/s-models.png")
        pg.wait_for_timeout(5500)
        check("once it is there it can be used", pg.locator(".setup .model:has-text('Fine-Chat') .btn:has-text('Use')").count() == 1 and any(m["id"] == "Other/Fine-Chat" for m in fake.models), txt(".setup .models"))
        pg.locator(".setup .models button:has-text('Let Tiiny People choose')").click(); pg.wait_for_timeout(1500)
        check("Let Tiiny People choose: back to its own pick", json.load(open(f"{out}/sw/settings.json")) == {"models": {}} and "your choice" not in txt(".setup .house:has-text('Writes')"), txt(".setup")[-300:])
        pg.locator(".setup .house:has-text('Writes') .btn:has-text('Close')").click(); pg.wait_for_timeout(600)
        # a Tiiny without a decision model: said, and to be had with one press
        fake.models = [m for m in fake.models if m["id"] != DECISION]
        fake.shop.append({"model_id": DECISION, "type": "Text Classification", "npu_usage": "17", "params": "4B", "supported": [], "tags": [{"size": 3700000000}]})
        fake.fetch_time = 1.0; pg.wait_for_timeout(3500)
        check("a Tiiny without a decision model: said, with the model to get right there", "No decision model on this Tiiny" in txt(".setup") and "a model is missing" in txt(".setup")
              and pg.locator(".setup .model:has-text('KnowLine-4B-Gen5.5') .btn:has-text('Get it')").count() == 1, txt(".setup")[-500:])
        pg.screenshot(path=f"{out}/s-missing.png")
        pg.locator(".setup .model:has-text('KnowLine-4B-Gen5.5') .btn:has-text('Get it')").click(); pg.wait_for_timeout(6000)
        check("one press later the Tiiny has it, and can run a town", "This Tiiny can run a town" in txt(".setup") and "No decision model" not in txt(".setup"), txt(".setup")[-400:])
        fake.locked = True; pg.wait_for_timeout(3500)
        check("a restarted Tiiny: locked, and unlocked with one press", "The Tiiny is locked" in txt(".setup") and pg.locator(".setup .btn:has-text('Unlock')").count() == 1, txt(".setup")[:200])
        pg.click(".setup .btn:has-text('Unlock')"); pg.wait_for_timeout(1800)
        check("unlocked without a password", fake.locked is False and "The Tiiny is ready" in txt(".setup") and len(fake.passwords) == 2, f"{fake.locked} {fake.passwords}")
        pg.click(".setup .btn:has-text('Done')"); pg.wait_for_timeout(1200)
        check("back on the welcome page the chip says ready", "Tiiny: ready" in txt(".tiinychip"), txt(".tiinychip"))
        # a town that thinks, and the card that helps when its Tiiny locks
        pg.click("text=A new world"); pg.wait_for_timeout(1800)
        check("the world maker says the Tiiny is ready for a town", "Your Tiiny is ready for a town" in txt(".maker"), txt(".maker")[-300:])
        pg.click("text=Create this world"); pg.wait_for_timeout(9000)
        check("the town loads its three models by itself", len(fake.running) == 3, str(fake.running))
        fake.locked = True
        try: pg.wait_for_selector("#wait:not([hidden])", timeout=200000)     # it notices when it next needs the Tiiny (on some lands its founders walk for 50 minutes and more before anyone has a choice to make)
        except Exception: pass
        pg.wait_for_timeout(600)
        check("when the Tiiny locks, the town says so and offers to unlock it", "The Tiiny is locked" in txt("#wait") and pg.locator("#wait .btn:has-text('Unlock it')").count() == 1, txt("#wait"))
        pg.screenshot(path=f"{out}/s-wait-locked.png")
        pg.click("#wait .btn:has-text('Unlock it')"); pg.wait_for_timeout(5000)
        check("one press, and the town goes on", fake.locked is False and pg.is_hidden("#wait"))
        check("no page errors", not errs, str(errs[:4]))
        b.close()
finally:
    srv.terminate()
    try: srv.wait(25)
    except Exception: srv.kill()
    time.sleep(0.3)
    log = open(f"{out}/setup-server.log").read()
    check("nothing went wrong in the program, and the models were given back", "Traceback" not in log and fake.running == [], log[-300:] + str(fake.running))
    fake.close()
print(f"{sum(checks)}/{len(checks)} passed")
