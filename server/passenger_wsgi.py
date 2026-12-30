from app import Handler
from http.server import ThreadingHTTPServer
import os

application = Handler
port = int(os.environ.get("PORT", "8000"))
