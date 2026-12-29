"""Offline unit tests for server/setup.py and server runtime env resolution."""
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from server import pair, setup, vidaa_server


class SetupTests(unittest.TestCase):
    def test_resolve_port_env_and_validation(self):
        self.assertEqual(vidaa_server._resolve_port(argv=["vidaa_server.py"], env={}), 8765)
        self.assertEqual(vidaa_server._resolve_port(argv=["vidaa_server.py"], env={"ALVIDAA_PORT": "8770"}), 8770)
        with self.assertRaises(ValueError):
            vidaa_server._resolve_port(argv=["vidaa_server.py"], env={"ALVIDAA_PORT": "70000"})

    def test_pair_parse_args_accepts_tv_host_env(self):
        old_h = os.environ.pop("HISENSE_HOST", None)
        old_t = os.environ.get("TV_HOST")
        try:
            os.environ["TV_HOST"] = "192.0.2.55"
            args = pair.parse_args([])
            self.assertEqual(args.host, "192.0.2.55")
        finally:
            if old_h is not None:
                os.environ["HISENSE_HOST"] = old_h
            if old_t is None:
                os.environ.pop("TV_HOST", None)
            else:
                os.environ["TV_HOST"] = old_t

    def test_inspect_certificates_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            keys = Path(tmp) / "keys"
            keys.mkdir()
            self.assertEqual(setup.inspect_certificates(keys)["status"], "fail")

            (keys / "client_mobile_android.p12").write_bytes(b"stub")
            p12_res = setup.inspect_certificates(keys)
            self.assertEqual(p12_res["status"], "warn")
            self.assertEqual(p12_res["kind"], "p12-unextracted")

            (keys / "vidaa_cert.pem").write_text("cert", encoding="utf-8")
            (keys / "vidaa_key.pem").write_text("key", encoding="utf-8")
            ok_res = setup.inspect_certificates(keys)
            self.assertEqual(ok_res["status"], "ok")
            self.assertEqual(ok_res["kind"], "modern")

    def test_validate_config_and_teardown(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps({
                "homeView": "minimal",
                "only": ["YouTube"],
                "hidden": ["Netflix"],
                "watcher": {"enabled": True, "app": "Home"},
            }), encoding="utf-8")

            res = setup.validate_config(cfg_path)
            self.assertEqual(res["status"], "warn")
            self.assertIn("only", res["detail"])

            td = setup.run_teardown(cfg_path)
            self.assertTrue(td["ok"])
            self.assertTrue(td["previousWatcherEnabled"])
            self.assertFalse(td["watcherEnabled"])
            updated = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertFalse(updated["watcher"]["enabled"])
            self.assertEqual(updated["homeView"], "minimal")
            self.assertTrue(cfg_path.with_suffix(".json.bak").is_file())

    def test_validate_config_rejects_bad_home_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg_path.write_text(json.dumps({"homeView": "../evil"}), encoding="utf-8")
            res = setup.validate_config(cfg_path)
            self.assertEqual(res["status"], "fail")

    def test_doctor_offline_ready_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            keys = Path(tmp) / "keys"
            keys.mkdir(mode=0o700)
            os.chmod(keys, 0o700)
            cfg = Path(tmp) / "config.json"
            cfg.write_text(json.dumps({"homeView": "next", "watcher": {"enabled": False}}), encoding="utf-8")

            missing = setup.run_doctor(keys_dir=keys, config_path=cfg, probe_network=False)
            self.assertFalse(missing["ok"])
            by_name = {c["name"]: c for c in missing["checks"]}
            self.assertEqual(by_name["certificates"]["status"], "fail")

            (keys / "vidaa_cert.pem").write_text("cert", encoding="utf-8")
            (keys / "vidaa_key.pem").write_text("key", encoding="utf-8")
            (keys / "tokens.json").write_text(json.dumps({
                "accesstoken": "tok",
                "_profile": "modern",
                "brand": "his",
            }), encoding="utf-8")
            ready = setup.run_doctor(keys_dir=keys, config_path=cfg, probe_network=False)
            by_name = {c["name"]: c for c in ready["checks"]}
            self.assertEqual(by_name["certificates"]["status"], "ok")
            self.assertEqual(by_name["tokens"]["status"], "ok")
            self.assertEqual(by_name["config"]["status"], "ok")
            self.assertEqual(by_name["keys_dir"]["status"], "ok")

    def test_write_env_file_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            env_path = Path(tmp) / ".env"
            setup.write_env_file(env_path, tv_host="192.0.2.10", tv_mac="AA:BB:CC:DD:EE:FF", port=8770)
            mode = stat.S_IMODE(env_path.stat().st_mode)
            self.assertEqual(mode, 0o600)
            text = env_path.read_text(encoding="utf-8")
            self.assertIn("TV_HOST=192.0.2.10", text)
            self.assertIn("ALVIDAA_PORT=8770", text)

    def test_extract_p12_roundtrip_with_openssl(self):
        if not setup.shutil.which("openssl"):
            self.skipTest("openssl not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            key_src = root / "src.key"
            cert_src = root / "src.crt"
            p12 = root / "client_mobile_android.p12"
            keys = root / "keys"
            pw = "test-pass-1234"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                 "-keyout", str(key_src), "-out", str(cert_src),
                 "-days", "1", "-subj", "/CN=alvidaa-test"],
                check=True, capture_output=True,
            )
            subprocess.run(
                ["openssl", "pkcs12", "-export", "-legacy",
                 "-inkey", str(key_src), "-in", str(cert_src),
                 "-out", str(p12), "-passout", f"pass:{pw}"],
                check=True, capture_output=True,
            )
            cert_out, key_out = setup.extract_p12_keystore(p12, keys, pw)
            self.assertTrue(cert_out.is_file())
            self.assertTrue(key_out.is_file())
            self.assertEqual(stat.S_IMODE(key_out.stat().st_mode), 0o600)
            self.assertIn("BEGIN CERTIFICATE", cert_out.read_text(encoding="utf-8"))
            self.assertIn("PRIVATE KEY", key_out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
