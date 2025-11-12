from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO

# Initialize extensions
limiter = Limiter(
    key_func=get_remote_address,  # Use client IP as the key for rate limiting
    storage_uri="memory://"  # Use in-memory storage for rate limits (or configure Redis, etc.)
)
socketio = SocketIO()