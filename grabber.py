#!/usr/bin/env python3
"""
Automatic news grabber for AntiCorr.info.
Fetches RSS feeds and public Telegram web previews (t.me/s/...),
filters by anti-corruption/legal keywords, deduplicates, and saves
new items into database.json as hidden drafts (status=0).
"""
import argparse
import email.utils
import html
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.json')
CFG_PATH = os.path.join(BASE_DIR, 'grabber_sources.json')

USER_AGENT = 'Mozilla/5.0 (compatible; AntiCorrGrabber/1.0; +https://anticorr.info)'


def fetch_text(url, timeout=15):
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or 'utf-8'
        return raw.decode(charset, errors='replace')


def strip_html(raw):
    text = re.sub(r'<br\s*/?>', '\n', raw or '', flags=re.IGNORECASE)
    text = re.sub(r'</p\s*>', '\n\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = html.unescape(text)
    lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in text.splitlines()]
    return '\n'.join(ln for ln in lines if ln)


def norm_title(title):
    return re.sub(r'\W+', '', (title or '').lower())


def parse_timestamp(raw_date):
    if not raw_date:
        return int(time.time())
    raw_date = raw_date.strip()
    try:
        dt = email.utils.parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(raw_date.replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp())
    except Exception:
        return int(time.time())


def extract_rss_image(node, desc_html):
    enc = node.find('enclosure')
    if enc is not None:
        url = (enc.get('url') or '').strip()
        typ = (enc.get('type') or '').lower()
        if url and (not typ or typ.startswith('image/')):
            return url
    for sub in node.iter():
        tag = sub.tag.split('}')[-1].lower()
        if tag in ('content', 'thumbnail') and sub.get('url'):
            url = sub.get('url', '').strip()
            if url:
                return url
    m_img = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', desc_html or '', flags=re.IGNORECASE)
    return m_img.group(1).strip() if m_img else None


def parse_rss(xml_text, source_name):
    items = []
    root = ET.fromstring(xml_text)
    for node in root.findall('.//item'):
        title = (node.findtext('title') or '').strip()
        link = (node.findtext('link') or '').strip()
        desc = node.findtext('description') or ''
        pub = node.findtext('pubDate') or ''
        if not title or not link:
            continue
        clean_desc = strip_html(desc)
        items.append({
            'title': html.unescape(title),
            'link': link,
            'text': clean_desc,
            'created': parse_timestamp(pub),
            'source': source_name,
            'image': extract_rss_image(node, desc),
        })
    if not items:
        ns = {'a': 'http://www.w3.org/2005/Atom'}
        for entry in root.findall('.//a:entry', ns):
            title = (entry.findtext('a:title', '', ns) or '').strip()
            link_el = entry.find('a:link', ns)
            link = (link_el.get('href', '') if link_el is not None else '').strip()
            desc = entry.findtext('a:summary', '', ns) or entry.findtext('a:content', '', ns) or ''
            pub = entry.findtext('a:updated', '', ns) or entry.findtext('a:published', '', ns) or ''
            if not title or not link:
                continue
            items.append({
                'title': html.unescape(title),
                'link': link,
                'text': strip_html(desc),
                'created': parse_timestamp(pub),
                'source': source_name,
            })
    return items


def parse_telegram(html_text, source_name):
    items = []
    blocks = re.split(r'(?=<div class="tgme_widget_message_wrap)', html_text)
    for blk in blocks:
        m_post = re.search(r'data-post="([^"]+)"', blk)
        m_txt = re.search(
            r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
            blk,
            flags=re.DOTALL,
        )
        if not m_post or not m_txt:
            continue
        post_id = m_post.group(1).strip()
        link = f'https://t.me/{post_id}'
        clean = strip_html(m_txt.group(1))
        if len(clean) < 40:
            continue
        first_line = clean.splitlines()[0].strip()
        title = first_line[:140] + ('...' if len(first_line) > 140 else '')
        m_dt = re.search(r'<time[^>]+datetime="([^"]+)"', blk)
        ts = parse_timestamp(m_dt.group(1)) if m_dt else int(time.time())
        m_pic = re.search(r'tgme_widget_message_photo_wrap[^>]+background-image:url\([\'"]?([^\'")]+)[\'"]?\)', blk)
        items.append({
            'title': title,
            'link': link,
            'text': clean,
            'created': ts,
            'source': source_name,
            'image': html.unescape(m_pic.group(1).strip()) if m_pic else None,
        })
    return items


