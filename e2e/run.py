"""End-to-end check in a real browser:  python e2e/run.py [--skip-build] [--shots FOLDER]

Starts the backend with a temporary database, the production frontend and the
fake model server from backend/tests, then uses the pages like a person would.
It proves the application around the model, not the quality of any model.

Needs: the backend requirements, `pip install playwright`, `playwright install chromium`, and `npm ci` in frontend/.
"""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND, FRONTEND = os.path.join(ROOT, "backend"), os.path.join(ROOT, "frontend")
sys.path.insert(0, os.path.join(BACKEND, "tests"))
from fake_model_server import FakeModelServer  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

API, WEB = "http://127.0.0.1:8123", "http://localhost:3123"
PASSWORD = "E2E-Password-123"
PAGES = ["/", "/workbench", "/documents", "/knowledge-base", "/machines", "/work", "/inspection", "/data-analysis", "/investigation",
         "/models", "/system-health", "/security", "/audit-logs", "/settings"]
SHOT_PAGES = ["/machines/PUMP-7"]
python = os.environ.get("BACKEND_PYTHON", sys.executable)
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name + (f"   {detail}" if detail and not ok else ""), flush=True)


def wait_for(url):
    for _ in range(120):
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except urllib.error.HTTPError:
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"{url} did not start")


class Browser:
    def __init__(self, playwright, width=1280):
        self.browser = playwright.chromium.launch()
        self.page = self.browser.new_page(viewport={"width": width, "height": 900})
        self.page.set_default_timeout(15000)
        self.errors, self.outside = [], set()
        self.page.on("pageerror", lambda e: self.errors.append(f"{self.page.url}: {e}"))
        self.page.on("request", lambda r: self.outside.add(r.url) if not r.url.startswith((WEB, "data:", "blob:")) else None)

    def go(self, path):
        self.page.goto(WEB + path)
        self.page.wait_for_load_state("networkidle")

    def text(self):
        return self.page.inner_text("main")

    def alerts(self):
        return " | ".join(self.page.locator("main [role=alert]").all_inner_texts())

    def login(self, email, password=PASSWORD):
        self.go("/login")
        self.page.get_by_label("Work email").fill(email)
        self.page.get_by_label("Password").fill(password)
        self.page.get_by_role("button", name="Sign in").click()

    def upload(self, button, name, data):
        with self.page.expect_file_chooser() as chooser:
            self.page.get_by_role("button", name=button).click()
        chooser.value.set_files({"name": name, "mimeType": "application/octet-stream", "buffer": data})


LAYOUT = """() => {
  const visible = e => e.offsetParent !== null || getComputedStyle(e).position === 'fixed';
  const named = e => (e.getAttribute('aria-label') || e.innerText || (e.labels && e.labels.length) || e.title || '').toString().trim();
  return {
    overflow: document.documentElement.scrollWidth - window.innerWidth,
    h1: document.querySelectorAll('main h1').length,
    unnamed: [...document.querySelectorAll('button,a,input,select,textarea')].filter(e => visible(e) && !named(e)).map(e => e.outerHTML.slice(0, 90)),
    clickable: [...document.querySelectorAll('main div,main li,main span')].filter(e => e.onclick || getComputedStyle(e).cursor === 'pointer' && !e.closest('button,a,label,summary,select')).length,
  }
}"""


def picture():
    import io
    from PIL import Image
    buffer = io.BytesIO()
    Image.new("RGB", (400, 300), "#887766").save(buffer, "PNG")
    return buffer.getvalue()


VISION = json.dumps({"component": "Bearing", "visible_condition": "Rust on the outer ring", "image_quality": "CLEAR",
                     "findings": [{"description": "Corrosion", "severity": "WARNING"}], "recommended_action": "Clean it"})
CAUSES = json.dumps({"summary": "Probably misaligned", "hypotheses": [
    {"cause": "Misalignment", "reasoning": "The guide says so", "evidence": [1], "check": "Measure the coupling"},
    {"cause": "Ghosts", "reasoning": "None", "evidence": [55], "check": "None"}],
    "recommended_action": "Align the coupling", "missing_information": ["Vibration data"]})


