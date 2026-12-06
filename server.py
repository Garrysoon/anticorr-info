import email.parser
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

import storage
import templates

HOST = os.environ.get('HOST', '0.0.0.0')
PORT = int(os.environ.get('PORT', '8080'))


def make_session_token(secret_key):
    ts = str(int(time.time()))
    sig = hmac.new(secret_key.encode('utf-8'), ts.encode('utf-8'), hashlib.sha256).hexdigest()
    return f"{ts}.{sig}"


def verify_session_token(token, secret_key, max_age=86400 * 7):
    if not token or '.' not in token:
        return False
    try:
        ts_str, sig = token.split('.', 1)
        expected = hmac.new(secret_key.encode('utf-8'), ts_str.encode('utf-8'), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return False
        if time.time() - int(ts_str) > max_age:
            return False
        return True
    except Exception:
        return False


def parse_multipart(content_type, body):
    raw = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode('utf-8') + body
    msg = email.parser.BytesParser().parsebytes(raw)
    files = []
    if msg.is_multipart():
        for part in msg.get_payload():
            disp = part.get('Content-Disposition', '')
            if 'filename=' in disp:
                filename = part.get_filename() or 'upload.bin'
                payload = part.get_payload(decode=True) or b''
                files.append((filename, payload))
    return files


class StopHapHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, format, *args):
        pass  # Keep console clean

    def send_html(self, html_str, status=200):
        data = html_str.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, status=200, extra_headers=None):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, location):
        self.send_response(303)
        self.send_header('Location', location)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def serve_file(self, root_dir, rel_path):
        rel_path = unquote(rel_path).lstrip('/').replace('\\', '/')
        full = os.path.abspath(os.path.join(root_dir, *rel_path.split('/')))
        root_abs = os.path.abspath(root_dir)
        if not full.startswith(root_abs + os.sep) and full != root_abs:
            self.send_error(403)
            return
        if not os.path.isfile(full):
            self.send_error(404)
            return
        ctype, _ = mimetypes.guess_type(full)
        with open(full, 'rb') as f:
            data = f.read()
        self.send_response(200)
        self.send_header('Content-Type', ctype or 'application/octet-stream')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_body(self):
        length = int(self.headers.get('Content-Length', '0') or '0')
        return self.rfile.read(length) if length > 0 else b''

    def is_authenticated(self):
        cfg = storage.load_admin_config()
        raw_cookie = self.headers.get('Cookie', '')
        c = cookies.SimpleCookie()
        c.load(raw_cookie)
        morsel = c.get('stophap_admin')
        return verify_session_token(morsel.value if morsel else '', cfg['secret_key'])

    def require_auth(self):
        if not self.is_authenticated():
            self.send_json({'error': 'Unauthorized'}, status=401)
            return False
        return True

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path.startswith('/static/'):
            return self.serve_file(os.path.join(storage.BASE_DIR, 'static'), path[len('/static/'):])
        if path.startswith('/media/'):
            return self.serve_file(storage.MEDIA_DIR, path[len('/media/'):])
        if path == '/admin':
            return self.serve_file(os.path.join(storage.BASE_DIR, 'static'), 'admin.html')

        # API GET
        if path == '/api/me':
            return self.send_json({'authenticated': self.is_authenticated()})
        if path == '/api/articles':
            if not self.require_auth():
                return
            db = storage.load_db()
            brief = [
                {
                    'nid': a['nid'],
                    'title': a['title'],
                    'type': a.get('type', 'news_full'),
                    'status': a.get('status', 1),
                    'theme': a.get('theme', []),
                    'created': a.get('created', 0),
                }
                for a in db['articles']
            ]
            return self.send_json({'articles': brief})
        if path.startswith('/api/articles/'):
            if not self.require_auth():
                return
            try:
                nid = int(path.split('/')[-1])
            except ValueError:
                return self.send_json({'error': 'Bad ID'}, status=400)
            db = storage.load_db()
            art = next((a for a in db['articles'] if a['nid'] == nid), None)
            if not art:
                return self.send_json({'error': 'Not found'}, status=404)
            return self.send_json({'article': art})
        if path == '/api/comments':
            if not self.require_auth():
                return
            db = storage.load_db()
            all_c = []
            for a in db['articles']:
                for c in a.get('comments', []):
                    all_c.append({**c, 'nid': a['nid'], 'article_title': a['title']})
            all_c.sort(key=lambda x: x.get('created', 0), reverse=True)
            return self.send_json({'comments': all_c})
        if path == '/api/messages':
            if not self.require_auth():
                return
            db = storage.load_db()
            return self.send_json({'messages': list(reversed(db.get('messages', [])))})
        if path == '/api/settings':
            if not self.require_auth():
                return
            db = storage.load_db()
            return self.send_json({'site': db['site']})

        # Public pages
        db = storage.load_db()
        top_themes = storage.get_top_themes(db)
        pub_articles = [a for a in db['articles'] if a.get('status', 1) == 1 and a.get('type') not in ('panel', 'webform')]
        recent = pub_articles[:6]

        if path == '/contact':
            sent = qs.get('sent', ['0'])[0] == '1'
            return self.send_html(templates.render_contact(db, top_themes, recent, sent=sent))

        m_art = re.match(r'^/article/(\d+)$', path)
        if m_art:
            nid = int(m_art.group(1))
            art = next((a for a in db['articles'] if a['nid'] == nid), None)
            if not art:
                return self.send_html(templates.render_layout(db['site'], 'Не найдено', '<div class="article-box" style="margin:24px 0"><h1>Статья не найдена</h1><p><a href="/">Вернуться на главную</a></p></div>'), status=404)
            posted = qs.get('commented', ['0'])[0] == '1'
            return self.send_html(templates.render_article(db, art, top_themes, recent, comment_posted=posted))

        if path == '/':
            q = qs.get('q', [''])[0].strip()
            theme = qs.get('theme', [''])[0].strip()
            atype = qs.get('type', [''])[0].strip()
            try:
                page = int(qs.get('page', ['1'])[0])
            except ValueError:
                page = 1

            filtered = pub_articles
            heading = 'Лента новостей'
            active_nav = 'home'
            filter_parts = []

            if atype:
                filtered = [a for a in filtered if a.get('type') == atype]
                heading = 'Наш Репортёр' if atype == 'reporter' else ('Видеолента' if atype == 'video_band' else atype)
                active_nav = atype
                filter_parts.append(f'type={atype}')
            if theme:
                filtered = [a for a in filtered if theme in a.get('theme', []) or theme in a.get('tags', []) or theme in a.get('regions', [])]
                heading = f'Тема: {theme}'
                nav_map = {'коррупция': 'korrupciya', 'нарушения': 'narusheniya', 'чиновники': 'chinovniki', 'СИЗО': 'sizo'}
                active_nav = nav_map.get(theme, '')
                filter_parts.append(f'theme={theme}')
            if q:
                ql = q.lower()
                filtered = [a for a in filtered if ql in (a.get('title', '') + ' ' + a.get('body', '')).lower()]
                heading = f'Поиск: «{q}»'
                active_nav = ''
                filter_parts.append(f'q={q}')

            return self.send_html(templates.render_home(
                db, filtered, top_themes, recent,
                page=page, heading=heading, filter_qs='&'.join(filter_parts),
                active_nav=active_nav, query=q
            ))

        self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self.read_body()

        # Public comment submit
        m_comm = re.match(r'^/article/(\d+)/comment$', path)
        if m_comm:
            nid = int(m_comm.group(1))
            form = parse_qs(body.decode('utf-8', errors='replace'))
            author = (form.get('author', ['Гость'])[0]).strip() or 'Гость'
            subject = (form.get('subject', [''])[0]).strip()
            cbody = (form.get('body', [''])[0]).strip()
            if cbody:
                db = storage.load_db()
                art = next((a for a in db['articles'] if a['nid'] == nid), None)
                if art:
                    art.setdefault('comments', []).append({
                        'cid': storage.get_next_cid(db),
                        'pid': 0,
                        'author': author,
                        'subject': subject,
                        'body': f'<p>{html.escape(cbody)}</p>',
                        'created': int(time.time()),
                    })
                    storage.save_db(db)
            return self.redirect(f'/article/{nid}?commented=1#comments')

        # Public contact submit
        if path == '/contact':
            form = parse_qs(body.decode('utf-8', errors='replace'))
            db = storage.load_db()
            db.setdefault('messages', []).append({
                'name': (form.get('name', [''])[0]).strip(),
                'email': (form.get('email', [''])[0]).strip(),
                'subject': (form.get('subject', [''])[0]).strip(),
                'message': (form.get('message', [''])[0]).strip(),
                'created': int(time.time()),
            })
            storage.save_db(db)
            return self.redirect('/contact?sent=1')

        # Auth endpoints
        if path == '/api/login':
            payload = json.loads(body.decode('utf-8') or '{}')
            cfg = storage.load_admin_config()
            if storage.verify_password(payload.get('password', ''), cfg['password_hash']):
                token = make_session_token(cfg['secret_key'])
                return self.send_json({'ok': True}, extra_headers=[
                    ('Set-Cookie', f'stophap_admin={token}; Path=/; HttpOnly; SameSite=Lax')
                ])
            return self.send_json({'ok': False, 'error': 'Неверный пароль'}, status=403)

        if path == '/api/logout':
            return self.send_json({'ok': True}, extra_headers=[
                ('Set-Cookie', 'stophap_admin=; Path=/; Max-Age=0; HttpOnly')
            ])

        if not self.require_auth():
            return

        if path == '/api/upload':
            ctype = self.headers.get('Content-Type', '')
            files = parse_multipart(ctype, body)
            if not files:
                return self.send_json({'ok': False, 'error': 'No file'}, status=400)
            orig_name, file_bytes = files[0]
            ext = os.path.splitext(orig_name)[1].lower()
            if ext not in ('.jpg', '.jpeg', '.png', '.gif', '.webp'):
                ext = '.jpg'
            safe_name = f"{int(time.time())}_{secrets.token_hex(4)}{ext}"
            upload_dir = os.path.join(storage.MEDIA_DIR, 'uploads')
            os.makedirs(upload_dir, exist_ok=True)
            with open(os.path.join(upload_dir, safe_name), 'wb') as f:
                f.write(file_bytes)
            return self.send_json({'ok': True, 'path': f'media/uploads/{safe_name}'})

        if path == '/api/articles':
            payload = json.loads(body.decode('utf-8') or '{}')
            db = storage.load_db()
            now = int(time.time())
            nid = storage.get_next_nid(db)
            cover = payload.get('cover_image')
            art = {
                'nid': nid,
                'type': payload.get('type', 'news_full'),
                'title': payload.get('title', 'Без названия'),
                'status': int(payload.get('status', 1)),
                'promote': 1,
                'sticky': 0,
                'created': now,
                'changed': now,
                'alias': f'article/{nid}',
                'author': 'Редакция',
                'rubrika': [],
                'theme': payload.get('theme', []),
                'regions': [],
                'tags': [],
                'intro': payload.get('intro', ''),
                'summary': '',
                'body': payload.get('body', ''),
                'cover_image': cover,
                'images': [cover] if cover else [],
                'video': None,
                'comments': [],
            }
            db['articles'].insert(0, art)
            storage.save_db(db)
            return self.send_json({'ok': True, 'nid': nid})

        if path == '/api/password':
            payload = json.loads(body.decode('utf-8') or '{}')
            pw = payload.get('password', '')
            if len(pw) < 6:
                return self.send_json({'ok': False, 'error': 'Too short'}, status=400)
            storage.update_admin_password(pw)
            return self.send_json({'ok': True})

        self.send_error(404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if not self.require_auth():
            return
        body = self.read_body()
        payload = json.loads(body.decode('utf-8') or '{}')

        if path.startswith('/api/articles/'):
            nid = int(path.split('/')[-1])
            db = storage.load_db()
            art = next((a for a in db['articles'] if a['nid'] == nid), None)
            if not art:
                return self.send_json({'error': 'Not found'}, status=404)
            art['title'] = payload.get('title', art['title'])
            art['type'] = payload.get('type', art['type'])
            art['status'] = int(payload.get('status', art['status']))
            art['theme'] = payload.get('theme', art['theme'])
            art['cover_image'] = payload.get('cover_image')
            art['intro'] = payload.get('intro', '')
            art['body'] = payload.get('body', '')
            art['changed'] = int(time.time())
            if art['cover_image'] and art['cover_image'] not in art.get('images', []):
                art.setdefault('images', []).insert(0, art['cover_image'])
            storage.save_db(db)
            return self.send_json({'ok': True})

        if path == '/api/settings':
            db = storage.load_db()
            db['site']['site_name'] = payload.get('site_name', db['site'].get('site_name', 'StopHap'))
            db['site']['site_slogan'] = payload.get('site_slogan', db['site'].get('site_slogan', ''))
            db['site']['site_mail'] = payload.get('site_mail', db['site'].get('site_mail', ''))
            for bid, key in ((2, 'copyright'), (8, 'contacts_block')):
                if key in payload:
                    blk = next((b for b in db['site'].get('blocks', []) if b.get('bid') == bid), None)
                    if blk:
                        blk['body'] = payload[key]
            storage.save_db(db)
            return self.send_json({'ok': True})

        self.send_error(404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if not self.require_auth():
            return

        m_art = re.match(r'^/api/articles/(\d+)$', path)
        if m_art:
            nid = int(m_art.group(1))
            db = storage.load_db()
            db['articles'] = [a for a in db['articles'] if a['nid'] != nid]
            storage.save_db(db)
            return self.send_json({'ok': True})

        m_comm = re.match(r'^/api/comments/(\d+)/(\d+)$', path)
        if m_comm:
            nid, cid = int(m_comm.group(1)), int(m_comm.group(2))
            db = storage.load_db()
            art = next((a for a in db['articles'] if a['nid'] == nid), None)
            if art:
                art['comments'] = [c for c in art.get('comments', []) if c.get('cid') != cid]
                storage.save_db(db)
            return self.send_json({'ok': True})

        self.send_error(404)


if __name__ == '__main__':
    storage.load_admin_config()
    srv = ThreadingHTTPServer((HOST, PORT), StopHapHandler)
    print(f"AntiCorr.info running at http://{HOST}:{PORT} (Admin: http://{HOST}:{PORT}/admin)")
    srv.serve_forever()
