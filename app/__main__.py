import sys

import uvicorn

if __name__ == "__main__":
    owner = sys.argv[1:] == ["owner"]
    if sys.argv[1:] and not owner:
        raise SystemExit("Usage: python -m app [owner]")
    uvicorn.run(
        "app.main:create_owner" if owner else "app.main:create_app",
        factory=True,
        host="127.0.0.1",
        port=8001 if owner else 8000,
        proxy_headers=False,
        access_log=False,
        limit_concurrency=64,
    )
