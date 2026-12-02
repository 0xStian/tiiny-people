"""Screenshots of the model sheet, served straight from the static folder (no world needed)."""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright
out = sys.argv[1]
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def translate_path(self, path):
        return super().translate_path(path.replace("/static/", "/", 1) if path.startswith("/static/") else path)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 18790), functools.partial(H, directory=os.environ.get("TIINY_PEOPLE_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/static"))
threading.Thread(target=srv.serve_forever, daemon=True).start()
errs = []
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ.get("TIINY_PEOPLE_BROWSER") or None)
    for name, z, vp in (("big", 2.2, {"width": 1640, "height": 2100}), ("game", 1, {"width": 820, "height": 1000})):  # full_page takes the whole sheet
        pg = b.new_context(viewport=vp, device_scale_factor=1).new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.goto(f"http://127.0.0.1:18790/sheet.html?z={z}")
        pg.wait_for_timeout(900)
        pg.screenshot(path=f"{out}/sheet-{name}.png", full_page=True)
    b.close()
print("errors:", errs[:5])
