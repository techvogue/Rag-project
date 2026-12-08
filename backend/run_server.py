import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        access_log=False,
        server_header=False,
        proxy_headers=False,  # the app reads X-Forwarded-For itself, see TRUSTED_PROXY_COUNT
    )
