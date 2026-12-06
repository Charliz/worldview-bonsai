"""Grow one Cultivator branch against a running gateway."""

import argparse
import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


def admin_key():
    if key := os.getenv("ADMIN_KEY", "").strip():
        return key
    env_file = ROOT / ".env"
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "ADMIN_KEY" and (
                key := value.strip().strip('"').strip("'")
            ):
                return key
    raise ValueError("Set ADMIN_KEY in the repository .env or in your shell.")


def smoke(request, timeout):
    if request("/health").get("status") != "ok":
        raise ValueError("Gateway health check did not return ok.")

    session = request("/sessions", {"npc_ids": ["cambridge", "heidelberg"]})
    trees = f"/sessions/{session['session_id']}/bonsai/trees"
    tree = request(
        trees,
        {"seed_thesis": "A society reveals itself through how it educates citizens."},
    )
    tree_path = f"{trees}/{tree['tree_id']}"
    root_id = tree["root_node_id"]
    tree = request(f"{tree_path}/nodes/{root_id}/grow", {})
    operation = tree["growth_operation"]
    operation_id = operation["operation_id"]
    print(f"Started Grow on {tree['tree_id']}.", flush=True)

    deadline = time.monotonic() + timeout
    last_status = None
    while True:
        operation = tree["growth_operation"]
        if operation["operation_id"] != operation_id:
            raise ValueError("The Grow operation changed while polling.")
        status = operation["status"]
        if status != last_status:
            print(f"Grow: {status}", flush=True)
            last_status = status
        if status == "failed":
            raise ValueError(
                operation.get("error") or "Grow failed without an error message."
            )
        if status == "complete":
            break
        if status not in {"generating", "evaluating"}:
            raise ValueError(f"Unexpected Grow status: {status}")
        time.sleep(max(0, min(2, deadline - time.monotonic())))
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ValueError(
                f"Grow did not finish within {timeout:g}s (last status: {status})."
            )
        tree = request(tree_path, request_timeout=min(15, remaining))

    children = {
        node["node_id"]: node for node in tree["nodes"] if node["parent_id"] == root_id
    }
    if len(children) != 3 or children.keys() != set(operation["node_ids"]):
        raise ValueError(
            "Grow completed but the tree does not contain the three expected children."
        )
    for child in children.values():
        for agent in ("cambridge", "heidelberg"):
            evaluation = child["evaluations"].get(agent)
            if not evaluation or evaluation.get("decision") not in {"keep", "prune"}:
                raise ValueError(
                    f"Child {child['node_id']} is missing a completed {agent} evaluation."
                )
    print("PASS: three children added and evaluated by both NPCs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8001")
    parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=400,
        help="Grow polling deadline (default: 400)",
    )
    args = parser.parse_args()
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds must be positive")

    try:
        key = admin_key()

        def request(path, payload=None, *, request_timeout=15):
            body = None if payload is None else json.dumps(payload).encode("utf-8")
            req = Request(
                args.base_url.rstrip("/") + path,
                data=body,
                headers={"Authorization": key, "Content-Type": "application/json"},
            )
            try:
                with urlopen(req, timeout=request_timeout) as response:
                    return json.load(response)
            except HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace").strip()
                raise ValueError(
                    f"{req.method} {path}: HTTP {exc.code} {detail}"
                ) from exc
            except (URLError, TimeoutError) as exc:
                raise ValueError(f"{req.method} {path}: {exc}") from exc

        smoke(request, args.timeout_seconds)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
