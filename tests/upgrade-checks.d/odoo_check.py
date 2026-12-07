#!/usr/bin/python3 -I
"""Odoo checks of the upgrade test (decision 0090), run inside the node.

The login page, a Coraza probe, the login of admin (the app secret, read
from /etc/keel/secrets/app_password and never printed), a contact (write)
and its read back, an attachment upload stored with the same checksum, and
the delete of the contact.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from webcheck import Client, multipart, result, stamp  # noqa: E402

url = subprocess.run(["runuser", "-u", "postgres", "--", "psql", "-d", "odoo", "-Atc",
                      "SELECT value FROM ir_config_parameter WHERE key = 'web.base.url'"],
                     capture_output=True, text=True).stdout.strip()
c = Client(urllib.parse.urlparse(url).hostname or "localhost")


def rpc(model, method, args):
    body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": 1, "params": {
        "model": model, "method": method, "args": args, "kwargs": {}}}).encode()
    s, h, d = c.req("POST", f"/web/dataset/call_kw/{model}/{method}", body, {"Content-Type": "application/json"})
    try:
        return s, json.loads(d).get("result")
    except ValueError:
        return s, None


s, h, d = c.req("GET", "/web/login")
result(s == 200 and b"oe_login_form" in d, "login-page", s)
csrf = re.search(rb'name="csrf_token" value="([^"]+)"', d)
s2, h2, d2 = c.req("GET", "/web/login?q=" + urllib.parse.quote("<script>alert(1)</script>"))
result(s2 == 403, "coraza-probe", s2)
pw = open("/etc/keel/secrets/app_password").read().strip()
form = urllib.parse.urlencode({"login": "admin", "password": pw, "redirect": "/odoo",
                               "csrf_token": csrf.group(1).decode() if csrf else ""}).encode()
del pw
s, h, d = c.req("POST", "/web/login", form, {"Content-Type": "application/x-www-form-urlencoded"})
result(s == 303 and "/odoo" in h.get("location", ""), "login", s)
s, h, d = c.req("GET", "/odoo")
m = re.search(rb'csrf_token\s*:\s*"([^"]+)"', d)
token = m.group(1).decode() if m else ""
name = f"Upgrade test {stamp()}"
s, pid = rpc("res.partner", "create", [{"name": name}])
result(bool(pid), "contact-create", s)
s, rows = rpc("res.partner", "read", [[pid], ["name"]]) if pid else (0, None)
result(bool(rows) and rows[0]["name"] == name, "contact-read-back", s)
blob = os.urandom(5 * 1024 * 1024)
body, ct = multipart([("csrf_token", token.encode()), ("model", b"res.partner"), ("id", str(pid).encode())],
                     [("ufile", "ut.bin", "application/octet-stream", blob)])
s, h, d = c.req("POST", "/web/binary/upload_attachment", body, {"Content-Type": ct}, timeout=300)
try:
    att = json.loads(d)[0].get("id")
except (ValueError, IndexError, KeyError, AttributeError):
    att = None
result(bool(att), "attachment-upload", s)
if att:
    s, rows = rpc("ir.attachment", "read", [[att], ["checksum"]])
    result(bool(rows) and rows[0]["checksum"] == hashlib.sha1(blob).hexdigest(), "attachment-stored", s)
    s, ok = rpc("ir.attachment", "unlink", [[att]])
    result(ok is True, "attachment-delete", s)
if pid:
    s, ok = rpc("res.partner", "unlink", [[pid]])
    result(ok is True, "contact-delete", s)
