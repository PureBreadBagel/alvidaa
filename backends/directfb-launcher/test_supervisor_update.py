#!/usr/bin/env python3
"""Offline end-to-end tests of the on-TV update: the compiled supervisor, a local release server, real signatures."""

from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import functools
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import tarfile
import tempfile
import threading
import time
import unittest

HERE = Path(__file__).resolve().parent
BUNDLE = 'alvidaa-directfb-armv7.tar.gz'

STOCK_C = r'''
#include <unistd.h>
int main(void) { for (;;) pause(); }
'''

# Speaks the session handshake, then sends whatever the test writes to <state>/ask.
UI_C = r'''
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <string.h>
#include <unistd.h>
static volatile sig_atomic_t stop = 0;
static void on_term(int s) { (void)s; stop = 1; }
static void say(const char *s) { if (write(3, s, strlen(s)) < 0) stop = 1; }
const char version[] = VERSION;
int main(void) {
    char grant[13]; size_t got = 0;
    signal(SIGTERM, on_term);
    if (!strcmp(version, "crashes")) return 9;
    say("{\"stage\":\"replacement-ready\"}\n");
    while (got < sizeof grant) { ssize_t n = read(4, grant + got, sizeof grant - got); if (n <= 0) return 1; got += (size_t)n; }
    say("{\"stage\":\"registration-returned\",\"result\":0}\n");
    say("{\"stage\":\"first-frame\"}\n");
    if (!strcmp(version, "stops")) { usleep(300000); return 9; }
    while (!stop) {
        char ask[64]; int fd = openat(10, "ask", O_RDONLY);
        if (fd >= 0) { ssize_t n = read(fd, ask, sizeof ask - 1); close(fd); unlinkat(10, "ask", 0); if (n > 0) { ask[n] = 0; say(ask); } }
        struct pollfd p = {4, POLLIN, 0};
        if (poll(&p, 1, 50) > 0) { char beat[64]; if (read(4, beat, sizeof beat) <= 0) return 0; }
    }
    return 0;
}
'''

BUSYBOX = '''#!/bin/sh
applet=$1; shift
case $applet in
    wget) exec curl -fsSL -o "$3" "$4" ;;
    *) exec "$applet" "$@" ;;
esac
'''


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


class SupervisorUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.td = tempfile.TemporaryDirectory(prefix='alvidaa-update-')
        cls.root = root = Path(cls.td.name)
        (root / 'ui.c').write_text(UI_C)
        (root / 'stock.c').write_text(STOCK_C)
        jobs = [['g++', '-std=c++11', '-O1', '-Wall', '-Wextra', '-Werror', str(HERE / 'supervisor/supervisor_main.cpp'),
                 '-o', str(root / 'supervisor')], ['gcc', str(root / 'stock.c'), '-o', str(root / 'stock')]]
        jobs += [['gcc', f'-DVERSION="{v}"', str(root / 'ui.c'), '-o', str(root / f'ui-{v}')]
                 for v in ('one', 'two', 'crashes', 'stops')]
        running = [subprocess.Popen(job) for job in jobs]
        if any([job.wait(timeout=90) for job in running]):
            raise RuntimeError('compile failed')
        for name in ('main', 'backup', 'stranger'):
            subprocess.run(['openssl', 'genpkey', '-algorithm', 'EC', '-pkeyopt', 'ec_paramgen_curve:P-256',
                            '-out', str(root / f'{name}.key')], check=True, capture_output=True)
            subprocess.run(['openssl', 'pkey', '-in', str(root / f'{name}.key'), '-pubout',
                            '-out', str(root / f'{name}.pub')], check=True, capture_output=True)
        cls.openssl = shutil.which('openssl')

    @classmethod
    def tearDownClass(cls) -> None:
        cls.td.cleanup()

    def setUp(self) -> None:
        self.dir = d = self.root / self._testMethodName
        self.install, self.www = d / 'directfb', d / 'www'
        for path in ('app_root/configs', 'app_root/shadow1', 'app_root/shadow2', 'run', 'www/latest/download',
                     'directfb/bin', 'directfb/release-keys', 'directfb/assets', 'directfb/state', 'directfb/runtime'):
            (d / path).mkdir(parents=True)
        for path in ('run', 'directfb/state', 'directfb/runtime'):
            (d / path).chmod(0o700)
        app = d / 'app_root'
        (app / 'configs/42_config.json').write_text('{"app":"plex"}')
        (app / 'AllAppsData').write_text(json.dumps({'columns': [{'tiles': [{
            'appInfo': {'unifiedAppName': '42', 'url': 'https://app.plex.tv/tv-vidaa', 'openMode': '98', 'packaged': 0,
                        'configUrlDownload': 0}, 'showInfo': {'title': 'Plex'}}]}]}))
        for name in ('appconfig_index.json', 'appinfo.json'):
            (app / name).write_text('[]')
        self.stock = d / 'stock'
        shutil.copy(self.root / 'stock', self.stock)
        for name, text in (('startgui.sh', f'#!/bin/sh\nexec {self.stock}\n'),
                           ('secure_exec', '#!/bin/sh\nshift\nexec "$1"\n'), ('busybox', BUSYBOX)):
            (d / name).write_text(text)
            (d / name).chmod(0o755)
        (d / 'boot_id').write_text('boot-1\n')

        server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(QuietHandler, directory=str(self.www)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.log = d / 'supervisor.log'
        runtime = self.install / 'runtime'
        self.args = ['--ui', self.install / 'bin/alvidaa-ui', '--assets', self.install / 'assets',
                     '--state', self.install / 'state', '--boot-state', runtime, '--runtime-dir', d / 'run',
                     '--stop-file', self.install / 'disabled', '--pid-file', runtime / 'supervisor.pid',
                     '--test-boot-id', d / 'boot_id', '--test-startgui', d / 'startgui.sh',
                     '--test-secure-exec', d / 'secure_exec', '--test-hisense-exe', self.stock,
                     '--test-sim-mount', d / 'sim.mount', '--test-app-root', app, '--test-relaxed',
                     '--heartbeat-ms', '150', '--catalog-refresh-ms', '200',
                     '--stock-wait-explicit-ms', '200', '--stock-wait-total-ms', '5000',
                     '--test-update', f'http://127.0.0.1:{server.server_port}', d / 'busybox', self.openssl,
                     self.log, '8000', '1000']
        self.args = [str(a) for a in self.args]
        self._install_version_one()

    def _kill_all(self) -> None:
        for _ in range(3):
            for proc in Path('/proc').glob('[0-9]*'):
                try:
                    if os.readlink(proc / 'exe').startswith(str(self.dir)):
                        os.kill(int(proc.name), signal.SIGKILL)
                except OSError:
                    pass
            time.sleep(0.05)

    def _boot_script(self, note: str) -> bytes:
        quoted = ' '.join(f"'{a}'" for a in self.args)
        return (f'#!/bin/sh\n# {note}\n[ -f {self.install}/enabled ] || exit 0\n'
                f'exec {self.install}/bin/alvidaa-supervisor --run {quoted} >>{self.log} 2>&1\n').encode()

    def _install_version_one(self) -> None:
        shutil.copy(self.root / 'supervisor', self.install / 'bin/alvidaa-supervisor')
        shutil.copy(self.root / 'ui-one', self.install / 'bin/alvidaa-ui')
        (self.install / 'boot.sh').write_bytes(self._boot_script('one'))
        (self.install / 'assets/old.rgba').write_bytes(b'old')
        (self.install / 'model-profile.json').write_text('{}')
        for name in ('main', 'backup'):
            shutil.copy(self.root / f'{name}.pub', self.install / 'release-keys')
        files = [p for p in self.install.rglob('*') if p.is_file()]
        (self.install / 'manifest.json').write_text(json.dumps({
            'schema': 1, 'installDir': str(self.install), 'release': 'v4.3', 'hook': {'target': '/hook'},
            'files': [{'tvPath': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in files]}))
        (self.install / 'enabled').write_text('enabled\n')

    def _publish(self, tag: str = 'v4.4', ui: str = 'two', key: str = 'main', without: str = '') -> Path:
        members = {'ui/native-replacement-fmtv': (self.root / f'ui-{ui}').read_bytes(), 'ui/build.json': b'{}',
                   'supervisor/alvidaa-supervisor': (self.root / 'supervisor').read_bytes() + b'\0two',
                   'supervisor/boot.sh': self._boot_script('two'), 'assets/new.rgba': b'new',
                   'supervisor/release-keys/main.pub': (self.root / 'main.pub').read_bytes(),
                   'supervisor/release-keys/backup.pub': (self.root / 'backup.pub').read_bytes()}
        members.pop(without, None)
        listing = {'schema': 1, 'files': [{'path': p, 'bytes': len(b), 'sha256': sha(b)} for p, b in members.items()]}
        folder = self.www / 'download' / tag
        folder.mkdir(parents=True, exist_ok=True)
        with tarfile.open(folder / BUNDLE, 'w:gz') as tf:
            for name, data in {'bundle.json': json.dumps(listing).encode(), **members}.items():
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(data), 0o600
                tf.addfile(info, io.BytesIO(data))
        manifest = self.www / 'latest/download/alvidaa-release.json'
        manifest.write_text(json.dumps({'schema': 1, 'release': tag, 'files': {BUNDLE: sha((folder / BUNDLE).read_bytes())}}))
        subprocess.run([self.openssl, 'dgst', '-sha256', '-sign', str(self.root / f'{key}.key'),
                        '-out', f'{manifest}.sig', str(manifest)], check=True)
        return folder / BUNDLE

    def _wait(self, what: str, ready, seconds: float = 25):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            value = ready()
            if value:
                return value
            time.sleep(0.05)
        self.fail(f'Timed out waiting for {what}: {self._shown()}\n{self.log.read_text()[-3000:]}')

    def _shown(self) -> dict:
        """What the UI is told."""
        try:
            return json.loads((self.install / 'state/update.json').read_text())
        except FileNotFoundError:
            return {}

    def _supervisor_pid(self) -> int:
        try:
            pid = json.loads((self.install / 'runtime/supervisor.pid').read_text())['pid']
            os.kill(pid, 0)
            return pid
        except (OSError, ValueError):
            return 0

    def _start(self) -> None:
        for command in ([str(self.stock)], ['sh', str(self.install / 'boot.sh')]):
            child = subprocess.Popen(command, start_new_session=True)
            self.addCleanup(child.wait)
        self.addCleanup(self._kill_all)
        self._wait('the first version', lambda: self.log.exists() and '"stage":"first-frame"' in self.log.read_text())

    def _ask(self, what: str) -> None:
        tmp = self.install / 'state/ask.tmp'
        tmp.write_text(json.dumps({'stage': what}) + '\n')
        tmp.rename(self.install / 'state/ask')

    def _tree(self) -> dict:
        return {str(p.relative_to(self.install)): (oct(p.stat().st_mode & 0o777), sha(p.read_bytes()))
                for top in ('bin', 'assets', 'release-keys', 'boot.sh', 'manifest.json', 'enabled', 'model-profile.json')
                for p in ([self.install / top] if (self.install / top).is_file() else sorted((self.install / top).rglob('*')))}

    def _assert_clean(self) -> None:
        for name in ('staged', 'previous', 'disabled'):
            self._wait(f'{name} to go', lambda name=name: not (self.install / name).exists(), 5)

    def test_check_then_install_from_home(self) -> None:
        self._publish()
        self._start()
        first = self._supervisor_pid()
        self._ask('update-check')
        self._wait('the new version to be offered', lambda: self._shown().get('available') == 'v4.4' and self._shown()['phase'] == 'idle')
        self.assertEqual(self._supervisor_pid(), first, 'a check must not disturb Home')

        signature = self.www / 'latest/download/alvidaa-release.json.sig'
        good = signature.read_bytes()
        signature.write_bytes(b'junk')
        self._ask('update-check')
        shown = self._wait('the refusal', lambda: self._shown().get('message') and self._shown())
        self.assertEqual((shown['phase'], shown['available']), ('idle', ''))
        self.assertIn('not signed by a trusted alvidaa key', shown['message'])
        signature.write_bytes(good)

        self._ask('update-apply')
        shown = self._wait('the update', lambda: self._shown().get('phase') == 'done' and self._shown())
        self.assertEqual((shown['installed'], shown['available'], shown['message']), ('v4.4', '', 'Updated to v4.4'))
        self.assertNotIn(self._supervisor_pid(), (0, first))
        self.assertEqual((self.install / 'bin/alvidaa-ui').read_bytes(), (self.root / 'ui-two').read_bytes())
        self.assertIn(b'# two', (self.install / 'boot.sh').read_bytes())
        self.assertEqual([p.name for p in (self.install / 'assets').iterdir()], ['new.rgba'])
        manifest = json.loads((self.install / 'manifest.json').read_text())
        self.assertEqual((manifest['release'], manifest['hook']), ('v4.4', {'target': '/hook'}))
        for entry in manifest['files']:
            self.assertEqual(sha(Path(entry['tvPath']).read_bytes()), entry['sha256'])
        self.assertIn(str(self.install / 'model-profile.json'), [e['tvPath'] for e in manifest['files']])
        modes = {name: mode for name, (mode, _) in self._tree().items()}
        self.assertEqual((modes['bin/alvidaa-ui'], modes['boot.sh'], modes['assets/new.rgba']), ('0o755', '0o755', '0o644'))
        self._assert_clean()

    def test_version_that_does_not_start_is_rolled_back(self) -> None:
        for ui in ('crashes', 'stops'):
            with self.subTest(ui):
                self._publish(ui=ui)
                if not self._supervisor_pid():
                    self._start()
                before = self._tree()
                asked = time.time() * 1000
                self._ask('update-apply')
                shown = self._wait('the rollback', lambda: self._shown().get('phase') == 'failed' and self._shown()['at'] > asked and self._shown(), 60)
                self.assertIn('The previous version is back', shown['message'])
                self.assertEqual(shown['installed'], 'v4.3')
                self.assertEqual(self._tree(), before)
                self.assertTrue(self._supervisor_pid())
                self._assert_clean()

    def _refused(self, message: str) -> None:
        before = self._tree()
        result = subprocess.run([str(self.install / 'bin/alvidaa-supervisor'), '--update-apply', *self.args], timeout=40)
        status = json.loads((self.install / 'runtime/update.json').read_text())
        self.assertEqual((result.returncode, status['phase']), (1, 'failed'), status)
        self.assertIn(message, status['message'])
        self.assertEqual(self._tree(), before)
        self._assert_clean()

    def test_untrusted_or_unusable_releases_change_nothing(self) -> None:
        self._publish(key='stranger')
        self._refused('not signed by a trusted alvidaa key')
        self._publish(key='main').write_bytes(b'evil')
        self._refused('The download is damaged')
        self._publish(tag='v4.2')
        self._refused('Already up to date')
        self._publish(without='supervisor/boot.sh')
        self._refused('can only be installed from a computer')
        manifest = self.www / 'latest/download/alvidaa-release.json'
        self._publish(key='backup')
        manifest.write_text(manifest.read_text().replace('v4.4', 'v4.5'))
        self._refused('not signed by a trusted alvidaa key')
        manifest.unlink()
        self._refused('Could not get the release')

    def test_open_app_or_interrupted_update_is_left_alone(self) -> None:
        self._publish(key='backup')
        self._refused('an app stayed open')  # Nothing says Home is on screen.
        (self.install / 'disabled').write_text('')
        before = self._tree()
        subprocess.run([str(self.install / 'bin/alvidaa-supervisor'), '--update-apply', *self.args], timeout=40)
        self.assertIn('turned off', json.loads((self.install / 'runtime/update.json').read_text())['message'])
        self.assertEqual(self._tree(), before)
        (self.install / 'disabled').unlink()

        # A complete saved copy beside mixed files may be the only good version: never delete it.
        (self.install / 'previous').mkdir()
        (self.install / 'previous/manifest.json').write_text('{}')
        (self.install / 'assets/old.rgba').write_bytes(b'half written')
        subprocess.run([str(self.install / 'bin/alvidaa-supervisor'), '--update-apply', *self.args], timeout=40)
        self.assertIn('interrupted', json.loads((self.install / 'runtime/update.json').read_text())['message'])
        self.assertTrue((self.install / 'previous/manifest.json').exists())


if __name__ == '__main__':
    unittest.main()
