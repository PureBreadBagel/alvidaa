#!/usr/bin/env python3
"""Receive the renderer's WLED DRGB datagrams and preview them over WebSocket."""
import argparse
import base64
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import select
import socket
import struct
import threading
import time
from urllib.parse import urlsplit


class Preview:
    def __init__(self, counts, brightness):
        self.counts = counts
        self.brightness = brightness
        self.size = 3 * sum(counts)
        self.lock = threading.Lock()
        self.frame = None
        self.received = 0
        self.sequence = 0

    def receive(self, packet):
        if len(packet) != self.size + 2 or packet[0] != 2:
            return
        with self.lock:
            self.frame = packet[2:]
            self.received = time.monotonic()
            self.sequence += 1

    def snapshot(self):
        with self.lock:
            # The Arduino turns off its strip after one second without a frame.
            if self.frame is None or time.monotonic() - self.received >= 1:
                return -1, b'\x00' + bytes(self.size)
            return self.sequence, b'\x01' + self.frame


def crc16(data):
    """CRC-16/CCITT-FALSE, as in arduino/serial_protocol.h."""
    crc = 0xffff
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xffff if crc & 0x8000 else (crc << 1) & 0xffff
    return crc


def serial_frame(rgb):
    body = struct.pack('!H', len(rgb) // 3) + rgb
    return b'ALV1' + body + struct.pack('!H', crc16(body))


def forward_serial(device, baud, preview, stop):
    """Send the newest frame to the Arduino, waiting for its reply; reconnect on errors."""
    import serial  # pyserial, needed only for --serial
    while not stop.is_set():
        try:
            with serial.Serial(device, baud, timeout=0.5, write_timeout=1) as port:
                stop.wait(2)  # opening the port resets the board
                port.reset_input_buffer()
                print(f'Serial: {device} at {baud} baud', flush=True)
                previous, sent, failed, report = -1, 0, 0, time.monotonic()
                while not stop.is_set():
                    sequence, payload = preview.snapshot()
                    if sequence >= 0 and sequence != previous:
                        port.write(serial_frame(payload[1:]))
                        if port.read(1) == b'\x06':
                            sent += 1
                        else:
                            failed += 1
                            port.reset_input_buffer()
                        previous = sequence
                    else:
                        stop.wait(0.003)
                    now = time.monotonic()
                    if now - report >= 10:
                        print(f'Serial: {sent / (now - report):.1f} fps, {failed} rejected or unanswered', flush=True)
                        sent, failed, report = 0, 0, now
        except (OSError, serial.SerialException) as error:
            print(f'Serial: {error}; retrying', flush=True)
            stop.wait(2)


def ws_frame(payload, opcode=2):
    length = len(payload)
    header = bytes([0x80 | opcode, length]) if length < 126 else bytes([0x80 | opcode, 126]) + struct.pack('!H', length)
    return header + payload


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        preview = self.server.preview
        path = urlsplit(self.path).path
        if path == '/':
            body = Path(__file__).with_name('preview.html').read_bytes()
            self.respond(body, 'text/html; charset=utf-8')
        elif path == '/config':
            body = json.dumps({'counts': preview.counts, 'brightness': preview.brightness,
                               'udpPort': self.server.udp_port}).encode()
            self.respond(body, 'application/json')
        elif path == '/frame':  # fallback for browsers that block the WebSocket
            self.respond(preview.snapshot()[1], 'application/octet-stream')
        elif path == '/ws':
            self.websocket(preview)
        else:
            self.send_error(404)

    def log_request(self, code='-', size='-'):
        if urlsplit(self.path).path != '/frame':
            super().log_request(code, size)

    def respond(self, body, content_type):
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def websocket(self, preview):
        key = self.headers.get('Sec-WebSocket-Key')
        if (not key or self.headers.get('Upgrade', '').lower() != 'websocket'
                or self.headers.get('Sec-WebSocket-Version') != '13'):
            self.send_error(400, 'WebSocket upgrade required')
            return
        accept = base64.b64encode(hashlib.sha1((key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest()).decode()
        self.send_response(101)
        self.send_header('Upgrade', 'websocket')
        self.send_header('Connection', 'Upgrade')
        self.send_header('Sec-WebSocket-Accept', accept)
        self.end_headers()
        self.close_connection = True
        self.connection.settimeout(2)
        previous = None
        try:
            while True:
                sequence, payload = preview.snapshot()
                if sequence != previous:
                    self.connection.sendall(ws_frame(payload))
                    previous = sequence
                readable, _, _ = select.select([self.connection], [], [], 1 / 60)
                if readable:
                    # This is a receive-only browser feed. An incoming frame
                    # (normally a close) ends the connection.
                    self.connection.recv(4096)
                    self.connection.sendall(ws_frame(b'\x03\xe8', 8))
                    break
        except OSError:
            pass


def receive_udp(sock, preview, stop):
    sock.settimeout(0.5)
    while not stop.is_set():
        try:
            packet, _ = sock.recvfrom(65535)
        except socket.timeout:
            continue
        preview.receive(packet)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--counts', nargs=4, type=int, default=[45, 30, 45, 30],
                        metavar=('TOP', 'RIGHT', 'BOTTOM', 'LEFT'))
    parser.add_argument('--brightness', type=int, default=128, help='Arduino brightness (0–255)')
    parser.add_argument('--http-port', type=int, default=8765)
    parser.add_argument('--udp-port', type=int, default=21324)
    parser.add_argument('--udp-bind', default='0.0.0.0', help='UDP listen address')
    parser.add_argument('--serial', metavar='DEVICE', help='also drive an Arduino, for example /dev/ttyUSB0')
    parser.add_argument('--baud', type=int, default=500000, help='Arduino baud rate')
    args = parser.parse_args()
    if min(args.counts) < 0 or not 1 <= sum(args.counts) <= 490:
        parser.error('LED counts must be nonnegative and total 1–490')
    if not 0 <= args.brightness <= 255:
        parser.error('brightness must be 0–255')
    preview = Preview(args.counts, args.brightness)
    stop = threading.Event()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind((args.udp_bind, args.udp_port))
        with ThreadingHTTPServer(('127.0.0.1', args.http_port), Handler) as server:
            server.preview = preview
            server.udp_port = udp.getsockname()[1]
            worker = threading.Thread(target=receive_udp, args=(udp, preview, stop), daemon=True)
            worker.start()
            if args.serial:
                threading.Thread(target=forward_serial, args=(args.serial, args.baud, preview, stop), daemon=True).start()
            print(f'Preview: http://127.0.0.1:{server.server_port}/ | UDP: {args.udp_bind}:{server.udp_port}', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                stop.set()
                worker.join()


if __name__ == '__main__':
    main()
