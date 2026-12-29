#!/usr/bin/env python3
"""Guided setup, read-only doctor, and safe teardown for the External Launcher.

Usage:
  python3 server/setup.py                 # interactive setup wizard
  python3 server/setup.py doctor          # read-only health check (--json supported)
  python3 server/setup.py teardown        # disable home watcher and show restore steps

Keeps all credentials inside server/keys/ (mode 0700/0600) and never passes
keystore passwords on command-line arguments.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
DEFAULT_KEYS_DIR = HERE / "keys"
DEFAULT_CONFIG_PATH = HERE / "config.json"
DEFAULT_ENV_PATH = REPO_ROOT / ".env"
VALID_HOME_VIEWS = ("next", "minimal", "canvas", "arcglass")
MQTT_PORT = 36669


def find_python_with_paho(server_dir: Path = HERE) -> str | None:
    """Return a Python executable that can import paho.mqtt, or None."""
    candidates = [sys.executable]
    venv_py = server_dir / "venv" / "bin" / "python"
    if venv_py.is_file() and str(venv_py) not in candidates:
        candidates.append(str(venv_py))
    for py in candidates:
        try:
            proc = subprocess.run(
                [py, "-c", "import paho.mqtt.client"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                return py
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def probe_tcp(host: str, port: int, timeout: float = 1.0) -> bool:
    """Probe a TCP port without ICMP ping (VIDAA firmware disables ICMP)."""
    if not host:
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def detect_lan_ip(target_host: str = "") -> str:
    """Best-effort local LAN IPv4 address used to reach target_host."""
    probe_target = target_host or "192.0.2.1"
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((probe_target, 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return "<host-ip>"


def inspect_certificates(keys_dir: Path) -> dict:
    """Inspect server/keys/ for modern PEMs, legacy PEMs, or unextracted .p12."""
    modern_cert = keys_dir / "vidaa_cert.pem"
    modern_key = keys_dir / "vidaa_key.pem"
    legacy_cert = keys_dir / "rcm_certchain_pem.cer"
    legacy_key = keys_dir / "rcm_pem_privkey.pkcs8"
    p12_candidates = [
        p for p in (keys_dir / "client_mobile_android.p12", keys_dir / "El.p12")
        if p.is_file()
    ]
    if modern_cert.is_file() and modern_key.is_file():
        return {"status": "ok", "kind": "modern", "detail": "2024 client cert + key present"}
    if legacy_cert.is_file() and legacy_key.is_file():
        return {"status": "ok", "kind": "legacy", "detail": "2018 legacy cert + key present"}
    if p12_candidates:
        return {
            "status": "warn",
            "kind": "p12-unextracted",
            "p12": str(p12_candidates[0]),
            "detail": f"Found {p12_candidates[0].name}; extract PEMs with setup wizard or openssl",
        }
    return {
        "status": "fail",
        "kind": "missing",
        "detail": "Missing server/keys/vidaa_cert.pem and vidaa_key.pem",
    }


def extract_p12_keystore(p12_path: Path, keys_dir: Path, password: str) -> tuple[Path, Path]:
    """Extract vidaa_cert.pem and vidaa_key.pem using OpenSSL 3 (-legacy) via stdin."""
    openssl = shutil.which("openssl")
    if not openssl:
        raise RuntimeError("openssl not found on PATH")
    if not p12_path.is_file():
        raise FileNotFoundError(f"Keystore not found: {p12_path}")

    keys_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(keys_dir, 0o700)
    cert_out = keys_dir / "vidaa_cert.pem"
    key_out = keys_dir / "vidaa_key.pem"
    pw_bytes = (password + "\n").encode("utf-8")

    old_umask = os.umask(0o077)
    try:
        for flags, dest in (
            (["-clcerts", "-nokeys"], cert_out),
            (["-nocerts", "-nodes"], key_out),
        ):
            tmp_fd, tmp_name = tempfile.mkstemp(prefix=".alvidaa-pem-", dir=str(keys_dir))
            os.close(tmp_fd)
            try:
                proc = subprocess.run(
                    [
                        openssl, "pkcs12", "-legacy",
                        "-in", str(p12_path),
                        "-passin", "stdin",
                        *flags,
                        "-out", tmp_name,
                    ],
                    input=pw_bytes,
                    capture_output=True,
                    check=False,
                )
                if proc.returncode != 0:
                    err = proc.stderr.decode("utf-8", errors="replace").strip()
                    raise RuntimeError(f"openssl pkcs12 failed for {dest.name}: {err or proc.returncode}")
                os.chmod(tmp_name, 0o600)
                os.replace(tmp_name, dest)
            except BaseException:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise
    finally:
        os.umask(old_umask)
    return cert_out, key_out


def validate_config(config_path: Path) -> dict:
    """Validate server/config.json without modifying it."""
    if not config_path.is_file():
        return {"status": "warn", "detail": f"{config_path.name} not found (defaults will apply)"}
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"status": "fail", "detail": f"Invalid JSON in {config_path.name}: {exc}"}
    if not isinstance(cfg, dict):
        return {"status": "fail", "detail": f"{config_path.name} root must be a JSON object"}

    warnings = []
    home_view = cfg.get("homeView")
    if home_view is not None and home_view not in VALID_HOME_VIEWS:
        return {
            "status": "fail",
            "detail": f"Invalid homeView={home_view!r}; expected one of {', '.join(VALID_HOME_VIEWS)}",
        }
    only = cfg.get("only") or []
    hidden = cfg.get("hidden") or []
    if only and hidden:
        warnings.append("both 'only' and 'hidden' are set ('only' takes precedence)")
    watcher = cfg.get("watcher") if isinstance(cfg.get("watcher"), dict) else {}
    watcher_enabled = bool(watcher.get("enabled", False))
    view_label = home_view or "next"
    detail = f"valid (homeView={view_label}, watcher.enabled={str(watcher_enabled).lower()})"
    if warnings:
        return {"status": "warn", "detail": f"{detail}; {'; '.join(warnings)}", "config": cfg}
    return {"status": "ok", "detail": detail, "config": cfg}


def atomic_write_json(path: Path, data: dict, mode: int = 0o644, backup: bool = True) -> None:
    """Write JSON atomically via temp file + rename, keeping a one-time .bak backup."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if backup and path.is_file():
        bak = path.with_suffix(path.suffix + ".bak")
        if not bak.exists():
            shutil.copy2(path, bak)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def write_env_file(
    env_path: Path,
    tv_host: str,
    tv_mac: str = "",
    tv_brand: str = "auto",
    tv_mac_case: str = "auto",
    port: int = 8765,
) -> None:
    """Write a local gitignored .env file with mode 0600 for Docker Compose."""
    lines = [
        "# Generated by server/setup.py (gitignored — never commit)",
        f"TV_HOST={tv_host}",
        f"TV_MAC={tv_mac}",
        f"TV_BRAND={tv_brand}",
        f"TV_MAC_CASE={tv_mac_case}",
        f"ALVIDAA_PORT={port}",
        "",
    ]
    old_umask = os.umask(0o077)
    try:
        fd, tmp_name = tempfile.mkstemp(prefix=".env.", dir=str(env_path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines))
            os.chmod(tmp_name, 0o600)
            os.replace(tmp_name, env_path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
    finally:
        os.umask(old_umask)


def fetch_local_status(port: int, timeout: float = 1.0) -> dict | None:
    """Query a locally running External Launcher server's /api/status if reachable."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=timeout) as resp:
            return json.loads(resp.read(65536).decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None


def run_doctor(
    keys_dir: Path = DEFAULT_KEYS_DIR,
    config_path: Path = DEFAULT_CONFIG_PATH,
    tv_host: str = "",
    port: int = 8765,
    probe_network: bool = True,
) -> dict:
    """Run read-only preflight and runtime checks for the External Launcher."""
    checks = []

    py_ok = sys.version_info >= (3, 9)
    checks.append({
        "name": "python",
        "status": "ok" if py_ok else "fail",
        "detail": f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
    })

    paho_py = find_python_with_paho(config_path.parent if config_path.parent.is_dir() else HERE)
    checks.append({
        "name": "paho_mqtt",
        "status": "ok" if paho_py else "fail",
        "detail": f"available via {paho_py}" if paho_py else "missing (install with server/venv/bin/pip install -r server/requirements.txt)",
    })

    openssl = shutil.which("openssl")
    checks.append({
        "name": "openssl",
        "status": "ok" if openssl else "warn",
        "detail": openssl if openssl else "not found on PATH (needed only to convert .p12 keystores)",
    })

    if keys_dir.is_dir():
        mode = stat.S_IMODE(keys_dir.stat().st_mode)
        if mode & 0o077:
            checks.append({
                "name": "keys_dir",
                "status": "warn",
                "detail": f"{keys_dir} has mode {oct(mode)} (recommend chmod 700)",
            })
        else:
            checks.append({
                "name": "keys_dir",
                "status": "ok",
                "detail": f"{keys_dir} exists (mode {oct(mode)})",
            })
    else:
        checks.append({
            "name": "keys_dir",
            "status": "warn",
            "detail": f"{keys_dir} does not exist yet (will be created by setup)",
        })

    cert_info = inspect_certificates(keys_dir)
    checks.append({
        "name": "certificates",
        "status": cert_info["status"],
        "detail": cert_info["detail"],
    })

    tokens_path = keys_dir / "tokens.json"
    if tokens_path.is_file():
        try:
            tok = json.loads(tokens_path.read_text(encoding="utf-8"))
            if isinstance(tok, dict) and tok.get("accesstoken"):
                prof = tok.get("_profile", "unknown")
                brand = tok.get("brand", "his")
                checks.append({
                    "name": "tokens",
                    "status": "ok",
                    "detail": f"paired (profile={prof}, brand={brand})",
                })
            else:
                checks.append({
                    "name": "tokens",
                    "status": "warn",
                    "detail": "tokens.json exists but has no accesstoken; re-run pair.py",
                })
        except (OSError, ValueError) as exc:
            checks.append({
                "name": "tokens",
                "status": "fail",
                "detail": f"tokens.json unreadable: {exc}",
            })
    else:
        checks.append({
            "name": "tokens",
            "status": "warn",
            "detail": "not paired yet (run python3 server/setup.py or server/pair.py)",
        })

    cfg_info = validate_config(config_path)
    checks.append({
        "name": "config",
        "status": cfg_info["status"],
        "detail": cfg_info["detail"],
    })

    if probe_network and tv_host:
        reachable = probe_tcp(tv_host, MQTT_PORT, timeout=1.5)
        checks.append({
            "name": "tv_mqtt",
            "status": "ok" if reachable else "fail",
            "detail": f"{tv_host}:{MQTT_PORT} reachable" if reachable else f"{tv_host}:{MQTT_PORT} unreachable (is the TV awake on LAN?)",
        })

    if probe_network:
        live = fetch_local_status(port)
        if live:
            mqtt_up = bool((live.get("mqtt") or {}).get("connected"))
            checks.append({
                "name": "server_http",
                "status": "ok" if mqtt_up else "warn",
                "detail": f"running on :{port} (mqtt.connected={str(mqtt_up).lower()})",
            })
        else:
            checks.append({
                "name": "server_http",
                "status": "ok",
                "detail": f"not currently running on :{port} (port available to start)",
            })

    ok = all(c["status"] != "fail" for c in checks)
    return {"ok": ok, "checks": checks}


def run_teardown(config_path: Path = DEFAULT_CONFIG_PATH) -> dict:
    """Disable watcher.enabled in server/config.json so stock Home stays visible."""
    cfg = {}
    if config_path.is_file():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(cfg, dict):
            raise ValueError(f"{config_path} root must be a JSON object")
    watcher = cfg.get("watcher") if isinstance(cfg.get("watcher"), dict) else {}
    previous = bool(watcher.get("enabled", False))
    watcher["enabled"] = False
    cfg["watcher"] = watcher
    atomic_write_json(config_path, cfg, mode=0o644, backup=True)
    return {
        "ok": True,
        "configPath": str(config_path),
        "previousWatcherEnabled": previous,
        "watcherEnabled": False,
    }


def _prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        ans = input(f"{label}{suffix}: ").strip()
    except EOFError:
        return default
    return ans or default


def _prompt_yes_no(label: str, default: bool = False) -> bool:
    hint = "Y/n" if default else "y/N"
    try:
        ans = input(f"{label} [{hint}]: ").strip().lower()
    except EOFError:
        return default
    if not ans:
        return default
    return ans in ("y", "yes")


def run_wizard(args: argparse.Namespace) -> int:
    """Interactive end-to-end onboarding wizard for the External Launcher."""
    keys_dir = Path(args.keys_dir)
    config_path = Path(args.config)
    env_path = Path(args.env_file)

    print("alvidaa External Launcher setup")
    print("================================")
    print("This wizard configures the no-root LAN server without modifying TV firmware.\n")

    keys_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(keys_dir, 0o700)

    # 1. Dependency check
    paho_py = find_python_with_paho(HERE)
    if not paho_py:
        print("[warn] paho-mqtt is not installed in this Python or server/venv.")
        print("       Install it first or use Docker Compose (`docker compose --profile setup run --rm pair`):")
        print("       cd server && python3 -m venv venv && ./venv/bin/python -m pip install -r requirements.txt\n")
    else:
        print(f"[ok]   Python + paho-mqtt ready ({paho_py})")

    # 2. Certificates
    cert_info = inspect_certificates(keys_dir)
    if cert_info["status"] == "ok":
        print(f"[ok]   Certificates ready ({cert_info['detail']})")
    else:
        print(f"[{cert_info['status']}] {cert_info['detail']}")
        default_p12 = cert_info.get("p12", "")
        if _prompt_yes_no("Extract client certificate from a VIDAA .p12 keystore now?", default=bool(default_p12)):
            p12_str = _prompt("Path to client_mobile_android.p12 (or El.p12)", default_p12)
            if p12_str:
                pw = getpass.getpass("Keystore import password (input hidden): ")
                try:
                    cert_out, key_out = extract_p12_keystore(Path(p12_str).expanduser(), keys_dir, pw)
                    print(f"[ok]   Extracted {cert_out.name} and {key_out.name} (mode 0600)")
                except Exception as exc:
                    print(f"[fail] Certificate extraction failed: {exc}", file=sys.stderr)
                    return 1
        else:
            print("       Skipping cert extraction for now. See docs/launcher/EXTERNAL-LAUNCHER.md.\n")

    # 3. TV IP + reachability + brand detection
    default_host = args.tv or os.environ.get("TV_HOST") or os.environ.get("HISENSE_HOST") or ""
    tv_host = _prompt("TV LAN IP address", default_host)
    if not tv_host:
        print("[fail] TV LAN IP is required.", file=sys.stderr)
        return 1

    if probe_tcp(tv_host, MQTT_PORT, timeout=2.0):
        print(f"[ok]   TV MQTT port {tv_host}:{MQTT_PORT} is reachable")
    else:
        print(f"[warn] Could not reach {tv_host}:{MQTT_PORT}. Make sure the TV is powered on and on the same LAN.")

    detected_brand = "his"
    try:
        sys.path.insert(0, str(HERE))
        import pair as pair_mod  # type: ignore
        detected_brand = pair_mod.detect_brand(tv_host, timeout=2.0)
        print(f"[ok]   Detected UPnP/SSDP brand: {detected_brand}")
    except Exception:
        pass
    brand = _prompt("TV OEM brand (his, tos, tve, wel, or auto)", detected_brand)

    # 4. Pairing
    tv_mac = os.environ.get("TV_MAC", "")
    tokens_path = keys_dir / "tokens.json"
    need_pair = not tokens_path.is_file()
    if not need_pair:
        print(f"[ok]   Existing pairing found in {tokens_path}")
        need_pair = _prompt_yes_no("Re-pair the TV anyway?", default=False)
    if need_pair:
        if not paho_py:
            print("[warn] Skipping live pairing because paho-mqtt is not installed locally.")
            print("       Run `docker compose --profile setup run --rm pair` after writing .env.")
        else:
            tv_mac = _prompt("TV Wi-Fi MAC address (from TV About screen or fingerprint-full.html)", tv_mac)
            if tv_mac and _prompt_yes_no("Start PIN pairing now? (A 4-digit PIN will appear on the TV)", default=True):
                env = dict(os.environ, TV_MAC=tv_mac, TV_BRAND=brand, TV_MAC_CASE="auto")
                rc = subprocess.run(
                    [paho_py, str(HERE / "pair.py"), tv_host, "--brand", brand, "--mac-case", "auto"],
                    env=env,
                    check=False,
                ).returncode
                if rc != 0:
                    print(f"[fail] pair.py exited with status {rc}", file=sys.stderr)
                    return rc

    # 5. Launcher view & port
    cfg_state = validate_config(config_path)
    cfg = dict(cfg_state.get("config") or {})
    cur_view = cfg.get("homeView", "next")
    home_view = _prompt(f"Launcher view ({'/'.join(VALID_HOME_VIEWS)})", cur_view)
    if home_view not in VALID_HOME_VIEWS:
        print(f"[warn] Unknown view {home_view!r}; keeping {cur_view!r}")
        home_view = cur_view
    cfg["homeView"] = home_view
    watcher = cfg.get("watcher") if isinstance(cfg.get("watcher"), dict) else {}
    watcher.setdefault("enabled", False)
    watcher.setdefault("app", "Home")
    watcher.setdefault("interval", 3)
    watcher.setdefault("cooldown", 6)
    cfg["watcher"] = watcher

    port_str = _prompt("HTTP port for the launcher server", str(args.port))
    try:
        port = int(port_str)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        print(f"[fail] Invalid port: {port_str}", file=sys.stderr)
        return 1

    atomic_write_json(config_path, cfg, mode=0o644, backup=True)
    print(f"[ok]   Updated {config_path} (homeView={home_view}, watcher.enabled={str(watcher['enabled']).lower()})")

    if _prompt_yes_no(f"Write {env_path.name} (gitignored, mode 0600) for Docker Compose?", default=True):
        write_env_file(env_path, tv_host=tv_host, tv_mac=tv_mac, tv_brand=brand, port=port)
        print(f"[ok]   Wrote {env_path}")

    lan_ip = detect_lan_ip(tv_host)
    print("\nNext steps")
    print("----------")
    print("1. Start the server (pick one):")
    print("   - Docker Compose:  docker compose up -d")
    print(f"   - Local Python:    {(paho_py or './server/venv/bin/python')} server/vidaa_server.py {tv_host} {port}")
    print(f"2. On your TV browser, open:  http://{lan_ip}:{port}/")
    print("   Verify apps and HDMI inputs work before clicking 'Install as app'.")
    print("3. Once the tile works, set watcher.enabled=true in server/config.json (or via the gear icon).")
    print("4. To restore stock Home anytime:  python3 server/setup.py teardown  (or `docker compose down`)")
    return 0


def print_doctor(report: dict) -> None:
    for item in report["checks"]:
        tag = f"[{item['status']}]".ljust(7)
        print(f"{tag} {item['name']}: {item['detail']}")
    print("\nSummary:", "ready" if report["ok"] else "action required (see [fail] items above)")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Guided setup, diagnostics, and safe teardown for the alvidaa External Launcher."
    )
    sub = parser.add_subparsers(dest="command")

    for name, help_text in (
        ("wizard", "Run the interactive External Launcher setup wizard (default)"),
        ("doctor", "Run read-only preflight and runtime health checks"),
        ("teardown", "Disable home watcher in server/config.json and print restore steps"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--keys-dir", default=str(DEFAULT_KEYS_DIR), help="Path to server/keys directory")
        p.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="Path to server/config.json")
        if name in ("wizard", "doctor"):
            p.add_argument("--tv", default=os.environ.get("TV_HOST") or os.environ.get("HISENSE_HOST") or "",
                           help="TV LAN IP address")
            p.add_argument("--port", type=int, default=int(os.environ.get("ALVIDAA_PORT") or 8765),
                           help="Launcher HTTP port (default: 8765)")
        if name == "wizard":
            p.add_argument("--env-file", default=str(DEFAULT_ENV_PATH), help="Path to .env file for Docker Compose")
        if name == "doctor":
            p.add_argument("--json", action="store_true", help="Print machine-readable JSON output")
            p.add_argument("--offline", action="store_true", help="Skip live TCP/HTTP probes")

    args = parser.parse_args(argv)
    if not args.command:
        return parse_args(["wizard"])
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "doctor":
        report = run_doctor(
            keys_dir=Path(args.keys_dir),
            config_path=Path(args.config),
            tv_host=args.tv,
            port=args.port,
            probe_network=not args.offline,
        )
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print_doctor(report)
        return 0 if report["ok"] else 1

    if args.command == "teardown":
        res = run_teardown(config_path=Path(args.config))
        print(f"[ok]   Set watcher.enabled=false in {res['configPath']} "
              f"(was {str(res['previousWatcherEnabled']).lower()})")
        print("Next:  restart or stop the server (`docker compose down` or stop vidaa_server.py),")
        print("       then press Home on the TV remote to verify stock Home stays visible.")
        return 0

    return run_wizard(args)


if __name__ == "__main__":
    raise SystemExit(main())
