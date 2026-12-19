import argparse
import time
from functools import partial

from app.core.config import Settings
from app.db.engine import connect, current_schema, ready
from app.printing import native, queue


def main() -> None:
    parser = argparse.ArgumentParser(description="Process one local queue")
    parser.add_argument("mode", choices=["simulate", "ping", "discover", "dispatch"])
    parser.add_argument("--once", action="store_true", help="Stop after one claim")
    args = parser.parse_args()
    settings = Settings()
    engine = connect(settings)
    try:
        if not ready(engine, current_schema()):
            raise SystemExit("Run database migrations first.")
        if args.mode == "ping":
            if native.exchange(settings, {"action": "ping"}) != {"ok": True}:
                raise SystemExit("Agent unavailable.")
            print("Agent ready. No device accessed.")
        elif args.mode == "discover":
            print(f"Detected {native.discover(engine, settings)} printers.")
        elif args.mode == "dispatch":
            if not native.AGENT.is_file():
                raise SystemExit("Build the printer agent first.")
            if input("Type PRINT to release one real queued job: ") != "PRINT":
                raise SystemExit("Cancelled.")
            claimed = queue.run_one(engine, settings, partial(native.submit, settings), native=True)
            print("Review the attempt in Orders." if claimed else "No available job.")
        else:
            while True:
                claimed = queue.run_one(engine, settings)
                if args.once:
                    print("Review the simulation in Orders." if claimed else "No available job.")
                    return
                if not claimed:
                    time.sleep(3)
    except KeyboardInterrupt:
        print("Stopped. Check interrupted jobs before retrying.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
