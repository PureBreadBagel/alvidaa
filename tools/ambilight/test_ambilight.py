#!/usr/bin/env python3
"""Host-only tests. All output uses stdout; no TV or LED controller needed."""
import os
import binascii
from pathlib import Path
import select
import struct
import subprocess
import tempfile
import time
import unittest
import zlib

import preview

HERE = Path(__file__).resolve().parent
DEFAULT_BUILD = HERE.parent.parent / 'firmware' / 'ambilight'
BINARY = Path(os.environ.get('AMBILIGHT_BUILD_DIR', DEFAULT_BUILD)) / 'alvidaa-ambilight-host'


def png_bytes(width, height, rgb):
    def chunk(name, data):
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))

    image = b''.join(b'\0' + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(image)) + chunk(b'IEND', b''))


class AmbilightTests(unittest.TestCase):
    def run_raw(self, pixels, counts=('1', '1', '1', '1')):
        return subprocess.run([BINARY, '--raw', '10', '10', *counts, '-'],
                              input=pixels, capture_output=True)

    def test_clockwise_edges_and_smoothing(self):
        # Distinct top/bottom edges; black corners preserve simple expected averages.
        pixels = bytearray(300)
        for y in range(10):
            for x in range(10):
                color = (0, 0, 0)
                if y == 0 and 0 < x < 9:
                    color = (250, 0, 0)
                elif x == 9 and 0 < y < 9:
                    color = (0, 250, 0)
                elif y == 9 and 0 < x < 9:
                    color = (0, 0, 250)
                elif x == 0 and 0 < y < 9:
                    color = (250, 250, 0)
                pixels[(y * 10 + x) * 3:(y * 10 + x + 1) * 3] = bytes(color)
        result = self.run_raw(bytes(pixels) + bytes(300))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, bytes([2, 1, 200, 0, 0, 0, 200, 0, 0, 0, 200, 200, 200, 0,
                                              2, 1, 100, 0, 0, 0, 100, 0, 0, 0, 100, 100, 100, 0]))

    def test_segment_order_and_subpixel_regions(self):
        rgb = b''.join(bytes([x * 20, y * 20, 0]) for y in range(10) for x in range(10))
        result = self.run_raw(rgb, ('2', '2', '2', '2'))
        self.assertEqual(result.stdout[2:], bytes([40, 0, 0, 140, 0, 0, 180, 40, 0, 180, 140, 0,
                                                 140, 180, 0, 40, 180, 0, 0, 140, 0, 0, 40, 0]))
        result = self.run_raw(rgb, ('100', '0', '0', '0'))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(result.stdout), 302)

    def test_truncated_frame_and_invalid_layout(self):
        result = self.run_raw(bytes(299))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')
        result = self.run_raw(bytes(300), ('490', '1', '0', '0'))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')

    def test_png_and_reference_capture(self):
        color = bytes([17, 128, 233])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'frame.png'
            path.write_bytes(png_bytes(10, 10, color * 100))
            result = subprocess.run([BINARY, '--png', path, '1', '1', '1', '1', '-'], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = bytes([2, 1]) + color * 4
            self.assertEqual(result.stdout, expected)
            screenshot = Path(tmp) / 'fake-screenshot'
            screenshot.write_text('#!/bin/sh\ncp "$AMBILIGHT_TEST_PNG" "$1/$2"\n')
            screenshot.chmod(0o755)
            env = dict(os.environ, AMBILIGHT_BUSYBOX='busybox', AMBILIGHT_SCREENSHOT=str(screenshot),
                       AMBILIGHT_TEST_PNG=str(path))
            result = subprocess.run([HERE / 'capture-reference.sh', '2', BINARY, '1', '1', '1', '1', '-'],
                                    env=env, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, expected * 2)
            self.assertEqual(len(result.stderr.splitlines()), 3)

    def test_serial_frames_and_acknowledgement(self):
        master, slave = os.openpty()
        try:
            with subprocess.Popen([BINARY, '--raw', '10', '10', '1', '1', '1', '1',
                                   'serial:' + os.ttyname(slave), '500000'],
                                  stdin=subprocess.PIPE, stderr=subprocess.PIPE) as sender:
                sender.stdin.write(bytes([180, 90, 40]) * 100 + bytes(300))
                sender.stdin.close()

                def frame(expected):
                    received = bytearray()
                    deadline = time.monotonic() + 6
                    while len(received) < 20:
                        ready, _, _ = select.select([master], [], [], max(0, deadline - time.monotonic()))
                        self.assertTrue(ready, 'serial frame timed out')
                        received.extend(os.read(master, 20 - len(received)))
                    body = bytes([0, 4]) + expected * 4
                    self.assertEqual(received, b'ALV1' + body + struct.pack('>H', binascii.crc_hqx(body, 0xffff)))

                frame(bytes([180, 90, 40]))
                self.assertFalse(select.select([master], [], [], 0.1)[0], 'sender ignored ACK pacing')
                os.write(master, b'\x06')
                frame(bytes([90, 45, 20]))
                os.write(master, b'\x15')
                self.assertNotEqual(sender.wait(timeout=2), 0)
                self.assertIn(b'send frame', sender.stderr.read())
        finally:
            os.close(slave)
            os.close(master)

    def test_preview_serial_frame(self):
        rgb = bytes(range(12))
        body = bytes([0, 4]) + rgb
        self.assertEqual(preview.serial_frame(rgb), b'ALV1' + body + struct.pack('>H', binascii.crc_hqx(body, 0xffff)))


if __name__ == '__main__':
    unittest.main()
