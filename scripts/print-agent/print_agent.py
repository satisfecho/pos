#!/usr/bin/env python3
"""
LAN print agent for Satisfecho POS (#317).

Polls the cloud backend for pending print jobs and sends ESC/POS text to a
network thermal printer (JetDirect :9100) or writes to a dry-run file.

Environment:
  PRINT_AGENT_API_BASE   Base URL including /api if behind HAProxy
                         (e.g. http://127.0.0.1:4202/api or https://satisfecho.de/api)
  PRINT_AGENT_TOKEN      Agent token from Settings → Printing (shown once at create)
  PRINT_AGENT_POLL_SEC   Poll interval seconds (default 2)
  KITCHEN_PRINTER_HOST   Host/IP for kitchen role (default 127.0.0.1)
  KITCHEN_PRINTER_PORT   Port (default 9100)
  RECEIPT_PRINTER_HOST   Host/IP for receipt role (default same as kitchen)
  RECEIPT_PRINTER_PORT   Port (default 9100)
  PRINT_AGENT_DRY_RUN    If 1/true, write bytes to tmp/print-agent-last.bin instead of TCP

Usage (from repo root):
  export PRINT_AGENT_API_BASE=http://127.0.0.1:4202/api
  export PRINT_AGENT_TOKEN=YOUR_TOKEN_HERE
  export PRINT_AGENT_DRY_RUN=1
  python3 scripts/print-agent/print_agent.py

Docs: docs/0070-hardware-printing.md
  https://github.com/satisfecho/pos/blob/master/docs/0070-hardware-printing.md
"""

from __future__ import annotations

import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ESC = b"\x1b"
GS = b"\x1d"

DOCS_URL = (
    "https://github.com/satisfecho/pos/blob/master/docs/0070-hardware-printing.md"
)
DOCS_LOCAL = "docs/0070-hardware-printing.md"


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _print_usage(*, missing_token: bool = False) -> None:
    """Help text for -h/--help and when PRINT_AGENT_TOKEN is missing."""
    if missing_token:
        print("PRINT_AGENT_TOKEN is required.", file=sys.stderr)
        print(file=sys.stderr)
    print(
        "Satisfecho LAN print agent. Set PRINT_AGENT_TOKEN from Settings → Printing\n"
        "(token is shown once when you create the agent).\n"
        "\n"
        "Linux / macOS (bash/zsh), from the repo root:\n"
        "  export PRINT_AGENT_API_BASE=http://127.0.0.1:4202/api\n"
        "  export PRINT_AGENT_TOKEN=YOUR_TOKEN_HERE\n"
        "  export PRINT_AGENT_DRY_RUN=1\n"
        "  python3 scripts/print-agent/print_agent.py\n"
        "\n"
        "Or one line:\n"
        "  PRINT_AGENT_TOKEN=YOUR_TOKEN_HERE PRINT_AGENT_DRY_RUN=1 \\\n"
        "    python3 scripts/print-agent/print_agent.py\n"
        "\n"
        "Windows PowerShell:\n"
        "  $env:PRINT_AGENT_API_BASE = 'http://127.0.0.1:4202/api'\n"
        "  $env:PRINT_AGENT_TOKEN = 'YOUR_TOKEN_HERE'\n"
        "  $env:PRINT_AGENT_DRY_RUN = '1'\n"
        "  python scripts\\print-agent\\print_agent.py\n"
        "\n"
        "Windows cmd.exe:\n"
        "  set PRINT_AGENT_API_BASE=http://127.0.0.1:4202/api\n"
        "  set PRINT_AGENT_TOKEN=YOUR_TOKEN_HERE\n"
        "  set PRINT_AGENT_DRY_RUN=1\n"
        "  python scripts\\print-agent\\print_agent.py\n"
        "\n"
        f"Docs: {DOCS_LOCAL}\n"
        f"      {DOCS_URL}",
        file=sys.stderr if missing_token else sys.stdout,
    )


def _truthy(val: str) -> bool:
    return val.lower() in ("1", "true", "yes", "on")


def _api_base() -> str:
    base = _env("PRINT_AGENT_API_BASE", "http://127.0.0.1:4202/api").rstrip("/")
    return base


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "satisfecho-print-agent/1.0",
    }


def _request(method: str, url: str, token: str, body: dict | None = None) -> object:
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=_headers(token), method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            if not raw:
                return None
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} {url}: {detail}") from e


WIDTH = 32


def _cp437(text: str) -> bytes:
    return (text or "").encode("cp437", errors="replace")


