"""Provision one private, offline pairing file for a new Worker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets


def provision(url, destination):
    if not re.fullmatch(r"https://[a-z0-9.-]+\.workers\.dev/v1/notes", url):
        raise ValueError("Expected a workers.dev HTTPS endpoint ending in /v1/notes")
    pair = {"url": url, "token": secrets.token_hex(32), "encryption": secrets.token_hex(32)}
    with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
        json.dump(pair, out)
    return hashlib.sha256(pair["token"].encode()).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    args = parser.parse_args()
    print("KEY_HASH =", provision(args.url, Path("clipmini-pair.json")))
