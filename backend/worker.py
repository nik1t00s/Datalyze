import multiprocessing, sys, os

if __name__ == "__main__":
    multiprocessing.freeze_support()
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import argparse, json, threading
from backend.service import Service


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile-dir", required=True)
    args = parser.parse_args()
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    lock = threading.Lock()

    def send(value):
        with lock:
            try:
                print(
                    json.dumps(value, ensure_ascii=False, allow_nan=False), flush=True
                )
            except OSError:
                pass

    service = Service(args.profile_dir, send)
    try:
        for line in sys.stdin:
            request = None
            try:
                if len(line) > 5_000_000:
                    raise ValueError("Запрос слишком большой.")
                request = json.loads(line)
                result = service.handle(request["method"], request.get("params"))
                send(dict(id=request["id"], result=result))
                if request["method"] == "shutdown":
                    break
            except Exception as error:
                send(
                    dict(
                        id=request.get("id") if isinstance(request, dict) else None,
                        error=str(error),
                    )
                )
    finally:
        service.handle("shutdown")


if __name__ == "__main__":
    main()