def _pad_columns(left: str, right: str, width: int = WIDTH) -> str:
    left = (left or "").replace("\n", " ").strip()
    right = (right or "").strip()
    if len(left) + len(right) + 1 > width:
        left = left[: max(0, width - len(right) - 1)]
    space = width - len(left) - len(right)
    if space < 1:
        return (left + " " + right)[:width]
    return left + (" " * space) + right


def _fmt_money(cents: int) -> str:
    return f"{(cents or 0) / 100:.2f}"


def _escpos_init(out: bytearray) -> None:
    out.extend(ESC + b"@")


def _escpos_align(out: bytearray, mode: str) -> None:
    # 0 left, 1 center, 2 right
    code = {"left": 0, "center": 1, "right": 2}.get(mode, 0)
    out.extend(ESC + b"a" + bytes([code]))


def _escpos_emphasis(out: bytearray, on: bool) -> None:
    out.extend(ESC + b"E" + (b"\x01" if on else b"\x00"))


def _escpos_size(out: bytearray, *, double: bool) -> None:
    # bit0-3 height, bit4-7 width; 0x30 = double width+height
    out.extend(ESC + b"!" + (b"\x30" if double else b"\x00"))


def _escpos_line(out: bytearray, text: str) -> None:
    out.extend(_cp437(text))
    out.extend(b"\r\n")


def _escpos_cut(out: bytearray) -> None:
    out.extend(b"\r\n\r\n\r\n")
    out.extend(GS + b"V\x00")


