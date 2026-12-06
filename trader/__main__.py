"""Point d'entrée : `python -m trader` démarre le bot et le dashboard (port $PORT, 8000 par défaut)."""
import uvicorn

from .api import create_app
from .config import get_settings

if __name__ == "__main__":
    s = get_settings()
    uvicorn.run(create_app(s), host="0.0.0.0", port=s.port, log_level="info")
