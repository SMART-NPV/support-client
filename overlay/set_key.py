#!/usr/bin/env python3
"""Put the server's public key (SERVER_KEY, a repository secret) into the settings that are
about to be compiled in. Whoever has the key can use our server's relay, so it isn't in the
repository or in the published source. Every customer's copy does contain it."""
import base64
import os
from pathlib import Path

SETTINGS = Path("src/support_client.json")
PLACEHOLDER = "@SERVER_KEY@"

key = os.environ["SERVER_KEY"].strip()
if len(base64.b64decode(key, validate=True)) != 32:
    raise SystemExit("SERVER_KEY is not an ed25519 public key")
text = SETTINGS.read_text(encoding="utf-8")
if text.count(PLACEHOLDER) != 1:
    raise SystemExit(f"{SETTINGS}: no {PLACEHOLDER}")
SETTINGS.write_text(text.replace(PLACEHOLDER, key), encoding="utf-8", newline="")
