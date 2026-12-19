"""End-to-End Demo Verification Script for Section 7 Demo Commands."""

from __future__ import annotations

import json
import sys
import time
import httpx

BASE_URL = "http://127.0.0.1:8765"

DEMO_COMMANDS = [
    "Oryon, യൂട്യൂബ് തുറക്കൂ",
    "Oryon, വാട്സ്ആപ്പ് തുറക്കൂ",
    "Oryon, ഭൂമി കാണിക്കൂ",
    "Oryon, show Saturn",
    "Oryon, solve x squared minus 5x plus 6 equals zero",
    "Oryon, plot the vectors (1, 2, 3) and (4, 0, -1)",
]


def main() -> int:
    speak = "--speak" in sys.argv
    for cmd in DEMO_COMMANDS:
        t0 = time.perf_counter()
        r = httpx.post(
            f"{BASE_URL}/api/chat",
            json={"text": cmd, "language": "auto", "speak": speak},
            timeout=90.0,
        )
        r.raise_for_status()
        data = r.json()
        print(f"\nCMD: {cmd}")
        print(f"REPLY: {data.get('text')}")
        print(f"TIMINGS: {json.dumps(data.get('timings'))} (wall={(time.perf_counter()-t0)*1000:.0f}ms)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
