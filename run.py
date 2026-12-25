import os
import sys
import socket
import uvicorn
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import config  # noqa: E402,F401  (loads .env)

def find_available_port(default_port=8000, max_tries=10):
    for port in range(default_port, default_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
    return default_port

if __name__ == "__main__":
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    port = find_available_port(int(os.getenv("PORT", "8000")))
    print("=" * 60)
    print(f"[*] Starting LeadFinder Platform on http://127.0.0.1:{port}")
    print(f"[*] Dashboard URL: http://127.0.0.1:{port}/")
    print(f"[*] API Documentation: http://127.0.0.1:{port}/docs")
    print("=" * 60)

    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False)