def render_escpos(plain_text: str) -> bytes:
    """
    Minimal ESC/POS from plain text: init, CR+LF lines, feed, cut.

    Many thermal printers treat bare LF as feed-only (staircase). Always CR+LF.
    First non-empty line is centered/bold/double (legacy fallback).
    """
    text = (plain_text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    out = bytearray()
    _escpos_init(out)
    title_done = False
    for line in lines:
        if not title_done and line.strip():
            _escpos_align(out, "center")
            _escpos_size(out, double=True)
            _escpos_emphasis(out, True)
            _escpos_line(out, line.strip())
            _escpos_emphasis(out, False)
            _escpos_size(out, double=False)
            _escpos_align(out, "left")
            title_done = True
            continue
        _escpos_line(out, line)
    _escpos_cut(out)
    return bytes(out)


def render_payload_escpos(payload: dict) -> bytes:
    """
    Richer ESC/POS from structured job payload (business header, items, bold total).

    Still monospace thermal text - not HTML/CSS. Prefer this over plain_text when
    business_name / lines are present.
    """
    title = (payload.get("title") or "RECEIPT").strip() or "RECEIPT"
    business = (payload.get("business_name") or "").strip()
    address = (payload.get("business_address") or "").strip()
    tax_line = (payload.get("tax_line") or "").strip()
    order_id = payload.get("order_id")
    table_name = payload.get("table_name") or "-"
    customer = payload.get("customer_name") or "-"
    lines = payload.get("lines") if isinstance(payload.get("lines"), list) else []
    total_cents = int(payload.get("total_cents") or 0)
    disclaimer = (payload.get("precuenta_disclaimer") or "").strip()
    sep = "-" * WIDTH

    out = bytearray()
    _escpos_init(out)

    if business:
        _escpos_align(out, "center")
        _escpos_emphasis(out, True)
        _escpos_size(out, double=True)
        _escpos_line(out, business[:WIDTH])
        _escpos_size(out, double=False)
        _escpos_emphasis(out, False)
        if address:
            for part in address.replace(",", "\n").split("\n"):
                part = part.strip()
                if part:
                    _escpos_line(out, part[:WIDTH])
        if tax_line:
            _escpos_line(out, tax_line[:WIDTH])
        _escpos_line(out, sep)
        _escpos_align(out, "left")

    _escpos_align(out, "center")
    _escpos_emphasis(out, True)
    _escpos_size(out, double=True)
    _escpos_line(out, title[:WIDTH])
    _escpos_size(out, double=False)
    _escpos_emphasis(out, False)
    _escpos_align(out, "left")

    if order_id is not None:
        _escpos_line(out, f"Order #{order_id}")
    _escpos_line(out, f"Table: {table_name}")
    _escpos_line(out, f"Customer: {customer}")
    _escpos_line(out, sep)

    is_receipt = title.upper() == "RECEIPT"
    for ln in lines:
        if not isinstance(ln, dict):
            continue
        qty = int(ln.get("quantity") or 1)
        name = str(ln.get("name") or "Item")
        unit = int(ln.get("price_cents") or 0)
        label = f"{qty}x {name}"
        if is_receipt:
            _escpos_line(out, _pad_columns(label, _fmt_money(qty * unit)))
        else:
            _escpos_line(out, label[:WIDTH])
        notes = (ln.get("notes") or "").strip()
        if notes:
            _escpos_line(out, f"  {notes}"[:WIDTH])

    if is_receipt:
        _escpos_line(out, sep)
        _escpos_emphasis(out, True)
        _escpos_size(out, double=True)
        _escpos_line(out, _pad_columns("TOTAL", _fmt_money(total_cents)))
        _escpos_size(out, double=False)
        _escpos_emphasis(out, False)
        tse = payload.get("tse") if isinstance(payload.get("tse"), dict) else None
        if tse:
            _escpos_line(out, sep)
            _escpos_line(out, "TSE (KassenSichV)")
            _escpos_line(out, f"Serial: {tse.get('tse_serial') or '-'}"[:WIDTH])
            _escpos_line(out, f"SigCounter: {tse.get('signature_counter')}"[:WIDTH])
            _escpos_line(out, f"Time: {tse.get('time_start') or '-'}"[:WIDTH])
        if disclaimer:
            _escpos_line(out, sep)
            for part in disclaimer.split("\n"):
                _escpos_line(out, part[:WIDTH])

    _escpos_cut(out)
    return bytes(out)


def render_job_escpos(payload: dict) -> bytes:
    """Prefer structured payload; fall back to plain_text ESC/POS."""
    if not isinstance(payload, dict):
        return render_escpos("")
    if payload.get("business_name") or payload.get("lines") or payload.get("order_id") is not None:
        return render_payload_escpos(payload)
    plain = payload.get("plain_text") or ""
    if not plain and payload.get("lines"):
        lines = [f"{ln.get('quantity', 1)}x {ln.get('name', '')}" for ln in payload["lines"]]
        plain = "\n".join(lines) + "\n"
    return render_escpos(plain)


def resolve_printer(role: str) -> tuple[str, int]:
    role = (role or "receipt").lower()
    if role == "kitchen":
        host = _env("KITCHEN_PRINTER_HOST", _env("RECEIPT_PRINTER_HOST", "127.0.0.1"))
        port = int(_env("KITCHEN_PRINTER_PORT", _env("RECEIPT_PRINTER_PORT", "9100")) or "9100")
    else:
        host = _env("RECEIPT_PRINTER_HOST", _env("KITCHEN_PRINTER_HOST", "127.0.0.1"))
        port = int(_env("RECEIPT_PRINTER_PORT", _env("KITCHEN_PRINTER_PORT", "9100")) or "9100")
    return host, port


def _printer_source(role: str) -> str:
    """Where the host for this role came from (env name or default)."""
    role = (role or "receipt").lower()
    if role == "kitchen":
        if _env("KITCHEN_PRINTER_HOST"):
            return "KITCHEN_PRINTER_HOST"
        if _env("RECEIPT_PRINTER_HOST"):
            return "RECEIPT_PRINTER_HOST (fallback)"
        return "default 127.0.0.1"
    if _env("RECEIPT_PRINTER_HOST"):
        return "RECEIPT_PRINTER_HOST"
    if _env("KITCHEN_PRINTER_HOST"):
        return "KITCHEN_PRINTER_HOST (fallback)"
    return "default 127.0.0.1"


def probe_printer_model(host: str, port: int) -> str:
    """
    Best-effort model probe over raw TCP :9100 (Epson-style GS I).

    Many printers ignore this or do not reply on JetDirect. Returns a short
    label; never raises.
    """
    try:
        with socket.create_connection((host, port), timeout=2.0) as sock:
            sock.settimeout(1.2)
            # GS I 1 = printer model ID (Epson ESC/POS family)
            sock.sendall(GS + b"I\x01")
            chunks: list[bytes] = []
            try:
                while True:
                    block = sock.recv(128)
                    if not block:
                        break
                    chunks.append(block)
                    if len(b"".join(chunks)) > 256:
                        break
            except socket.timeout:
                pass
            raw = b"".join(chunks)
            if not raw:
                return "no-reply (common on raw :9100)"
            text = raw.split(b"\x00")[0].decode("ascii", errors="replace").strip()
            if text:
                return text[:80]
            return f"raw:{raw[:24]!r}"
    except OSError as exc:
        return f"unreachable ({exc})"


def log_printer_config(*, dry_run: bool) -> None:
    """Print resolved kitchen/receipt targets at startup (LAN env, not cloud DB)."""
    kitchen_host, kitchen_port = resolve_printer("kitchen")
    receipt_host, receipt_port = resolve_printer("receipt")
    print(
        "[printers] kitchen="
        f"{kitchen_host}:{kitchen_port} ({_printer_source('kitchen')})",
        flush=True,
    )
    print(
        "[printers] receipt="
        f"{receipt_host}:{receipt_port} ({_printer_source('receipt')})",
        flush=True,
    )
    if dry_run:
        print(
            "[printers] PRINT_AGENT_DRY_RUN=1 — jobs write tmp/print-agent-last.bin "
            "(TCP to the hosts above is skipped)",
            flush=True,
        )
        print(
            "[printers] model probe skipped in dry-run "
            "(raw :9100 has no reliable auto-detect on all brands)",
            flush=True,
        )
    else:
        print(
            "[printers] IPs come from this machine's env "
            "(KITCHEN_PRINTER_HOST / RECEIPT_PRINTER_HOST), not from the cloud DB.",
            flush=True,
        )
        seen: set[tuple[str, int]] = set()
        for role, host, port in (
            ("kitchen", kitchen_host, kitchen_port),
            ("receipt", receipt_host, receipt_port),
        ):
            key = (host, port)
            if key in seen:
                continue
            seen.add(key)
            model = probe_printer_model(host, port)
            print(f"[printers] probe {role} {host}:{port} -> {model}", flush=True)


def send_to_printer(role: str, data: bytes, *, dry_run: bool) -> None:
    if dry_run:
        out_dir = Path(__file__).resolve().parents[2] / "tmp"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "print-agent-last.bin"
        path.write_bytes(data)
        text_path = out_dir / "print-agent-last.txt"
        # Strip ESC/POS control for human-readable preview
        preview = data.decode("cp437", errors="replace")
        text_path.write_text(preview, encoding="utf-8")
        print(f"[dry-run] wrote {path} ({len(data)} bytes)", flush=True)
        return
    host, port = resolve_printer(role)
    with socket.create_connection((host, port), timeout=10) as sock:
        sock.sendall(data)
    print(f"[ok] sent {len(data)} bytes to {host}:{port} role={role}", flush=True)


def process_job(token: str, base: str, job: dict, *, dry_run: bool) -> None:
    job_id = job["id"]
    role = job.get("printer_role") or job.get("job_type") or "receipt"
    payload = job.get("payload") or {}
    if not isinstance(payload, dict):
        payload = {}
    data = render_job_escpos(payload)
    try:
        send_to_printer(role, data, dry_run=dry_run)
        _request(
            "POST",
            f"{base}/print-agent/jobs/{job_id}/complete",
            token,
            {"status": "done"},
        )
        print(f"[done] job {job_id}", flush=True)
    except Exception as exc:
        print(f"[fail] job {job_id}: {exc}", flush=True)
        try:
            _request(
                "POST",
                f"{base}/print-agent/jobs/{job_id}/complete",
                token,
                {"status": "failed", "error_message": str(exc)[:480]},
            )
        except Exception as ack_exc:
            print(f"[warn] could not ack failure for job {job_id}: {ack_exc}", flush=True)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if any(a in ("-h", "--help", "/?") for a in args):
        _print_usage()
        return 0
    if args:
        print(
            f"Unknown argument(s): {' '.join(args)}. Use -h for help.",
            file=sys.stderr,
        )
        return 2

    token = _env("PRINT_AGENT_TOKEN")
    if not token:
        _print_usage(missing_token=True)
        return 2
    base = _api_base()
    dry_run = _truthy(_env("PRINT_AGENT_DRY_RUN", "0"))
    poll = float(_env("PRINT_AGENT_POLL_SEC", "2") or "2")
    print(f"print-agent starting base={base} dry_run={dry_run} poll={poll}s", flush=True)
    log_printer_config(dry_run=dry_run)
    while True:
        try:
            _request("POST", f"{base}/print-agent/heartbeat", token, {})
            jobs = _request("GET", f"{base}/print-agent/jobs?limit=10", token)
            if isinstance(jobs, list):
                for job in jobs:
                    process_job(token, base, job, dry_run=dry_run)
        except Exception as exc:
            print(f"[poll-error] {exc}", flush=True)
        time.sleep(max(0.5, poll))


if __name__ == "__main__":
    raise SystemExit(main())
