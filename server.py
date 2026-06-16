#!/usr/bin/env python3
"""Paperless-NGX → Hermes/Discord Webhook Bridge.

Empfängt POST von Paperless (post-consumption webhook),
speichert die Notification als JSON-Datei für den Cron-Zusteller.
"""
import json
import os
import hmac
import hashlib
from datetime import datetime
from pathlib import Path

from flask import Flask, request, jsonify

app = Flask(__name__)

QUEUE_DIR = Path("/tmp/paperless-notify")
SECRET = os.environ.get("WEBHOOK_SECRET", "pprls-d7ac7ebe7310d09c")
PORT = int(os.environ.get("TOOL_PORT", "5115"))


@app.route("/webhook", methods=["POST"])
def paperless_webhook():
    """Empfängt Paperless post-consumption Webhook."""
    # HMAC validation (if Paperless sends it)
    sig = request.headers.get("X-Hub-Signature-256", "")
    body = request.get_data()
    if sig:
        expected = "sha256=" + hmac.new(
            SECRET.encode(), body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return jsonify({"error": "invalid signature"}), 403

    try:
        data = request.get_json(force=True)
    except Exception:
        data = {"raw": body.decode("utf-8", errors="replace")}

    # Ensure queue directory exists
    QUEUE_DIR.mkdir(parents=True, exist_ok=True)

    # Write notification file
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    fname = QUEUE_DIR / f"doc_{ts}.json"
    notification = {
        "timestamp": datetime.now().isoformat(),
        "document": data,
    }
    fname.write_text(json.dumps(notification, ensure_ascii=False, indent=2))

    return jsonify({"status": "queued", "file": str(fname)})


@app.route("/health")
def health():
    return jsonify({"status": "ok", "queue_size": len(list(QUEUE_DIR.glob("*.json"))) if QUEUE_DIR.exists() else 0})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
