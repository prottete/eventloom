"""Summarize sign-in outcomes from a local JSON Lines export."""
import argparse
from collections import defaultdict, deque
from datetime import datetime, timezone
import hmac
import json
from pathlib import Path
import secrets


def parse(lines):
    events = {}
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError
            event_id, account, outcome = (row[k] for k in ("id", "account", "outcome"))
            if not all(isinstance(v, str) and v.strip() and len(v) <= 256
                       for v in (event_id, account, outcome)):
                raise ValueError
            if outcome not in ("denied", "accepted"):
                raise ValueError
            stamp = datetime.fromisoformat(row["at"])
            if stamp.tzinfo is None:
                raise ValueError
            item = (stamp.astimezone(timezone.utc), account, outcome)
            if event_id in events and events[event_id] != item:
                raise ValueError
            events[event_id] = item
        except (KeyError, TypeError, ValueError, OverflowError):
            raise ValueError(f"Invalid event or conflicting ID on line {number}") from None
    return sorted((stamp, key, user, result) for key, (stamp, user, result) in events.items())


def analyze(events, key, window=300, threshold=3):
    """Maintain independent rolling windows. Emit at most one finding per episode."""
    if window < 1 or threshold < 2 or len(key) < 16:
        raise ValueError("Invalid window, threshold or key length")
    history = defaultdict(deque)
    active = {}
    findings = []
    for stamp, event_id, account, result in events:
        queue = history[account]
        while queue and (stamp - queue[0]).total_seconds() > window:
            queue.popleft()
        if len(queue) < threshold:
            active.pop(account, None)
        if result == "accepted":
            if account in active:
                item = active.pop(account)
                item["severity"] = "high"
                item["summary"] += " An acceptance followed within the same window."
            queue.clear()
            continue
        queue.append(stamp)
        if len(queue) < threshold or account in active:
            continue
        alias = hmac.digest(key, b"account\0" + account.encode(), "sha256").hex()[:12]
        tag = hmac.digest(key, b"event\0" + event_id.encode(), "sha256").hex()[:16]
        finding = {
            "id": "auth-" + tag,
            "source": "eventloom",
            "severity": "medium",
            "summary": (f"Account {alias} reached {threshold} denials in {window}s "
                        f"at {stamp.strftime('%Y-%m-%d %H:%M:%S UTC')}."),
        }
        active[account] = finding
        findings.append(finding)
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--key-file", type=Path, help="private key file, at least 16 bytes")
    parser.add_argument("--window", type=int, default=300)
    parser.add_argument("--threshold", type=int, default=3)
    args = parser.parse_args()
    try:
        key = args.key_file.read_bytes() if args.key_file else secrets.token_bytes(32)
        with args.input.open(encoding="utf-8") as stream:
            events = parse(stream)
        print(json.dumps(analyze(events, key, args.window, args.threshold), indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
