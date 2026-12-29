"""Bounded, localhost-only synthetic requests for the Compose demo."""

import argparse
import random
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--service", choices=["checkout", "catalog"], default="checkout")
    p.add_argument("--error-rate", type=float, default=0)
    p.add_argument("--rps", type=float, default=5)
    p.add_argument("--seconds", type=int, default=60)
    args = p.parse_args()
    if not 0 <= args.error_rate <= 1 or not 0 < args.rps <= 50 or not 0 < args.seconds <= 7200:
        p.error("Specify error-rate 0..1, rps 0..50 and seconds 1..7200")
    deadline = time.monotonic() + args.seconds
    ok = failed = 0
    while time.monotonic() < deadline:
        start = time.monotonic()
        url = f"http://127.0.0.1:8080/{args.service}?fail={int(random.random() < args.error_rate)}"
        try:
            with urlopen(url, timeout=2) as response:
                response.read()
                ok += 1
        except HTTPError as exc:
            failed += 1
            exc.close()
        except URLError as exc:
            raise SystemExit(f"Demo unavailable: {exc.reason}") from None
        time.sleep(max(0, 1 / args.rps - (time.monotonic() - start)))
    print(f"successful={ok} failed={failed}")


if __name__ == "__main__":
    main()
