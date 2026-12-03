from urllib.parse import parse_qs

import socketio

from src.services.user import verify_token

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins="*")


@sio.event
async def connect(sid, environ, auth):
    token_auth = auth.get("token") if isinstance(auth, dict) else None
    token_query = environ.get("QUERY_STRING", "")

    token = token_auth or parse_qs(token_query).get("token", [None])[0]
    if not token:
        print(f"Connection attempt without token from {sid}")
        return False

    user = verify_token(token)
    if not user or not user.get("sub"):
        print(f"Invalid token for {sid}")
        return False

    print(f"Client connected: {sid}")
    await sio.save_session(sid, {"user": user["sub"]})
    return True


@sio.event
async def disconnect(sid):
    try:
        session = await sio.get_session(sid)
        username = session.get("user", "unknown") if isinstance(session, dict) else "unknown"
    except KeyError:
        username = "unauthenticated"
    print(f"{username} disconnected")