def infer_themes(title, text):
    blob = f'{title} {text}'.lower()
    themes = ['коррупция']
    rules = [
        ('взятк', 'взятка'),
        ('сизо', 'СИЗО'),
        ('арест', 'СИЗО'),
        ('чиновник', 'чиновники'),
        ('картел', 'нарушения'),
        ('нарушен', 'нарушения'),
        ('фас ', 'нарушения'),
        ('убийств', 'криминал'),
        ('разбо', 'криминал'),
        ('бандит', 'криминал'),
        ('грабеж', 'криминал'),
        ('ограбл', 'криминал'),
    ]
    for needle, tname in rules:
        if needle in blob and tname not in themes:
            themes.append(tname)
    return themes


def _find_article_body_in_json(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get('articleBody'), str) and len(obj['articleBody'].strip()) > 120:
            return obj['articleBody'].strip()
        for v in obj.values():
            res = _find_article_body_in_json(v)
            if res:
                return res
    elif isinstance(obj, list):
        for v in obj:
            res = _find_article_body_in_json(v)
            if res:
                return res
    return ''


def fetch_full_article(url):
    """Fetch full article text and og:image from an RSS article URL."""
    try:
        page_html = fetch_text(url, timeout=12)
    except Exception:
        return '', None

    og_img = None
    m_og = re.search(
        r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
        page_html,
        flags=re.IGNORECASE,
    ) or re.search(
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
        page_html,
        flags=re.IGNORECASE,
    )
    if m_og:
        og_img = html.unescape(m_og.group(1).strip())

    # 1. Try JSON-LD articleBody
    for m_ld in re.finditer(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        page_html,
        flags=re.DOTALL | re.IGNORECASE,
    ):
        try:
            data = json.loads(m_ld.group(1).strip())
            body = _find_article_body_in_json(data)
            if body:
                clean = strip_html(body)
                if len(clean) > 120:
                    return clean, og_img
        except Exception:
            pass

    # 2. Fallback: <article> or <main> or full HTML paragraphs
    cleaned = re.sub(
        r'<(script|style|noscript|nav|header|footer|aside|form|svg)\b[^>]*>.*?</\1>',
        ' ',
        page_html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    m_art = re.search(r'<article\b[^>]*>(.*?)</article>', cleaned, flags=re.DOTALL | re.IGNORECASE)
    if not m_art:
        m_art = re.search(r'<main\b[^>]*>(.*?)</main>', cleaned, flags=re.DOTALL | re.IGNORECASE)
    scope = m_art.group(1) if m_art else cleaned

    skip_re = re.compile(
        r'(подписывайтесь|читайте также|©|cookie|политика конфиденциальности|реклама|все права защищены)',
        flags=re.IGNORECASE,
    )
    paras = []
    for m_p in re.finditer(r'<p\b[^>]*>(.*?)</p>', scope, flags=re.DOTALL | re.IGNORECASE):
        txt = strip_html(m_p.group(1)).replace('\n', ' ').strip()
        if len(txt) < 40 or skip_re.search(txt):
            continue
        paras.append(txt)
    return '\n'.join(paras), og_img


def make_body_html(text, link, source_name):
    paras = [f'<p>{html.escape(p)}</p>' for p in text.splitlines() if p.strip()]
    if not paras:
        paras = ['<p>Материал подготовлен по сообщению источника.</p>']
    paras.append(
        f'<p><em>Источник: <a href="{html.escape(link)}" target="_blank" rel="noopener">'
        f'{html.escape(source_name)}</a></em></p>'
    )
    return ''.join(paras)


def main():
    parser = argparse.ArgumentParser(description='Grab anti-corruption news into database.json as drafts')
    parser.add_argument('--dry-run', action='store_true', help='Print matched items without saving')
    args = parser.parse_args()

    with open(CFG_PATH, 'r', encoding='utf-8') as f:
        cfg = json.load(f)

    if os.environ.get('GITHUB_EVENT_NAME') == 'schedule' and not cfg.get('auto_enabled', True):
        print('Auto-grabber is paused (auto_enabled=false). Skipping scheduled run.')
        return

    with open(DB_PATH, 'r', encoding='utf-8') as f:
        db = json.load(f)

    articles = db.get('articles', [])
    existing_links = {a.get('source_url') for a in articles if a.get('source_url')}
    existing_titles = {norm_title(a.get('title')) for a in articles if a.get('title')}
    max_nid = max((int(a.get('nid') or 0) for a in articles), default=0)

    keywords = [k.lower() for k in cfg.get('keywords', [])]
    max_per_run = int(cfg.get('max_per_run', 10))
    max_per_source = int(cfg.get('max_per_source', 3))
    added = []

    for src in cfg.get('sources', []):
        if not src.get('enabled', True):
            continue
        if len(added) >= max_per_run:
            break
        name = src['name']
        url = src['url']
        stype = src.get('type', 'rss')
        try:
            raw = fetch_text(url)
            parsed = parse_telegram(raw, name) if stype == 'telegram' else parse_rss(raw, name)
        except Exception as exc:
            print(f'[WARN] {name} ({url}): {exc}')
            continue

        src_count = 0
        for item in parsed:
            if len(added) >= max_per_run or src_count >= max_per_source:
                break
            nt = norm_title(item['title'])
            if item['link'] in existing_links or nt in existing_titles:
                continue
            blob = f"{item['title']} {item['text']}".lower()
            if src.get('filter_keywords', True) and keywords:
                if not any(kw in blob for kw in keywords):
                    continue

            if stype == 'rss':
                full_text, og_img = fetch_full_article(item['link'])
                if len(full_text) > len(item['text']) + 60:
                    item['text'] = full_text
                if not item.get('image') and og_img:
                    item['image'] = og_img

            if cfg.get('require_image', False) and not item.get('image'):
                continue

            max_nid += 1
            now = int(time.time())
            intro = item['text'][:220].rsplit(' ', 1)[0] + '...' if len(item['text']) > 220 else item['text']
            art = {
                'nid': max_nid,
                'type': cfg.get('default_type', 'news_full'),
                'title': item['title'],
                'status': 0,  # Saved as hidden draft for editor review
                'promote': 1,
                'sticky': 0,
                'created': item['created'],
                'changed': now,
                'alias': f'article/{max_nid}',
                'author': name,
                'rubrika': [],
                'theme': infer_themes(item['title'], item['text']),
                'regions': ['Россия'],
                'tags': [],
                'intro': intro,
                'summary': '',
                'body': make_body_html(item['text'], item['link'], name),
                'cover_image': None,
                'images': [],
                'video': None,
                'comments': [],
                'source_url': item['link'],
                'source_image': item.get('image'),
            }
            existing_links.add(item['link'])
            existing_titles.add(nt)
            added.append(art)
            src_count += 1

    if args.dry_run:
        print(f'DRY RUN: matched {len(added)} new drafts:')
        for a in added:
            print(f" - [{a['author']}] {a['title']} ({len(a['body'])} chars) ({a['source_url']})")
        return

    if not added:
        print('No new matching articles found.')
        return

    db['articles'] = added + articles
    db['articles'].sort(key=lambda x: int(x.get('created') or 0), reverse=True)
    with open(DB_PATH, 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    print(f'Added {len(added)} new draft articles to database.json.')


if __name__ == '__main__':
    main()
