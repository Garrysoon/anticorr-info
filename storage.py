import json
import os
import threading
import time
import hashlib
import secrets
from collections import Counter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.json')
ADMIN_CFG_PATH = os.path.join(BASE_DIR, 'admin_config.json')
MEDIA_DIR = os.path.join(BASE_DIR, 'media')

_lock = threading.RLock()


def load_db():
    with _lock:
        with open(DB_PATH, 'r', encoding='utf-8') as f:
            db = json.load(f)
        if 'messages' not in db:
            db['messages'] = []
        return db


def save_db(db):
    with _lock:
        tmp_path = DB_PATH + '.tmp'
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(db, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, DB_PATH)


def hash_password(password, salt=None):
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 100000)
    return f"{salt}${dk.hex()}"


def verify_password(password, stored):
    try:
        salt, hex_dk = stored.split('$', 1)
        return hash_password(password, salt) == stored
    except Exception:
        return False


def load_admin_config():
    with _lock:
        if not os.path.exists(ADMIN_CFG_PATH):
            cfg = {
                'password_hash': hash_password('admin123'),
                'secret_key': secrets.token_hex(32),
            }
            with open(ADMIN_CFG_PATH, 'w', encoding='utf-8') as f:
                json.dump(cfg, f, indent=2)
            return cfg
        with open(ADMIN_CFG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)


def update_admin_password(new_password):
    with _lock:
        cfg = load_admin_config()
        cfg['password_hash'] = hash_password(new_password)
        with open(ADMIN_CFG_PATH, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, indent=2)


def get_top_themes(db, limit=15):
    c = Counter()
    for a in db['articles']:
        if a.get('status', 1) == 1:
            for t in a.get('theme', []):
                c[t] += 1
    return c.most_common(limit)


def get_next_nid(db):
    max_nid = max((int(a.get('nid', 0)) for a in db['articles']), default=0)
    return max_nid + 1


def get_next_cid(db):
    max_cid = 0
    for a in db['articles']:
        for c in a.get('comments', []):
            max_cid = max(max_cid, int(c.get('cid', 0)))
    return max_cid + 1
