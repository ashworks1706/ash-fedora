#!/usr/bin/env python3
"""The only way out to the internet for a sandbox started with --internet.

Runs inside the box-egress container (~/.config/containers/systemd/box-egress.container).
Sandboxes sit on the "box-sandbox" network, which has no route out. This proxy sits on that
network and on the normal one, and passes on web traffic (ports 80 and 443) to public
addresses only. It refuses the laptop itself, your Tailscale devices (100.64.0.0/10, *.ts.net)
and your home network. Without this, code in a sandbox could reach the dashboard through the
laptop's own tailnet address, as you.

Tools in the sandbox use it through HTTP_PROXY / HTTPS_PROXY (set by `box sandbox new`).
Log: journalctl --user -u box-egress  (one line per request: allowed or refused, and why)
"""
import ipaddress
import select
import signal
import socket
import socketserver
import sys

LISTEN = ("0.0.0.0", 3128)
PORTS = {80, 443}
BLOCKED_NAMES = (".ts.net", ".local", ".internal", "localhost")
TAILNET = [ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48")]


def log(*parts):
    print(*parts, flush=True)


def refused(ip):
    """Why this address is not allowed, or None if it is a public address."""
    addr = ipaddress.ip_address(ip)
    if any(addr in net for net in TAILNET):
        return "Tailscale address"
    if not addr.is_global:
        return "not a public address (laptop, home network or similar)"
    return None


def resolve(host, port):
    """One public IP for host, or raise ValueError with the reason."""
    if port not in PORTS:
        raise ValueError(f"port {port} (only 80 and 443)")
    if host.lower().rstrip(".").endswith(BLOCKED_NAMES):
        raise ValueError("private name")
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ips = [info[4][0] for info in infos]
    for ip in ips:  # refuse the name if any of its addresses is private
        reason = refused(ip)
        if reason:
            raise ValueError(f"{ip}: {reason}")
    return ips[0]


def pipe(a, b):
    """Copy bytes both ways until one side closes."""
    socks = [a, b]
    while True:
        ready, _, _ = select.select(socks, [], [], 300)
        if not ready:
            return
        for s in ready:
            data = s.recv(65536)
            if not data:
                return
            (b if s is a else a).sendall(data)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        client = self.client_address[0]
        line = self.rfile.readline(8192).decode("latin-1").strip()
        headers = []
        while True:  # read the rest of the request head
            h = self.rfile.readline(8192)
            if h in (b"\r\n", b"\n", b""):
                break
            headers.append(h)
        try:
            method, target, version = line.split(" ", 2)
        except ValueError:
            return
        if method == "CONNECT":                          # HTTPS: CONNECT host:443
            host, _, port = target.rpartition(":")
            host, port = host.strip("[]"), int(port or 443)
        elif target.startswith("http://"):              # plain HTTP: GET http://host/path
            hostport = target[7:].split("/", 1)[0]
            host, _, port = hostport.partition(":")
            port = int(port or 80)
        else:
            self.wfile.write(b"HTTP/1.1 400 Bad Request\r\n\r\n")
            return
        try:
            ip = resolve(host, port)
        except (ValueError, OSError) as e:
            log(f"refused {client} -> {host}:{port}: {e}")
            self.wfile.write(f"HTTP/1.1 403 Forbidden\r\n\r\nbox egress: {host}:{port} refused: {e}\n".encode())
            return
        log(f"allowed {client} -> {host}:{port} ({ip})")
        try:
            upstream = socket.create_connection((ip, port), timeout=15)  # the checked IP, not the name again
        except OSError as e:
            self.wfile.write(f"HTTP/1.1 502 Bad Gateway\r\n\r\n{e}\n".encode())
            return
        with upstream:
            if method == "CONNECT":
                self.wfile.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
            else:  # send the request on, with a path-only target
                path = "/" + target[7:].split("/", 1)[1] if "/" in target[7:] else "/"
                upstream.sendall(f"{method} {path} {version}\r\n".encode("latin-1") + b"".join(headers) + b"\r\n")
            self.wfile.flush()
            pipe(self.connection, upstream)


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    # As the container's first process, Python ignores SIGTERM unless told: stop at once.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    log(f"box egress proxy on {LISTEN[0]}:{LISTEN[1]}")
    sys.exit(Server(LISTEN, Handler).serve_forever())
