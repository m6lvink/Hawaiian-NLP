import json
import socket
import unicodedata
from pathlib import Path

root = Path(__file__).resolve().parent


def readJson(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def writeJson(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def rejectNetwork(*args, **kwargs):
    raise RuntimeError("This command runs offline")


def offline():
    socket.create_connection = rejectNetwork
    socket.socket.connect = rejectNetwork