def main():
    tmp = tempfile.mkdtemp(prefix="sovereign-e2e-")
    model = FakeModelServer()
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp}/e2e.db", "STORAGE_PATH": f"{tmp}/uploads", "QDRANT_URL": "",
           "QDRANT_PATH": f"{tmp}/qdrant", "JWT_SECRET": secrets.token_hex(32), "AI_PROVIDER": "ollama", "AI_BASE_URL": model.url,
           "TEXT_MODEL": "test-text:latest", "VISION_MODEL": "test-vision:latest", "DEMO_MODE": "true", "BACKEND_URL": API,
           "NEXT_TELEMETRY_DISABLED": "1", "ALLOW_EXTERNAL_APIS": "false"}
    log = open(f"{tmp}/servers.log", "w")
    processes = []

    def start_backend():
        p = subprocess.Popen([python, "-m", "uvicorn", "app.main:app", "--port", "8123"], cwd=BACKEND, env=env, stdout=log, stderr=log)
        processes.append(p)
        wait_for(API + "/health")
        return p

    try:
        if "--skip-build" not in sys.argv:
            subprocess.run(["npm", "run", "build"], cwd=FRONTEND, env=env, check=True, stdout=log, stderr=log)
        backend = start_backend()
        subprocess.run([python, "-c", "import getpass; getpass.getpass = lambda p: '%s'; import sys; sys.argv = ['x', 'admin@plant.local'];"
                                      "from app.create_admin import main; sys.exit(main())" % PASSWORD],
                       cwd=BACKEND, env=env, check=True, stdout=log)
        processes.append(subprocess.Popen(["node", "node_modules/next/dist/bin/next", "start", "-p", "3123"], cwd=FRONTEND, env=env, stdout=log, stderr=log))
        wait_for(WEB + "/login")
        with sync_playwright() as playwright:
            run(playwright, model, backend, start_backend)
    finally:
        for p in processes:
            p.terminate()
        log.close()
    print(f"\n{sum(results)} of {len(results)} checks passed. Server log: {tmp}/servers.log")
    return 0 if all(results) else 1


