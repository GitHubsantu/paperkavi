import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
        proxy_headers=False,
        access_log=False,
        limit_concurrency=64,
    )
