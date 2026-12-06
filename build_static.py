import hashlib
import html
import json
import os
import re
import shutil
from collections import Counter

import storage
import templates

BASE_DIR = storage.BASE_DIR
DOCS_DIR = os.path.join(BASE_DIR, 'docs')

TRANSLIT = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'h', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}


def slugify(text):
    out = []
    for ch in text.lower():
        if ch in TRANSLIT:
            out.append(TRANSLIT[ch])
        elif ch.isalnum():
            out.append(ch)
        elif ch in (' ', '-', '_'):
            out.append('-')
    s = re.sub(r'-+', '-', ''.join(out)).strip('-')
    if not s:
        s = hashlib.md5(text.encode('utf-8')).hexdigest()[:8]
    return s


def make_theme_slugs(db):
    slug_map = {}
    used = set()
    all_themes = set()
    for a in db['articles']:
        for t in a.get('theme', []) + a.get('tags', []) + a.get('regions', []):
            all_themes.add(t)
    for t in sorted(all_themes):
        s = slugify(t)
        if s in used:
            s = s + '-' + hashlib.md5(t.encode('utf-8')).hexdigest()[:4]
        used.add(s)
        slug_map[t] = s
    return slug_map


def adapt_links_for_static(page_html, theme_slugs):
    # Replace dynamic links with static directory URLs
    page_html = page_html.replace('<a href="/admin" class="btn-outline">Админка</a>', '')
    page_html = page_html.replace('<p><a href="/admin">Панель администратора</a></p>', '')
    page_html = page_html.replace('action="/" method="get"', 'action="/search/" method="get"')
    page_html = page_html.replace('href="/contact"', 'href="/contact/"')
    page_html = page_html.replace('href="/?type=reporter"', 'href="/type/reporter/"')
    page_html = page_html.replace('href="/?type=video_band"', 'href="/type/video_band/"')
    page_html = re.sub(r'href="/article/(\d+)"', r'href="/article/\1/"', page_html)

    def repl_theme(m):
        from urllib.parse import unquote
        tname = unquote(m.group(1))
        slug = theme_slugs.get(tname)
        if slug:
            return f'href="/theme/{slug}/"'
        return 'href="/"'

    page_html = re.sub(r'href="/\?theme=([^"&]+)"', repl_theme, page_html)
    return page_html


def write_page(rel_path, content_html, theme_slugs):
    full = os.path.join(DOCS_DIR, *rel_path.split('/'))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    final_html = adapt_links_for_static(content_html, theme_slugs)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(final_html)


