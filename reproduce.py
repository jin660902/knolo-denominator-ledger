#!/usr/bin/env python3
"""Rebuild the pack or verify the frozen image and receipts. No accounts/network after npm ci."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import threading
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent
NODE = shutil.which("node")
if not NODE:
    raise SystemExit("Node.js is required; see README.")
CLI = ROOT / "node_modules/@knolo/cli/bin/knolo.mjs"
BOX = ROOT / "node_modules/@knolo/box/bin/knolo-box.mjs"
MCP = ROOT / "node_modules/@knolo/mcp/bin/knolo-mcp.mjs"
CARDS = {
    "eligibility-gate": ('"eligibility gate" "unknown eligibility"', "do not infer eligibility from completion"),
    "completion-bounds": ('"completion bounds" "documentation coverage"', "deterministic missing-outcome bounds"),
    "comparability-review": ('"comparability review" "identical ratios"', "Do not rank the groups"),
}
MISSING_QUERY = "xylophoricquartz"
LICENSE = "Apache-2.0"


def require(condition, message):
    """Do not permit python -O to deactivate verification."""
    if not condition:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def env_for(home):
    # Start with a minimal environment; never import a real home or account credentials.
    home.mkdir(parents=True, exist_ok=True)
    return {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(home),
        "USERPROFILE": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "LANG": "C.UTF-8",
        **{k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT") if k in os.environ},
    }


def run_js(program, home, *args, check=True):
    r = subprocess.run([NODE, str(program), *map(str, args)], cwd=home,
                       env=env_for(home), text=True, capture_output=True, timeout=30)
    if check and r.returncode:
        raise RuntimeError(f"{program.name} {args[0]} failed: {r.stderr[:400]}")
    return r


def json_js(program, home, *args):
    return json.loads(run_js(program, home, *args).stdout)


class LocalMCP:
    def __init__(self, home, config):
        self.home = home
        self.log = (home / "mcp.stderr.log").open("w", encoding="utf-8")
        self.proc = subprocess.Popen([NODE, str(MCP), "--config", str(config)],
                                     cwd=home, env=env_for(home), stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=self.log,
                                     text=True, encoding="utf-8", bufsize=1)
        self.counter = 0
        self.inbox = queue.Queue()
        # A reader thread also works for subprocess pipes on Windows.
        def read_lines():
            for line in self.proc.stdout:
                self.inbox.put(line)
            self.inbox.put(None)
        self.reader = threading.Thread(target=read_lines, daemon=True)
        self.reader.start()

    def request(self, method, params=None, notify=False):
        self.counter += 1
        data = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            data["params"] = params
        if not notify:
            data["id"] = self.counter
        self.proc.stdin.write(json.dumps(data) + "\n")
        self.proc.stdin.flush()
        if notify:
            return None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                raw = self.inbox.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                break
            if raw is None:
                raise RuntimeError("MCP server closed stdout")
            response = json.loads(raw)
            if response.get("id") != self.counter:
                continue
            if "error" in response:
                raise RuntimeError(f"MCP error: {response['error']}")
            return response["result"]
        raise TimeoutError(f"MCP method {method} timed out")

    def call(self, name, args):
        response = self.request("tools/call", {"name": name, "arguments": args})
        require(not response.get("isError"), f"{name} returned an error")
        return response["structuredContent"]

    def __enter__(self):
        hello = self.request("initialize", {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "denominator-ledger", "version": "1.0.0"},
        })
        require(hello["serverInfo"]["name"] == "knolo", "Unexpected MCP server")
        self.request("notifications/initialized", notify=True)
        names = {t["name"] for t in self.request("tools/list", {})["tools"]}
        require({"knolo_search", "knolo_get", "knolo_verify", "knolo_status"} <= names, "MCP missing tools")
        return self

    def __exit__(self, *args):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        self.reader.join(timeout=5)
        self.log.close()


def verify_receipts(out, home):
    image = out / "skills.v5"
    pin = json.loads((out / "PIN.json").read_text(encoding="utf-8"))
    require(sha(image) == pin["sha256"], "Image byte digest disagrees with PIN")
    verified = json_js(CLI, home, "verify", image)
    require(verified["verified"] and verified["stateRoot"] == pin["stateRoot"], "Image failed verification")
    for card in CARDS:
        bundle = out / f"{card}.receipt.json"
        v = json_js(CLI, home, "receipt", "verify", bundle, "--pack", image)
        cite = json_js(CLI, home, "receipt", "cite", bundle, "--pack", image)
        require(v["ok"] and v["redactedCaller"] and v["integrity"] == "record-and-replay"
                and v["decision"] == "allow", f"{card} did not replay with redacted allowed decision")
        require(v["byteSha256"] == pin["sha256"] and v["stateRoot"] == pin["stateRoot"], "Receipt pin mismatch")
        require(v == json.loads((out / f"{card}.verify.json").read_text(encoding="utf-8")), "Shipped verify output mismatch")
        require(cite == json.loads((out / f"{card}.cite.json").read_text(encoding="utf-8")), "Shipped cite output mismatch")
        require(cite["bundleSha256"] == "sha256-" + sha(bundle), "Citation bundle digest mismatch")
    # Two independent negative controls: altered image bytes and altered receipt pin.
    bad_image = home / "tampered-image.v5"
    content = bytearray(image.read_bytes())
    content[len(content) // 2] ^= 1
    bad_image.write_bytes(content)
    original = out / "eligibility-gate.receipt.json"
    bad_bundle = home / "tampered-receipt.json"
    modified = json.loads(original.read_text(encoding="utf-8"))
    old = modified["pack"]["byteSha256"]
    modified["pack"]["byteSha256"] = ("0" if old[0] != "0" else "1") + old[1:]
    write_json(bad_bundle, modified)
    a = run_js(CLI, home, "receipt", "verify", original, "--pack", bad_image, check=False)
    b = run_js(CLI, home, "receipt", "verify", bad_bundle, "--pack", image, check=False)
    c = run_js(CLI, home, "receipt", "cite", original, "--pack", bad_image, check=False)
    require(a.returncode != 0 and b.returncode != 0 and c.returncode != 0 and not c.stdout.strip(),
            "A tampered artifact was accepted")
    return {
        "image_verification": verified,
        "receipt_replays": len(CARDS),
        "negative_controls": {
            "changed_image_rejected": a.returncode,
            "changed_receipt_pin_rejected": b.returncode,
            "tampered_image_citation_refused": c.returncode,
            "tampered_image_citation_stdout_empty": not c.stdout.strip(),
        },
    }


def rebuild(out, run_root):
    publisher, receiver = run_root / "publisher", run_root / "receiver"
    managed, audit_dir, export_dir = publisher / "managed-skills", receiver / "audit", run_root / "export"
    for p in (managed, audit_dir, export_dir):
        p.mkdir(parents=True, exist_ok=True)
    config = publisher / "box.config.json"
    json_js(BOX, publisher, "init", "--config", config, "--skills", ROOT / "skills",
            "--managed-skills", managed, "--agent", "publisher")
    built = json_js(BOX, publisher, "build", "--config", config)
    require([x["id"] for x in built] == ["skills"], "Unexpected built scope")
    pub_box = publisher / ".knolo/box"
    result = json_js(BOX, publisher, "export", "--config", config, "--out", export_dir, "--license", LICENSE)
    require(result["ok"] and not result["findings"] and not result["overrides"]
            and [x["scope"] for x in result["images"]] == ["skills"], "Export failed quality gate")
    exported = export_dir / "skills.v5"
    pin = {k: result["images"][0][k] for k in ("scope", "sha256", "stateRoot", "bytes", "chunks")}
    require(sha(exported) == pin["sha256"] and exported.read_bytes() == (pub_box / "skills.v5").read_bytes(),
            "Exported copy changed")
    out.mkdir(exist_ok=False)
    shutil.copyfile(exported, out / "skills.v5")
    shutil.copyfile(pub_box / "policy.json", out / "policy.json")
    write_json(out / "PIN.json", pin)
    write_json(out / "export-evidence.json", {"ok": result["ok"], "license": result["license"], "images": [pin],
                                             "findings": result["findings"], "overrides": result["overrides"],
                                             "note": "Selected public fields from the official export output; local path omitted."})

    image_dir = receiver / "image"
    image_dir.mkdir()
    shutil.copyfile(out / "skills.v5", image_dir / "skills.v5")
    shutil.copyfile(out / "policy.json", image_dir / "policy.json")
    receiver_config = receiver / "knolo-mcp.json"
    mounted = json_js(CLI, receiver, "mount", "add", f"sha256:{pin['sha256']}",
                      "--path", image_dir / "skills.v5", "--policy", image_dir / "policy.json",
                      "--config", receiver_config, "--id", "skills", "--agent", "receiver", "--audit-dir", audit_dir)
    require(mounted["ok"] and mounted["stateRoot"] == pin["stateRoot"] and mounted["principal"] == "box:reader",
            "Receiver pin mismatch")
    retrieved = {}
    with LocalMCP(receiver, receiver_config) as client:
        verified = client.call("knolo_verify", {"imageId": "skills"})
        ready = client.call("knolo_status", {})
        require(verified["results"][0]["valid"] and ready["mounts"][0]["status"] == "ready", "Mount not verified/ready")
        for card, (query, marker) in CARDS.items():
            result = client.call("knolo_search", {"query": query, "imageIds": ["skills"], "limit": 5})
            require(len(result["hits"]) == 1, f"{card}: expected one precise hit")
            hit = result["hits"][0]
            require(hit["match"] == "all" and f"skills/{card}/SKILL.md" in hit["excerpt"]
                    and marker in hit["excerpt"] and hit["stateRoot"] == pin["stateRoot"], f"{card}: wrong hit")
            get = client.call("knolo_get", {k: hit[k] for k in ("imageId", "objectId", "stateRoot")})
            require(get["content"] == hit["excerpt"] and marker in get["content"] and get["stateRoot"] == pin["stateRoot"],
                    f"{card}: retrieved text differs")
            retrieved[card] = {"query": query, "hit": hit, "read": get}
        empty = client.call("knolo_search", {"query": MISSING_QUERY, "imageIds": ["skills"], "limit": 5})
        require(not empty["hits"], "Absent rule yielded a hit")
    write_json(out / "mcp-evidence.json", {"mount_verify": verified, "mount_status": ready,
                                         "queries": retrieved, "missing_query": {"query": MISSING_QUERY, "hits": empty["hits"]}})
    for card, rec in retrieved.items():
        rid = rec["hit"]["receiptId"]
        require((audit_dir / f"{rid}.json").exists(), f"{card}: audit receipt not emitted")
        bundle = out / f"{card}.receipt.json"
        json_js(CLI, receiver, "receipt", "export", rid, "--config", receiver_config, "--out", bundle, "--redact")
        write_json(out / f"{card}.verify.json", json_js(CLI, receiver, "receipt", "verify", bundle, "--pack", image_dir / "skills.v5"))
        write_json(out / f"{card}.cite.json", json_js(CLI, receiver, "receipt", "cite", bundle, "--pack", image_dir / "skills.v5"))
    write_json(out / "verification-summary.json", verify_receipts(out, receiver))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fresh", type=Path, help="create an entirely new image/receipts in a directory that does not exist")
    p.add_argument("--evidence", type=Path, default=ROOT / "evidence", help="verify the frozen evidence directory")
    args = p.parse_args()
    require(all(x.is_file() for x in (CLI, BOX, MCP)), "Install the pinned dependencies first: npm ci --ignore-scripts --no-audit --no-fund")
    # Scratch stays independent of the actual home and is removed.
    with tempfile.TemporaryDirectory(prefix="knolo-replay-", dir=ROOT) as temp:
        if args.fresh:
            rebuild(args.fresh.resolve(), Path(temp))
            print(f"Rebuilt and verified {args.fresh}")
        else:
            print(json.dumps(verify_receipts(args.evidence.resolve(), Path(temp)), indent=2))


if __name__ == "__main__":
    main()
