"""Starts join (both listeners) against its test fake Keycloak, as the river
choir's community, for capture/join.mjs. Same as tenants/join/tests/serve.py,
with the example community's names and a few invitations already in the list.
Prints one JSON line with the URLs, then serves until killed.
"""
import json
import logging
import os
import sys
import tempfile
import threading
import time

TENANT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "../../infrastructure/kubernetes/tenants/join")
sys.path.insert(0, os.path.join(TENANT, "tests"))
sys.path.insert(0, os.path.join(TENANT, "src"))

from fake_keycloak import FakeKeycloak  # noqa: E402

fake = FakeKeycloak(issuer="https://identity.riverchoir.example")
scratch = tempfile.mkdtemp(prefix="join-capture-")
os.environ.update({
    "KEYCLOAK_URL": fake.url,
    "KEYCLOAK_CLIENT_SECRET": "test-secret",
    "PUBLIC_IDENTITY_URL": "https://identity.riverchoir.example",
    "JOIN_URL": "https://join.riverchoir.example",
    "DASHBOARD_URL": "https://dashboard.riverchoir.example",
    "DB_PATH": os.path.join(scratch, "invitations.db"),
    "STATIC_DIR": os.path.join(TENANT, "static"),
    "BIND": "127.0.0.1",
})

import main  # noqa: E402
import store  # noqa: E402

logging.disable(logging.CRITICAL)
store.init()
day = 86400
# The list behind the new invitation: some joined, one on its way, one open.
for name, joined in (("Theo", 9), ("Ines", 6), ("Paul", 2)):
    inv, _ = store.create("new", "en", label=name, now=time.time() - joined * day - 3600)
    user = fake.add_user(name.lower(), email=f"{name.lower()}@riverchoir.example", passkey_at=time.time() - joined * day)
    store.claim(inv.id, user, name.lower(), now=time.time() - joined * day)
    store.complete(inv.id, now=time.time() - joined * day)
inv, _ = store.create("new", "en", label="Sam", now=time.time() - day)
store.claim(inv.id, fake.add_user("sam", email="sam@riverchoir.example"), "sam")
store.create("new", "en", label="Jo", now=time.time() - 3 * 3600)

server = main.serve_public(0)
desk = main.serve_desk(0)
for listener in (server, desk):
    threading.Thread(target=listener.serve_forever, daemon=True).start()
print(json.dumps({"url": f"http://127.0.0.1:{server.server_port}",
                  "deskUrl": f"http://127.0.0.1:{desk.server_port}", "fakeUrl": fake.url}), flush=True)
threading.Event().wait()
