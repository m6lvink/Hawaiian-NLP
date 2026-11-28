import json
import socket
import unicodedata
from pathlib import Path

root = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def reject_network(*args, **kwargs):
    raise RuntimeError("This command runs offline")


def offline():
    """Block network access so the scripts only use the local files."""
    socket.create_connection = reject_network
    socket.socket.connect = reject_network