def run(playwright, model, backend, start_backend):
    b = Browser(playwright)
    page = b.page

    # --- Accounts, by keyboard only
    b.go("/documents")
    page.wait_for_url("**/login")
    check("A signed-out visitor is sent to the login page", True)
    b.login("admin@plant.local", "wrong-password")
    page.wait_for_selector("main [role=alert]")
    check("A wrong password shows an error", "Incorrect" in b.alerts(), b.alerts())
    b.go("/login")
    page.get_by_label("Work email").focus()
    page.keyboard.type("admin@plant.local")
    page.keyboard.press("Tab")
    page.keyboard.type(PASSWORD)
    page.keyboard.press("Enter")
    page.wait_for_url(WEB + "/")
    check("Sign in works with the keyboard alone", True)

    # --- Empty states, layout and names on every page, on a phone and on a computer
    for width in (375, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        for path in PAGES:
            b.go(path)
            page.wait_for_selector("main h1")
            found = page.evaluate(LAYOUT)
            check(f"{path} at {width}px: fits, one heading, controls named",
                  found["overflow"] <= 0 and found["h1"] == 1 and not found["unnamed"] and not found["clickable"], found)
            check(f"{path} at {width}px: no error on a working server", not b.alerts(), b.alerts())
    for path, words in {"/": "No documents yet", "/documents": "No documents yet", "/machines": "No machines are registered",
                        "/workbench": "Ask about a limit", "/inspection": "No machines are registered", "/data-analysis": "No sensor files yet",
                        "/investigation": "None yet", "/work": "No work orders yet", "/security": "1"}.items():
        b.go(path)
        check(f"{path} explains that it is empty", words in b.text(), b.text()[:200])

    page.set_viewport_size({"width": 375, "height": 800})
    b.go("/")
    page.keyboard.press("Tab")
    check("The first Tab stop skips to the content", "Skip" in page.evaluate("document.activeElement.innerText"))
    page.get_by_role("button", name="Menu").focus()
    page.keyboard.press("Enter")
    page.get_by_role("link", name="Machines", exact=True).first.wait_for()
    page.keyboard.press("Escape")
    check("The phone menu opens and closes with the keyboard", not page.locator("nav#menu").is_visible())
    page.set_viewport_size({"width": 1280, "height": 900})

    # --- Work
    b.go("/machines")
    page.get_by_role("button", name="Register a machine").click()
    for label, value in (("Code", "PUMP-7"), ("Name", "Feed pump"), ("Type", "Pump")):
        page.get_by_label(label, exact=True).fill(value)
    page.keyboard.press("Enter")
    page.get_by_role("link", name="PUMP-7").wait_for()
    check("A machine can be registered", True)

    b.go("/documents")
    b.upload("Choose a file", "guide.txt", b"PUMP-7 shakes when the coupling is misaligned. The bearing limit of PUMP-7 is 85 degrees Celsius.")
    page.get_by_text("INDEXED", exact=True).wait_for()
    check("An upload is indexed in the background and the list follows", True)
    b.upload("Choose a file", "broken.pdf", b"not a pdf")
    page.wait_for_selector("main [role=alert]")
    check("A broken file shows the real reason", "not a valid PDF" in b.alerts(), b.alerts())
    page.get_by_role("button", name="guide.txt", exact=True).click()
    page.get_by_text("85 degrees").wait_for()
    page.keyboard.press("Escape")
    check("Escape closes the dialog and focus returns", "guide.txt" in page.evaluate("document.activeElement.innerText"))

    b.go("/knowledge-base")
    page.get_by_label("What are you looking for?").fill("How hot may the pump bearing get?")
    page.keyboard.press("Enter")
    page.get_by_text("85 degrees").wait_for()
    check("Search finds the passage", True)

    b.go("/workbench")
    model.delay = 1.0
    model.reply = lambda r: ["The limit ", "is 85 ", "degrees [1][8]."]
    page.get_by_label("Your question").fill("What is the bearing limit of PUMP-7?")
    page.keyboard.press("Enter")
    page.get_by_text("The limit").wait_for()
    first = page.locator("ul li p", has_text="The limit").inner_text()
    page.get_by_text("Has sources").wait_for()
    last = page.locator("ul li p", has_text="The limit").inner_text()
    check("The answer appears word by word", first != last and len(first) < len(last), (first, last))
    check("Only real citations are shown", last.endswith("[1].") and "[8]" not in last, last)
    page.get_by_text("[1] guide.txt, page 1").click()
    page.get_by_text("coupling is misaligned").wait_for()
    check("A citation opens the exact passage", True)
    model.delay = 0
    page.get_by_label("Your question").fill("Who won the football world cup in 1998?")
    page.keyboard.press("Enter")
    page.get_by_text("Not enough information").wait_for()
    check("A question outside the documents is refused", True)

    b.go("/inspection")
    model.reply = lambda r: [VISION]
    page.get_by_label("Machine", exact=True).select_option("PUMP-7")
    b.upload("Choose a picture", "photo.png", picture())
    page.get_by_role("button", name="Inspect", exact=True).click()
    page.get_by_text("Rust on the outer ring").first.wait_for()
    check("An inspection shows the vision model's findings", True)

    b.go("/investigation")
    model.reply = lambda r: [CAUSES]
    page.get_by_label("Machine", exact=True).select_option("PUMP-7")
    page.get_by_label("What is wrong?").fill("PUMP-7 shakes, is the coupling misaligned?")
    page.get_by_role("button", name="Investigate").click()
    page.get_by_text("Probably misaligned").first.wait_for()
    check("An unsupported cause is marked", page.get_by_text("No source supports this").count() == 1)

    b.go("/data-analysis")
    b.upload("Choose a CSV file", "s.csv", b"time,temperature\n1,70\n2,\n3,75\n")
    page.get_by_role("cell", name="temperature").wait_for()
    check("Data without a machine is not judged", "Not checked" in b.text())
    check("Sensor data with a missing value is shown", "72.5" in b.text())

    b.go("/settings")
    page.get_by_role("button", name="Load demo data").click()
    page.get_by_text("Demo data loaded").wait_for()
    check("Demo data loads", True)

    extra(b, model)

    # --- Model server off
    model.httpd.shutdown()
    model.httpd.server_close()
    b.go("/models")
    page.wait_for_selector("main [role=alert]")
    check("Models: says the model server is off", "not running" in b.alerts(), b.alerts())
    b.go("/system-health")
    page.get_by_text("Not working").first.wait_for()
    check("System health: shows it, and the rest still works", page.get_by_text("Not working").count() == 2)
    b.go("/workbench")
    page.get_by_label("Your question").fill("What is the bearing limit of PUMP-7?")
    page.keyboard.press("Enter")
    page.wait_for_selector("main [role=alert]")
    check("Workbench: an error, not an answer", "not running" in b.alerts() and "85" not in b.text().replace(b.alerts(), ""), b.text()[:300])
    b.go("/inspection")
    page.get_by_label("Machine", exact=True).select_option("PUMP-7")
    b.upload("Choose a picture", "photo.png", picture())
    page.get_by_role("button", name="Inspect", exact=True).click()
    page.wait_for_selector("main [role=alert]")
    check("Inspection: an error, not a finding", "No inspection was recorded" in b.alerts(), b.alerts())

    # --- Backend off while a page is open, and on every page
    b.go("/settings")
    page.get_by_role("button", name="Load demo data").wait_for()
    backend.terminate()
    backend.wait()
    page.get_by_role("button", name="Load demo data").click()
    page.wait_for_selector("main [role=alert]")
    check("Demo data: no false success", "No demo data was loaded" in b.alerts() and "Demo data loaded" not in b.text(), b.alerts())
    for path in PAGES:
        b.go(path)
        page.wait_for_selector("main [role=alert]")
        check(f"{path} with the backend off: honest error", "not responding" in b.alerts(), b.alerts())
    start_backend()
    page.get_by_role("button", name="Try again").click()
    page.wait_for_selector("main h1")
    check("Try again recovers", True)

    check("No script errors", not b.errors, b.errors)
    check("The browser contacted no other server", not b.outside, b.outside)
    if "--shots" in sys.argv:
        folder = sys.argv[sys.argv.index("--shots") + 1]
        os.makedirs(folder, exist_ok=True)
        for width in (375, 1280):
            page.set_viewport_size({"width": width, "height": 800})
            for path in PAGES + SHOT_PAGES:
                b.go(path)
                page.wait_for_timeout(300)
                page.screenshot(path=f"{folder}/{width}{path.replace('/', '_')}.png")
    b.browser.close()


def extra(b, model):
    """Checks for features added after Phase 4."""
    page = b.page

    b.go("/audit-logs")
    page.get_by_role("button", name="Check all entries").click()
    page.get_by_text("signed entries are unchanged").wait_for()
    check("The audit log can be verified", True)

    # --- From a suggestion to finished work
    b.go("/investigation")
    page.get_by_role("button", name="PUMP-7: PUMP-7 shakes").click()
    page.get_by_role("button", name="Propose work").click()
    page.get_by_role("button", name="Send for approval").click()
    page.get_by_text("A manager must approve it").wait_for()
    b.go("/work")
    page.get_by_text("Nothing is waiting").wait_for(state="hidden")
    check("A proposal waits and is not yet a work order", "No work orders yet" in b.text())
    page.get_by_role("button", name="Approve Align the coupling").click()
    page.get_by_role("button", name="Approve and create work order").click()
    page.get_by_text("WO-00001").first.wait_for()
    page.get_by_role("button", name="Finish WO-00001").click()
    page.get_by_label("What was done?").fill("Offset corrected to 0.03 mm")
    page.get_by_role("button", name="Finish", exact=True).click()
    page.get_by_text("DONE", exact=True).wait_for()
    check("An approved proposal becomes a work order that can be finished", "Offset corrected to 0.03 mm" in b.text())

    import random
    random.seed(4)
    healthy = [40 + random.gauss(0, 1) for _ in range(120)]
    faulty = healthy[:60] + [75 + random.gauss(0, 1) for _ in range(20)] + healthy[80:]
    table = lambda values: ("time,temperature\n" + "\n".join(f"T{i},{v:.2f}" for i, v in enumerate(values))).encode()
    b.go("/data-analysis")
    page.get_by_label("Machine", exact=True).select_option("PUMP-7")
    b.upload("Choose a CSV file", "healthy.csv", table(healthy))
    page.get_by_role("button", name="Mark as healthy").click()
    page.get_by_role("button", name="Yes, use as baseline").click()
    page.get_by_text("This recording is the baseline").wait_for()
    b.upload("Choose a CSV file", "faulty.csv", table(faulty))
    page.get_by_text("1 anomaly(ies)").wait_for()
    row = page.get_by_role("row", name="Far outside the normal range").inner_text()
    check("A fault is found where it is", "T60" in row and "T79" in row, row)

    b.go("/workbench")
    turns = [[{"name": "get_machine", "arguments": {"machine_code": "PUMP-7"}}],
             [{"name": "search_documents", "arguments": {"query": "PUMP-7 bearing limit"}}], ["The limit is 85 degrees [2]."]]
    model.reply = lambda r: turns.pop(0)
    page.get_by_label("How to find sources").select_option("agent")
    page.get_by_label("Your question").fill("What is the bearing limit of PUMP-7?")
    page.keyboard.press("Enter")
    page.get_by_text("Has sources").wait_for()
    text = b.text()
    check("The model's tool calls are visible", "Looked up machine: PUMP-7" in text and "Searched documents: PUMP-7 bearing limit" in text, text[:600])

    b.go("/machines/PUMP-7")
    page.get_by_text("WO-00001").wait_for()
    text = b.text()
    check("The timeline joins the records of a machine", all(w in text for w in ("Picture inspection", "Investigation", "Proposal", "Document", "guide.txt")), text[:500])


if __name__ == "__main__":
    sys.exit(main())
