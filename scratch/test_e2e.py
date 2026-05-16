"""End-to-end test for the dummy_server auth flow.

Spawns the FastAPI server as a subprocess (capturing stdout to a log file so we
can read the DEBUG OTP it prints), then drives the full flow with httpx:

    1.  GET  /                 -> redirects to /login
    2.  GET  /login            -> renders login page
    3.  GET  /signup           -> renders signup form
    4.  POST /auth/signup      -> creates unverified user, sends OTP, redirects to OTP step
    5.  Read OTP from server log
    6.  POST /auth/verify-otp  (wrong code) -> stays on OTP step with error
    7.  POST /auth/verify-otp  (right code) -> verifies, sets cookie, redirects to /welcome
    8.  GET  /welcome          -> 200 (cookie attached)
    9.  GET  /auth/logout      -> clears cookie, redirects to /login
    10. GET  /welcome          -> redirects to /login (cookie cleared)
    11. POST /auth/login       (wrong pw)  -> redirects to /login with error
    12. POST /auth/login       (right pw)  -> sets cookie, redirects to /welcome
    13. GET  /welcome          -> 200
    14. GET  /health           -> {"status": "ok"}
    15. GET  /items/           -> list with 2 items
    16. GET  /items/1          -> Hammer
    17. GET  /items/999        -> 404

Usage:
    uv run python scratch/test_e2e.py
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx


HOST = "127.0.0.1"
PORT = 8765                       # uncommon port to avoid collisions
BASE = f"http://{HOST}:{PORT}"
LOG_PATH = Path("scratch") / "server_e2e.log"
TEST_EMAIL = "e2e_user@example.com"
TEST_PASSWORD = "Sup3rSecret!"
WRONG_PASSWORD = "wrongPassword!"


# ---------- pretty printing -------------------------------------------------

PASS = 0
FAIL = 0


def step(label: str) -> None:
    print(f"\n=== {label} ===")


def check(cond: bool, msg: str) -> None:
    global PASS, FAIL
    mark = "[PASS]" if cond else "[FAIL]"
    if cond:
        PASS += 1
    else:
        FAIL += 1
    print(f"  {mark} {msg}")


# ---------- server lifecycle -----------------------------------------------

def wait_for_port(host: str, port: int, timeout: float = 30.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.25)
    return False


def start_server() -> subprocess.Popen:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Truncate previous log
    LOG_PATH.write_text("", encoding="utf-8")

    log_fp = open(LOG_PATH, "ab", buffering=0)

    # Launch uvicorn directly (no --reload to keep a single process tree).
    cmd = [
        "uv", "run", "uvicorn",
        "app.main:app",
        "--host", HOST,
        "--port", str(PORT),
        "--log-level", "info",
    ]
    print(f"Starting: {' '.join(cmd)}")
    # On Windows, shell=True + uv works most reliably.
    proc = subprocess.Popen(
        cmd,
        stdout=log_fp,
        stderr=subprocess.STDOUT,
        shell=True,
    )

    if not wait_for_port(HOST, PORT, timeout=45):
        # Dump log so we can see what happened
        log_text = LOG_PATH.read_text(encoding="utf-8", errors="ignore")
        print("Server failed to start. Log:\n" + log_text)
        proc.terminate()
        sys.exit(1)
    # Tiny extra grace for app-start hooks
    time.sleep(0.5)
    print(f"Server is up at {BASE} (logs: {LOG_PATH})")
    return proc


def stop_server(proc: subprocess.Popen) -> None:
    print("\nStopping server...")
    try:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
    finally:
        # On Windows, the shell launcher may leave a uvicorn child.
        # Best-effort cleanup of the port.
        if sys.platform.startswith("win"):
            # Tighten match to the exact ":PORT " token to avoid killing unrelated
            # processes (e.g. would otherwise also match :87650, :18765, ...).
            subprocess.run(
                # netstat local-address column looks like `127.0.0.1:8765` followed
                # by whitespace -- match `:PORT ` (trailing space only) so we don't
                # also hit `:87650` / `:18765` etc.
                f'for /f "tokens=5" %a in (\'netstat -ano ^| findstr ":{PORT} "\') do taskkill /F /PID %a',
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


# ---------- log helpers ----------------------------------------------------

OTP_LINE_RE = re.compile(r"DEBUG: OTP for (\S+) is (\d{6})")


def read_otp_for(email: str, since_offset: int, timeout: float = 5.0) -> str | None:
    """Read OTP printed for `email` from the server log starting at `since_offset`."""
    deadline = time.time() + timeout
    last_match: str | None = None
    while time.time() < deadline:
        with open(LOG_PATH, "rb") as f:
            f.seek(since_offset)
            text = f.read().decode("utf-8", errors="ignore")
        for m in OTP_LINE_RE.finditer(text):
            if m.group(1) == email:
                last_match = m.group(2)
        if last_match:
            return last_match
        time.sleep(0.2)
    return None


def log_size() -> int:
    try:
        return LOG_PATH.stat().st_size
    except FileNotFoundError:
        return 0


# ---------- flow -----------------------------------------------------------

def run_flow() -> None:
    # follow_redirects=False so we can assert on 3xx responses.
    with httpx.Client(base_url=BASE, follow_redirects=False, timeout=10.0) as client:

        step("1. GET / -> /login")
        r = client.get("/")
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        check(r.headers.get("location", "").endswith("/login"), f"location={r.headers.get('location')}")

        step("2. GET /login")
        r = client.get("/login")
        check(r.status_code == 200, f"status {r.status_code}")
        check("Log In" in r.text or "Login" in r.text or "login" in r.text.lower(),
              "page contains login content")

        step("3. GET /signup")
        r = client.get("/signup")
        check(r.status_code == 200, f"status {r.status_code}")
        check("/auth/signup" in r.text, "form posts to /auth/signup")

        step("4. POST /auth/signup (new user)")
        log_off = log_size()
        r = client.post(
            "/auth/signup",
            data={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        loc = r.headers.get("location", "")
        check("step=otp" in loc and TEST_EMAIL in loc, f"redirect to OTP step: {loc}")

        step("5. Read OTP from server log")
        otp = read_otp_for(TEST_EMAIL, log_off)
        check(otp is not None and len(otp) == 6 and otp.isdigit(),
              f"OTP captured from log: {otp!r}")
        if otp is None:
            print("  (skipping remaining auth-dependent steps because OTP was not captured)")
            return
        # NOTE: capture relies on otp_service.py emitting `DEBUG: OTP for {email} is {otp}`.

        step("6. POST /auth/verify-otp with WRONG code")
        r = client.post(
            "/auth/verify-otp",
            data={"email": TEST_EMAIL, "otp": "000000"},
        )
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        check("error" in r.headers.get("location", ""),
              f"redirect carries error: {r.headers.get('location')}")

        step("7. POST /auth/verify-otp with CORRECT code")
        r = client.post(
            "/auth/verify-otp",
            data={"email": TEST_EMAIL, "otp": otp},
        )
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        check(r.headers.get("location", "").endswith("/welcome"),
              f"redirect to /welcome: {r.headers.get('location')}")
        check("access_token" in r.cookies or "access_token" in r.headers.get("set-cookie", ""),
              "access_token cookie set")

        step("8. GET /welcome (with cookie)")
        r = client.get("/welcome")
        check(r.status_code == 200, f"status {r.status_code}")
        check(TEST_EMAIL in r.text, "welcome page contains user email")

        step("9. GET /auth/logout")
        r = client.get("/auth/logout")
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        check(r.headers.get("location", "").endswith("/login"),
              f"redirect to /login: {r.headers.get('location')}")
        # cookie jar should now be cleared
        client.cookies.clear()

        step("10. GET /welcome (no cookie)")
        r = client.get("/welcome")
        check(r.status_code in (303, 307) and r.headers.get("location", "").startswith("/login"),
              f"unauthenticated welcome -> redirect to /login. status={r.status_code} loc={r.headers.get('location')}")

        step("11. POST /auth/login with WRONG password")
        r = client.post(
            "/auth/login",
            data={"email": TEST_EMAIL, "password": WRONG_PASSWORD},
        )
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        check("error" in r.headers.get("location", "") and r.headers.get("location", "").startswith("/login"),
              f"redirect to /login?error=...: {r.headers.get('location')}")

        step("12. POST /auth/login with CORRECT password")
        r = client.post(
            "/auth/login",
            data={"email": TEST_EMAIL, "password": TEST_PASSWORD},
        )
        check(r.status_code in (303, 307), f"status {r.status_code} (expected redirect)")
        check(r.headers.get("location", "").endswith("/welcome"),
              f"redirect to /welcome: {r.headers.get('location')}")
        check("access_token" in r.cookies or "access_token" in r.headers.get("set-cookie", ""),
              "access_token cookie set")

        step("13. GET /welcome (after login)")
        r = client.get("/welcome")
        check(r.status_code == 200, f"status {r.status_code}")
        check(TEST_EMAIL in r.text, "welcome page contains user email")

        step("14. GET /health")
        r = client.get("/health")
        check(r.status_code == 200, f"status {r.status_code}")
        check(r.json() == {"status": "ok"}, f"body={r.json()}")

        step("15. GET /items/")
        r = client.get("/items/")
        check(r.status_code == 200, f"status {r.status_code}")
        items = r.json()
        check(isinstance(items, list) and len(items) == 2, f"got {len(items) if isinstance(items, list) else '?'} items")

        step("16. GET /items/1")
        r = client.get("/items/1")
        check(r.status_code == 200, f"status {r.status_code}")
        check(r.json().get("name") == "Hammer", f"name={r.json().get('name')}")

        step("17. GET /items/999 (404)")
        r = client.get("/items/999")
        check(r.status_code == 404, f"status {r.status_code}")


def main() -> int:
    proc = start_server()
    try:
        run_flow()
    finally:
        stop_server(proc)

    print(f"\n=========================")
    print(f"  TOTAL: {PASS + FAIL}   PASS: {PASS}   FAIL: {FAIL}")
    print(f"=========================")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
