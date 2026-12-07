#!/usr/bin/python3 -I
"""Shared parts of the web checks of the upgrade test (decision 0090).

The checks connect to the global IPv6 address of the node (else 127.0.0.1)
on port 443, with the Host header of the site, through nginx, Coraza and
Anubis. Each line: pass|fail, check, detail. No secret is printed.
"""
import http.client
import os
import ssl
import subprocess
import time

CTX = ssl._create_unverified_context()


def address():
    out = subprocess.run(["ip", "-6", "-o", "addr", "show", "scope", "global"],
                         capture_output=True, text=True).stdout
    for row in out.splitlines():
        addr = row.split()[3].split("/")[0]
        if not addr.lower().startswith(("fc", "fd")):
            return addr
    return "127.0.0.1"


class Client:
    def __init__(self, host):
        self.addr = address()
        self.host = host
        self.cookies = {}

    def req(self, method, path, body=None, headers=None, timeout=120):
        h = {"Host": self.host, "User-Agent": "keel-upgrade-test/1"}
        if self.cookies:
            h["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        h.update(headers or {})
        c = http.client.HTTPSConnection(self.addr, 443, context=CTX, timeout=timeout)
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        for k, v in r.getheaders():
            if k.lower() == "set-cookie":
                name, _, rest = v.partition("=")
                value = rest.split(";")[0]
                if value == "deleted" or "01-Jan-1970" in v:
                    self.cookies.pop(name.strip(), None)
                else:
                    self.cookies[name.strip()] = value
        c.close()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, data


def result(ok, check, detail):
    print(f"{'pass' if ok else 'fail'}\t{check}\t{str(detail).splitlines()[0][:120] if detail else ''}", flush=True)


def multipart(fields, files):
    b = "----keelut" + os.urandom(8).hex()
    out = []
    for k, v in fields:
        out.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode() + v + b"\r\n")
    for k, fn, ct, v in files:
        out.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\n"
                   f"Content-Type: {ct}\r\n\r\n".encode() + v + b"\r\n")
    out.append(f"--{b}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={b}"


def stamp():
    return str(int(time.time()))
