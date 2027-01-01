"""Simple token-based auth for zzoDrive LAN mode."""
import hmac
import secrets

from flask import request, Response, jsonify

from . import config

# True when the server was started bound to the LAN (--mobile / ZZODRIVE_LAN).
# In that state a missing access token must FAIL CLOSED for remote clients
# instead of silently turning into an unauthenticated public server.
_LAN_BOUND = False


def set_lan_bind(bound):
    """Called by run.py at startup to record whether we are bound to the LAN."""
    global _LAN_BOUND
    _LAN_BOUND = bool(bound)


def is_lan_bound():
    return _LAN_BOUND


def is_lan_mode():
    """LAN mode is on if access token is set."""
    return bool(config.get("ZZODRIVE_ACCESS_TOKEN"))


def get_or_create_token():
    """Get or generate an access token."""
    token = config.get("ZZODRIVE_ACCESS_TOKEN")
    if not token:
        token = secrets.token_urlsafe(16)
        config.set_value("ZZODRIVE_ACCESS_TOKEN", token)
    return token


def regenerate_token():
    token = secrets.token_urlsafe(16)
    config.set_value("ZZODRIVE_ACCESS_TOKEN", token)
    return token


def _is_local_request():
    return request.remote_addr in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def _token_ok(candidate, token):
    """Constant-time token comparison (avoids leaking a prefix via timing)."""
    if not candidate or not token:
        return False
    try:
        return hmac.compare_digest(str(candidate).encode("utf-8"), str(token).encode("utf-8"))
    except (TypeError, ValueError):
        return False


def _lan_locked_response(api=False):
    if api or request.path.startswith("/api/"):
        return jsonify({
            "error": "LAN access is on but the access token is disabled. "
                     "Close zzoDrive and start it normally to disable LAN access."
        }), 403
    return Response(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>zzoDrive</title></head>"
        "<body style='font-family:-apple-system,sans-serif;padding:40px'>"
        "<h2>zzoDrive LAN access is locked</h2>"
        "<p>LAN mode is running but the access token has been disabled. "
        "Close zzoDrive and start it normally to turn off LAN access.</p>"
        "</body></html>",
        status=403,
        mimetype="text/html",
    )


def check_auth():
    """Return None if OK, or a Response to send back."""
    # Public share links have their own token/code checks (see /s/<token>).
    if request.path == "/s" or request.path.startswith("/s/"):
        return None
    if not is_lan_mode():
        # Fail closed: if the server is bound to the LAN and no token exists,
        # remote clients are rejected. Localhost (the owner's computer) still works.
        if _LAN_BOUND and not _is_local_request():
            return _lan_locked_response()
        return None

    # Localhost is always allowed (owner's own computer) — v2.0.1
    if _is_local_request():
        return None

    token = config.get("ZZODRIVE_ACCESS_TOKEN")

    # 1) check cookie
    if _token_ok(request.cookies.get("zzodrive_token"), token):
        return None

    # 2) check query param (?token=xxx)
    if _token_ok(request.args.get("token"), token):
        # don't redirect, just allow; cookie is set in after_request
        return None

    # 3) check Authorization: Bearer
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer ") and _token_ok(auth_header[7:], token):
        return None

    # 4) check Basic auth (username = zzodrive, password = token)
    basic = request.authorization
    if basic and _token_ok(basic.password, token):
        return None

    # Not authorized — return 401 with instructions
    if request.path.startswith("/api/"):
        return jsonify({"error": "Unauthorized. Provide ?token=... or set the cookie."}), 401

    # WebDAV clients (Finder, Windows Explorer) only understand HTTP Basic auth,
    # so advertise the challenge instead of returning the HTML login page.
    if request.path == "/dav" or request.path.startswith("/dav/"):
        resp = Response("Unauthorized", status=401, mimetype="text/plain")
        resp.headers["WWW-Authenticate"] = 'Basic realm="zzoDrive"'
        return resp

    # HTML page for browser
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>zzoDrive — Access</title>
<style>
body {{ font-family: -apple-system, sans-serif; background:#f7f8fa; display:flex; align-items:center; justify-content:center; min-height:100vh; margin:0; }}
.box {{ background:#fff; border-radius:12px; padding:32px; max-width:420px; width:100%; box-shadow:0 10px 30px rgba(0,0,0,.1); }}
h1 {{ margin:0 0 12px; font-size:1.4rem; }}
p {{ color:#6b7280; font-size:0.95rem; }}
input {{ width:100%; padding:12px; border:1px solid #e5e7eb; border-radius:8px; font-size:1rem; margin-top:8px; box-sizing:border-box; }}
button {{ width:100%; padding:12px; background:#4f7cff; color:#fff; border:none; border-radius:8px; font-size:1rem; font-weight:600; cursor:pointer; margin-top:12px; }}
button:hover {{ background:#3a66e0; }}
code {{ background:#f3f4f6; padding:2px 6px; border-radius:4px; font-size:0.85rem; word-break:break-all; }}
</style></head><body>
<div class="box">
  <h1>zzoDrive</h1>
  <p>Enter your access token to continue. Your token is in <code>~/.zzodrive/config.env</code>.</p>
  <form method="get" action="{request.path}">
    <input type="password" name="token" placeholder="Access token" autofocus required>
    <button type="submit">Unlock</button>
  </form>
</div>
</body></html>"""
    return Response(html, status=401, mimetype="text/html")


def install_middleware(app):
    """Register the auth check as a before_request handler."""

    @app.before_request
    def _auth_gate():
        # skip static files
        if request.path.startswith("/static/"):
            return None
        return check_auth()


def cookie_from_token(token):
    """Helper for setting the cookie after a successful ?token= login."""
    return token