def build_paginated_list(db, articles, top_themes, recent, base_rel, heading, active_nav, theme_slugs, per_page=12):
    total = len(articles)
    total_pages = max(1, (total + per_page - 1) // per_page)
    for p in range(1, total_pages + 1):
        rendered = templates.render_home(
            db, articles, top_themes, recent,
            page=p, per_page=per_page, heading=heading,
            filter_qs='', active_nav=active_nav, query=''
        )
        # Fix pagination links in rendered HTML
        def fix_pag(m):
            pnum = int(m.group(2))
            prefix = f'/{base_rel}/' if base_rel else '/'
            href = prefix if pnum == 1 else f'{prefix}page/{pnum}/'
            return f'<a class="{m.group(1)}" href="{href}">{pnum}</a>'

        rendered = re.sub(r'<a class="(page-link[^"]*)" href="/\?[^"]*page=(\d+)">\d+</a>', fix_pag, rendered)
        rel = f'{base_rel}/index.html' if (p == 1 and base_rel) else (
            'index.html' if p == 1 else (f'{base_rel}/page/{p}/index.html' if base_rel else f'page/{p}/index.html')
        )
        write_page(rel, rendered, theme_slugs)


def main():
    db = storage.load_db()
    if os.path.exists(DOCS_DIR):
        shutil.rmtree(DOCS_DIR)
    os.makedirs(DOCS_DIR, exist_ok=True)

    # CNAME & .nojekyll
    with open(os.path.join(DOCS_DIR, 'CNAME'), 'w', encoding='utf-8') as f:
        f.write('anticorr.info\n')
    with open(os.path.join(DOCS_DIR, '.nojekyll'), 'w', encoding='utf-8') as f:
        f.write('')

    # Copy static & media
    shutil.copytree(os.path.join(BASE_DIR, 'static'), os.path.join(DOCS_DIR, 'static'))
    for fname in ('admin.html', 'admin.js', 'admin.css', 'mobile_admin.html', 'admin_manifest.json'):
        fpath = os.path.join(DOCS_DIR, 'static', fname)
        if os.path.exists(fpath):
            os.remove(fpath)
    admin_dir = os.path.join(DOCS_DIR, 'desk-8x4m')
    os.makedirs(admin_dir, exist_ok=True)
    shutil.copy2(os.path.join(BASE_DIR, 'static', 'mobile_admin.html'), os.path.join(admin_dir, 'index.html'))
    shutil.copy2(os.path.join(BASE_DIR, 'static', 'admin_manifest.json'), os.path.join(admin_dir, 'manifest.json'))
    shutil.copytree(storage.MEDIA_DIR, os.path.join(DOCS_DIR, 'media'))

    top_themes = storage.get_top_themes(db)
    pub_articles = [a for a in db['articles'] if a.get('status', 1) == 1 and a.get('type') not in ('panel', 'webform')]
    recent = pub_articles[:6]
    theme_slugs = make_theme_slugs(db)

    # 1. Home pages
    build_paginated_list(db, pub_articles, top_themes, recent, '', 'Лента новостей', 'home', theme_slugs)

    # 2. Type pages
    for tkey, ttitle in (('reporter', 'Наш Репортёр'), ('video_band', 'Видеолента')):
        items = [a for a in pub_articles if a.get('type') == tkey]
        build_paginated_list(db, items, top_themes, recent, f'type/{tkey}', ttitle, tkey, theme_slugs)

    # 3. Theme pages
    nav_map = {'коррупция': 'korrupciya', 'нарушения': 'narusheniya', 'чиновники': 'chinovniki', 'СИЗО': 'sizo'}
    for tname, slug in theme_slugs.items():
        items = [
            a for a in pub_articles
            if tname in a.get('theme', []) or tname in a.get('tags', []) or tname in a.get('regions', [])
        ]
        if items:
            build_paginated_list(db, items, top_themes, recent, f'theme/{slug}', f'Тема: {tname}', nav_map.get(tname, ''), theme_slugs)

    site_mail = html.escape(db['site'].get('site_mail', 'mail@anticorr.info'))

    # 4. Article pages (replace POST comment form with static notice)
    for a in pub_articles:
        art_html = templates.render_article(db, a, top_themes, recent, comment_posted=False)
        art_html = re.sub(
            r'<h3 style="margin-top:22px">Оставить комментарий</h3>.*?</form>',
            f'<p style="margin-top:18px;color:var(--ink-muted)">Чтобы прислать отклик или дополнение к материалу, напишите в редакцию: <a href="mailto:{site_mail}">{site_mail}</a>.</p>',
            art_html,
            flags=re.DOTALL
        )
        write_page(f'article/{a["nid"]}/index.html', art_html, theme_slugs)

    # 5. Contact page (static)
    contact_html = templates.render_contact(db, top_themes, recent, sent=False)
    static_contact_form = f'''
          <div id="sentAlert" class="alert-ok" style="display:none">
            Выберите удобный способ отправки (письмо уже заполнено), либо скопируйте текст и отправьте на <a href="mailto:{site_mail}"><strong>{site_mail}</strong></a>:
            <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
              <a id="wmYandex" href="#" target="_blank" rel="noopener" class="btn-accent">Яндекс Почта</a>
              <a id="wmGmail" href="#" target="_blank" rel="noopener" class="btn-accent">Gmail</a>
              <a id="wmMailru" href="#" target="_blank" rel="noopener" class="btn-accent">Mail.ru</a>
              <a id="wmMailto" href="#" class="btn-outline" style="color:var(--ink);border-color:var(--border)">Почтовая программа</a>
            </div>
          </div>
          <form id="contactForm">
            <div class="form-group">
              <label>Ваше имя</label>
              <input type="text" id="cfName" required placeholder="Как к вам обращаться">
            </div>
            <div class="form-group">
              <label>Ваш E-mail или телефон</label>
              <input type="text" id="cfContact" required placeholder="email@example.com">
            </div>
            <div class="form-group">
              <label>Заголовок / Тема</label>
              <input type="text" id="cfSubject" required placeholder="Краткая суть новости">
            </div>
            <div class="form-group">
              <label>Текст сообщения</label>
              <textarea id="cfMessage" rows="6" required placeholder="Подробности..."></textarea>
            </div>
            <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
              <button type="submit" class="btn-accent">Подготовить письмо к отправке</button>
              <button type="button" id="copyMsgBtn" class="btn-outline" style="color:var(--ink);border-color:var(--border)">Скопировать текст</button>
            </div>
          </form>
          <p style="margin-top:14px;font-size:13.5px;color:var(--ink-muted)">Прямая почта редакции: <a href="mailto:{site_mail}"><strong>{site_mail}</strong></a></p>
          <script>
            (function() {{
              function buildBody() {{
                const name = document.getElementById('cfName').value.trim();
                const contact = document.getElementById('cfContact').value.trim();
                const msg = document.getElementById('cfMessage').value.trim();
                return 'Имя: ' + name + '\\nКонтакт для связи: ' + contact + '\\n\\n' + msg;
              }}
              document.getElementById('contactForm').addEventListener('submit', function(e) {{
                e.preventDefault();
                const subj = encodeURIComponent(document.getElementById('cfSubject').value.trim() || 'Сообщение с сайта AntiCorr.info');
                const body = encodeURIComponent(buildBody());
                const to = encodeURIComponent('{site_mail}');
                document.getElementById('wmYandex').href = 'https://mail.yandex.ru/compose?to=' + to + '&subject=' + subj + '&body=' + body;
                document.getElementById('wmGmail').href = 'https://mail.google.com/mail/?view=cm&to=' + to + '&su=' + subj + '&body=' + body;
                document.getElementById('wmMailru').href = 'https://e.mail.ru/compose/?to=' + to + '&subject=' + subj + '&body=' + body;
                document.getElementById('wmMailto').href = 'mailto:{site_mail}?subject=' + subj + '&body=' + body;
                document.getElementById('sentAlert').style.display = 'block';
                document.getElementById('sentAlert').scrollIntoView({{behavior: 'smooth', block: 'nearest'}});
              }});
              document.getElementById('copyMsgBtn').addEventListener('click', function() {{
                const subj = document.getElementById('cfSubject').value.trim();
                const fullText = 'Кому: {site_mail}\\nТема: ' + subj + '\\n\\n' + buildBody();
                navigator.clipboard.writeText(fullText).then(() => {{
                  const btn = document.getElementById('copyMsgBtn');
                  btn.textContent = 'Скопировано!';
                  setTimeout(() => btn.textContent = 'Скопировать текст', 2000);
                }});
              }});
            }})();
          </script>'''
    contact_html = re.sub(
        r'<form method="post" action="/contact">.*?</form>',
        static_contact_form,
        contact_html,
        flags=re.DOTALL
    )
    write_page('contact/index.html', contact_html, theme_slugs)

    # 6. Search page + search_index.json
    search_index = [
        {
            'nid': a['nid'],
            'title': a['title'],
            'date': templates.fmt_date(a.get('created')),
            'excerpt': templates.strip_tags(a.get('intro') or a.get('body'), 160),
            'cover': a.get('cover_image'),
            'text': (a.get('title', '') + ' ' + templates.strip_tags(a.get('body'), 1000)).lower(),
        }
        for a in pub_articles
    ]
    with open(os.path.join(DOCS_DIR, 'search_index.json'), 'w', encoding='utf-8') as f:
        json.dump(search_index, f, ensure_ascii=False)

    sidebar_html = templates.render_sidebar(db, top_themes, recent)
    search_body = f'''
    <div class="main-grid">
      <div>
        <div class="section-head">
          <h2 id="searchTitle">Поиск по материалам</h2>
        </div>
        <div id="searchResults" class="cards-grid"></div>
      </div>
      {sidebar_html}
    </div>
    <script>
    (async () => {{
      const q = new URLSearchParams(location.search).get('q') || '';
      document.querySelector('.search-form input').value = q;
      document.getElementById('searchTitle').textContent = q ? 'Поиск: «' + q + '»' : 'Поиск по материалам';
      const res = await fetch('/search_index.json');
      const items = await res.json();
      const ql = q.trim().toLowerCase();
      const found = ql ? items.filter(i => i.text.includes(ql)) : items.slice(0, 20);
      const box = document.getElementById('searchResults');
      if (!found.length) {{ box.innerHTML = '<p>Ничего не найдено.</p>'; return; }}
      box.innerHTML = found.slice(0, 40).map(a => `
        <article class="news-card">
          ${{a.cover ? `<a href="/article/${{a.nid}}/"><img class="card-img" src="/${{a.cover}}" alt=""></a>` : ''}}
          <div class="card-body">
            <h3 class="card-title"><a href="/article/${{a.nid}}/">${{a.title}}</a></h3>
            <p class="excerpt">${{a.excerpt}}</p>
            <div class="card-footer"><span>${{a.date}}</span></div>
          </div>
        </article>
      `).join('');
    }})();
    </script>'''
    write_page('search/index.html', templates.render_layout(db['site'], 'Поиск', search_body, active_nav=''), theme_slugs)

    # 7. 404.html
    not_found_body = f'''
    <div class="main-grid">
      <div>
        <div class="article-box">
          <h1>Страница не найдена (404)</h1>
          <p>Запрошенный материал не найден или был перемещен. Воспользуйтесь поиском или перейдите на главную ленту новостей.</p>
          <p style="margin-top:16px"><a href="/" class="btn-accent">На главную</a></p>
        </div>
      </div>
      {sidebar_html}
    </div>'''
    write_page('404.html', templates.render_layout(db['site'], 'Страница не найдена', not_found_body, active_nav=''), theme_slugs)

    # 8. robots.txt
    with open(os.path.join(DOCS_DIR, 'robots.txt'), 'w', encoding='utf-8') as f:
        f.write("User-agent: *\nAllow: /\nSitemap: https://anticorr.info/sitemap.xml\n")

    # 9. sitemap.xml
    from datetime import datetime, timezone
    sm_urls = [
        '<url><loc>https://anticorr.info/</loc><priority>1.0</priority></url>',
        '<url><loc>https://anticorr.info/contact/</loc><priority>0.5</priority></url>',
    ]
    for a in pub_articles:
        ts = a.get('changed') or a.get('created') or 0
        lastmod = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime('%Y-%m-%d') if ts else ''
        lm_tag = f'<lastmod>{lastmod}</lastmod>' if lastmod else ''
        sm_urls.append(f'<url><loc>https://anticorr.info/article/{a["nid"]}/</loc>{lm_tag}<priority>0.8</priority></url>')
    with open(os.path.join(DOCS_DIR, 'sitemap.xml'), 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(sm_urls) + '\n</urlset>\n')

    # 10. rss.xml (latest 30)
    from email.utils import formatdate
    rss_items = []
    for a in pub_articles[:30]:
        link = f'https://anticorr.info/article/{a["nid"]}/'
        desc = html.escape(templates.strip_tags(a.get('intro') or a.get('body'), 300))
        pub_dt = formatdate(int(a.get('created') or 0), usegmt=True)
        rss_items.append(
            f'<item><title>{html.escape(a["title"])}</title><link>{link}</link><guid>{link}</guid>'
            f'<pubDate>{pub_dt}</pubDate><description>{desc}</description></item>'
        )
    rss_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel>'
        '<title>AntiCorr.info — События. Новости</title>'
        '<link>https://anticorr.info/</link>'
        '<description>Независимый информационно-правовой портал</description>'
        '<language>ru</language>'
        + ''.join(rss_items) +
        '</channel></rss>\n'
    )
    with open(os.path.join(DOCS_DIR, 'rss.xml'), 'w', encoding='utf-8') as f:
        f.write(rss_xml)

    print(f"Static site built in {DOCS_DIR}: {len(pub_articles)} articles")


if __name__ == '__main__':
    main()
