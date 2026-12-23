import html
import re
from datetime import datetime
from urllib.parse import quote


def media_url(path):
    if not path:
        return ''
    if path.startswith(('http://', 'https://', '/')):
        return path
    return '/' + path


def fmt_date(ts):
    if not ts:
        return ''
    try:
        return datetime.fromtimestamp(int(ts)).strftime('%d.%m.%Y %H:%M')
    except Exception:
        return ''


def strip_tags(raw_html, max_len=180):
    if not raw_html:
        return ''
    text = re.sub(r'<[^>]+>', ' ', raw_html)
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > max_len:
        return text[:max_len].rsplit(' ', 1)[0] + '...'
    return text


def estimate_read_minutes(intro, body):
    raw = f'{intro or ""} {body or ""}'
    text = re.sub(r'<[^>]+>', ' ', raw)
    words = len(re.findall(r'\w+', html.unescape(text)))
    return max(1, round(words / 180))


def get_block_body(site, bid, default=''):
    for b in site.get('blocks', []):
        if b.get('bid') == bid:
            return b.get('body', default)
    return default


def render_layout(site, title, content_html, active_nav='home', query='', og_desc='', og_image='', og_url='', og_type='website'):
    site_name_raw = site.get('site_name', 'AntiCorr.info')
    site_name = html.escape(site_name_raw)
    if '.' in site_name_raw:
        left, right = site_name_raw.split('.', 1)
        brand_html = f'{html.escape(left)}<span>.{html.escape(right)}</span>'
    else:
        brand_html = site_name
    slogan = html.escape(site.get('site_slogan', 'События. Новости'))
    site_mail = html.escape(site.get('site_mail', 'info@stophap.tv'))
    copyright_html = get_block_body(
        site, 2,
        '<p>Полное или частичное копирование материалов сайта возможны только при обязательном указании автора и прямой гиперссылки на сайт.</p>'
    )

    def nav_cls(key):
        return ' class="active"' if active_nav == key else ''

    return f'''<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{html.escape(title)} — {site_name}</title>
  <link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
  <link rel="alternate" type="application/rss+xml" title="{site_name} RSS" href="/rss.xml">
  <script>
    (function(){{
      var t = localStorage.getItem('anticorr_theme');
      if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t);
      if (localStorage.getItem('anticorr_gh_token')) document.documentElement.classList.add('is-admin');
    }})();
  </script>
  <link rel="stylesheet" href="/static/style.css?v=4">
  <meta name="description" content="{html.escape(og_desc or f'{site_name} — {slogan}')}">
  <meta property="og:type" content="{html.escape(og_type)}">
  <meta property="og:title" content="{html.escape(title)} — {site_name}">
  <meta property="og:description" content="{html.escape(og_desc or f'{site_name} — {slogan}')}">
  {f'<meta property="og:image" content="{html.escape(og_image)}">' if og_image else ''}
  {f'<meta property="og:url" content="{html.escape(og_url)}">' if og_url else ''}
</head>
<body>
  <header class="site-header">
    <div class="container header-top">
      <div class="brand-wrap">
        <a href="/" class="brand">
          <span class="brand-name">{brand_html}</span>
          <span class="brand-slogan">{slogan}</span>
          <span class="age-badge" title="Информационная продукция для лиц старше 16 лет">16+</span>
        </a>
        <div class="brand-sub">ИА «Агентство Антикоррупционной Информации»</div>
      </div>
      <div class="header-actions">
        <form class="search-form" action="/" method="get">
          <input type="text" name="q" value="{html.escape(query)}" placeholder="Поиск по статьям...">
          <button type="submit">Найти</button>
        </form>
        <a href="/contact" class="btn-accent">Сообщить новость</a>
        <button type="button" id="themeToggle" class="theme-toggle" aria-label="Переключить тему" title="Светлая / тёмная тема">☾</button>
        <a id="adminHeaderBtn" href="/desk-8x4m/" class="btn-outline" style="display:none">Админка</a>
        <a href="/admin" class="btn-outline">Админка</a>
      </div>
    </div>
    <nav class="site-nav">
      <div class="container nav-wrap">
        <div class="nav-links" id="navLinks">
          <a href="/"{nav_cls('home')}>Все новости</a>
          <a href="/?type=reporter"{nav_cls('reporter')}>Наш Репортёр</a>
          <a href="/?type=video_band"{nav_cls('video_band')}>Видеолента</a>
          <a href="/?theme={quote('коррупция')}"{nav_cls('korrupciya')}>Коррупция</a>
          <a href="/?theme={quote('нарушения')}"{nav_cls('narusheniya')}>Нарушения</a>
          <a href="/?theme={quote('чиновники')}"{nav_cls('chinovniki')}>Чиновники</a>
          <a href="/?theme={quote('СИЗО')}"{nav_cls('sizo')}>СИЗО</a>
          <a href="/contact"{nav_cls('contact')}>Контакты и реквизиты</a>
        </div>
        <button type="button" id="navMoreBtn" class="nav-more" aria-label="Прокрутить меню вправо">›</button>
      </div>
    </nav>
  </header>

  <main class="container">
    {content_html}
  </main>

  <footer class="site-footer">
    <div class="container footer-grid">
      <div>
        <strong>{site_name}</strong> — {slogan}
        <div>{copyright_html}</div>
        <p style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:8px">Публикация и распространение информационной продукции категории <span class="age-badge" title="Информационная продукция для лиц старше 16 лет">16+</span></p>
      </div>
      <div>
        <strong>Редакция и реквизиты</strong>
        <p>E-mail: <a href="mailto:{site_mail}">{site_mail}</a></p>
        <p><a href="/contact">Отправить материал / Сообщить новость</a></p>
        <p><a href="/privacy/">Политика конфиденциальности</a></p>
        <p><a href="/admin">Панель администратора</a></p>
      </div>
    </div>
  </footer>
  <button id="backToTop" class="back-to-top" aria-label="Наверх" title="Наверх">↑</button>
  <script>
    (function(){{
      var btn = document.getElementById('backToTop');
      window.addEventListener('scroll', function(){{
        if (window.scrollY > 350) btn.classList.add('show');
        else btn.classList.remove('show');
      }}, {{passive: true}});
      btn.addEventListener('click', function(){{
        window.scrollTo({{top: 0, behavior: 'smooth'}});
      }});
      var nav = document.getElementById('navLinks');
      var more = document.getElementById('navMoreBtn');
      if (nav && more) {{
        var activeLink = nav.querySelector('a.active');
        if (activeLink) {{
          nav.scrollLeft = Math.max(0, activeLink.offsetLeft - (nav.clientWidth - activeLink.offsetWidth) / 2);
        }}
        function updateNavHint() {{
          var canScroll = nav.scrollWidth - nav.clientWidth - nav.scrollLeft > 8;
          more.classList.toggle('show', canScroll);
        }}
        nav.addEventListener('scroll', updateNavHint, {{passive: true}});
        window.addEventListener('resize', updateNavHint);
        more.addEventListener('click', function(){{
          nav.scrollBy({{left: 160, behavior: 'smooth'}});
        }});
        updateNavHint();
      }}
      if (localStorage.getItem('anticorr_gh_token')) {{
        var ab = document.getElementById('adminHeaderBtn');
        if (ab) ab.style.display = 'inline-block';
      }}
      var tBtn = document.getElementById('themeToggle');
      if (tBtn) {{
        function isDarkNow() {{
          var cur = document.documentElement.getAttribute('data-theme');
          if (cur === 'dark') return true;
          if (cur === 'light') return false;
          return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
        }}
        function syncThemeIcon() {{
          var dark = isDarkNow();
          tBtn.textContent = dark ? '☀' : '☾';
          tBtn.title = dark ? 'Включить светлую тему' : 'Включить тёмную тему';
        }}
        syncThemeIcon();
        tBtn.addEventListener('click', function() {{
          var next = isDarkNow() ? 'light' : 'dark';
          document.documentElement.setAttribute('data-theme', next);
          localStorage.setItem('anticorr_theme', next);
          syncThemeIcon();
        }});
      }}
    }})();
  </script>
</body>
</html>'''


def render_sidebar(db, top_themes, recent_articles):
    site = db['site']
    site_mail = html.escape(site.get('site_mail', 'info@stophap.tv'))
    tags_html = ''.join(
        f'<a class="tag-pill" href="/?theme={quote(name)}">{html.escape(name)} ({cnt})</a>'
        for name, cnt in top_themes
    )
    recent_html = ''.join(
        f'<li><a href="/article/{a["nid"]}">{html.escape(a["title"])}</a>'
        f'<div class="meta" style="margin:4px 0 0">{fmt_date(a.get("created"))}</div></li>'
        for a in recent_articles
    )

    return f'''<aside class="sidebar">
      <div class="widget">
        <h3>Сообщить новость</h3>
        <p style="font-size:14px;margin:0 0 12px">Есть факты нарушений, документы или видео? Напишите в редакцию.</p>
        <p style="font-size:13.5px;margin:0 0 12px">Почта редакции: <a href="mailto:{site_mail}">{site_mail}</a></p>
        <a href="/contact" class="btn-accent" style="width:100%;text-align:center">Отправить сообщение</a>
      </div>

      <div class="widget">
        <h3>Главные темы</h3>
        <div class="tag-cloud">{tags_html}</div>
      </div>

      <div class="widget">
        <h3>Последние материалы</h3>
        <ul class="sidebar-list">{recent_html}</ul>
      </div>
    </aside>'''


def render_home(db, articles, top_themes, recent_articles, page=1, per_page=12, heading='Лента новостей', filter_qs='', active_nav='home', query=''):
    total = len(articles)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    page_items = articles[start:start + per_page]

    hero_html = ''
    grid_items = page_items
    if page == 1 and page_items and not query and active_nav == 'home':
        hero = page_items[0]
        grid_items = page_items[1:]
        img = f'<img class="hero-img" src="{html.escape(media_url(hero["cover_image"]))}" alt="">' if hero.get('cover_image') else ''
        badge_txt = hero['theme'][0] if hero.get('theme') else (hero['rubrika'][0] if hero.get('rubrika') else 'Главное')
        excerpt = strip_tags(hero.get('intro') or hero.get('body'), 240)
        hero_html = f'''
        <article class="hero-card">
          {img}
          <div class="hero-body">
            <span class="badge">{html.escape(badge_txt)}</span>
            <h1 class="hero-title"><a href="/article/{hero["nid"]}">{html.escape(hero["title"])}</a></h1>
            <div class="meta">
              <span>{fmt_date(hero.get("created"))}</span>
              <a class="admin-card-edit" href="/desk-8x4m/?edit={hero["nid"]}" title="Редактировать" aria-label="Редактировать">✎</a>
            </div>
            <p class="excerpt">{html.escape(excerpt)}</p>
          </div>
        </article>'''

    cards = []
    for a in grid_items:
        img = f'<a href="/article/{a["nid"]}"><img class="card-img" src="{html.escape(media_url(a["cover_image"]))}" alt=""></a>' if a.get('cover_image') else ''
        badge_txt = a['theme'][0] if a.get('theme') else (a['rubrika'][0] if a.get('rubrika') else a.get('type', 'Новость'))
        excerpt = strip_tags(a.get('intro') or a.get('body'), 140)
        cards.append(f'''
        <article class="news-card">
          {img}
          <div class="card-body">
            <span class="badge">{html.escape(badge_txt)}</span>
            <h3 class="card-title"><a href="/article/{a["nid"]}">{html.escape(a["title"])}</a></h3>
            <p class="excerpt">{html.escape(excerpt)}</p>
            <div class="card-footer">
              <span>{fmt_date(a.get("created"))}</span>
              <a class="admin-card-edit" href="/desk-8x4m/?edit={a["nid"]}" title="Редактировать" aria-label="Редактировать">✎</a>
            </div>
          </div>
        </article>''')

    cards_html = '<div class="cards-grid">' + ''.join(cards) + '</div>' if cards else '<p>Материалы не найдены.</p>'

    # Pagination
    pag_links = []
    if total_pages > 1:
        for p in range(1, total_pages + 1):
            if p == 1 or p == total_pages or abs(p - page) <= 2:
                cls = 'page-link active' if p == page else 'page-link'
                sep = '&' if filter_qs else ''
                pag_links.append(f'<a class="{cls}" href="/?{filter_qs}{sep}page={p}">{p}</a>')
            elif pag_links and pag_links[-1] != '<span>...</span>':
                pag_links.append('<span>...</span>')
    pag_html = '<div class="pagination">' + ''.join(pag_links) + '</div>' if pag_links else ''

    sidebar_html = render_sidebar(db, top_themes, recent_articles)

    main_html = f'''
    <div class="main-grid">
      <div>
        <div class="section-head">
          <h2>{html.escape(heading)}</h2>
          <span style="font-size:13px;color:var(--ink-muted)">Всего: {total}</span>
        </div>
        {hero_html}
        {cards_html}
        {pag_html}
      </div>
      {sidebar_html}
    </div>'''
    return render_layout(db['site'], heading, main_html, active_nav=active_nav, query=query)


def get_related_articles(db, article, limit=3):
    themes = set(article.get('theme', []))
    nid = article.get('nid')
    candidates = []
    for a in db.get('articles', []):
        if a.get('nid') == nid or a.get('status', 1) != 1 or a.get('type') in ('panel', 'webform'):
            continue
        overlap = len(themes & set(a.get('theme', [])))
        if overlap > 0:
            candidates.append((overlap, a.get('created', 0), a))
    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [c[2] for c in candidates[:limit]]


def render_article(db, article, top_themes, recent_articles, comment_posted=False):
    cover_html = ''
    if article.get('cover_image') and article['cover_image'] not in (article.get('body') or ''):
        cover_html = f'<img class="article-cover" src="{html.escape(media_url(article["cover_image"]))}" alt="">'

    intro_html = f'<div class="article-intro">{article["intro"]}</div>' if article.get('intro') else ''

    # Show extra images if any are not already embedded in body
    body_str = article.get('body') or ''
    extra_imgs = [
        p for p in article.get('images', [])
        if p != article.get('cover_image') and p not in body_str
    ]
    gallery_html = ''
    if extra_imgs:
        gallery_html = '<div class="article-gallery" id="articleGallery">' + ''.join(
            f'<a href="{html.escape(media_url(p))}" data-idx="{i}"><img src="{html.escape(media_url(p))}" alt=""></a>'
            for i, p in enumerate(extra_imgs)
        ) + '''</div>
        <div id="lbModal" class="lb-modal" aria-hidden="true">
          <button type="button" class="lb-close" id="lbClose" aria-label="Закрыть">×</button>
          <button type="button" class="lb-nav lb-prev" id="lbPrev" aria-label="Предыдущее">‹</button>
          <img class="lb-img" id="lbImg" src="" alt="">
          <button type="button" class="lb-nav lb-next" id="lbNext" aria-label="Следующее">›</button>
          <div class="lb-counter" id="lbCounter"></div>
        </div>
        <script>
        (function() {
          var gal = document.getElementById('articleGallery');
          var modal = document.getElementById('lbModal');
          if (!gal || !modal) return;
          var links = Array.prototype.slice.call(gal.querySelectorAll('a'));
          var img = document.getElementById('lbImg');
          var cnt = document.getElementById('lbCounter');
          var prevBtn = document.getElementById('lbPrev');
          var nextBtn = document.getElementById('lbNext');
          var cur = 0;
          function show(idx) {
            cur = (idx + links.length) % links.length;
            img.src = links[cur].getAttribute('href');
            cnt.textContent = (cur + 1) + ' / ' + links.length;
            var multi = links.length > 1;
            prevBtn.style.display = multi ? 'flex' : 'none';
            nextBtn.style.display = multi ? 'flex' : 'none';
            cnt.style.display = multi ? 'block' : 'none';
            modal.classList.add('open');
          }
          function close() { modal.classList.remove('open'); img.src = ''; }
          links.forEach(function(a, i) {
            a.addEventListener('click', function(e) { e.preventDefault(); show(i); });
          });
          document.getElementById('lbClose').onclick = close;
          prevBtn.onclick = function(e) { e.stopPropagation(); show(cur - 1); };
          nextBtn.onclick = function(e) { e.stopPropagation(); show(cur + 1); };
          modal.onclick = function(e) { if (e.target === modal) close(); };
          document.addEventListener('keydown', function(e) {
            if (!modal.classList.contains('open')) return;
            if (e.key === 'Escape') close();
            else if (e.key === 'ArrowLeft') show(cur - 1);
            else if (e.key === 'ArrowRight') show(cur + 1);
          });
        })();
        </script>'''

    video_html = ''
    if article.get('video') and article['video'].get('url'):
        vurl = html.escape(article['video']['url'])
        video_html = f'<p style="margin-top:14px"><strong>Видео:</strong> <a href="{vurl}" target="_blank" rel="noopener">{vurl}</a></p>'

    tags = article.get('theme', []) + article.get('tags', []) + article.get('regions', [])
    tags_html = ''
    if tags:
        tags_html = '<div class="tag-cloud" style="margin-top:18px">' + ''.join(
            f'<a class="tag-pill" href="/?theme={quote(t)}">{html.escape(t)}</a>'
            for t in tags
        ) + '</div>'

    sidebar_html = render_sidebar(db, top_themes, recent_articles)

    art_url = f'https://anticorr.info/article/{article["nid"]}/'
    share_title = quote(article['title'])
    share_url = quote(art_url)
    share_html = f'''
          <div class="share-bar">
            <span style="font-size:13px;color:var(--ink-muted);font-weight:600">Поделиться:</span>
            <a class="share-btn" href="https://t.me/share/url?url={share_url}&text={share_title}" target="_blank" rel="noopener">Telegram</a>
            <a class="share-btn" href="https://vk.com/share.php?url={share_url}&title={share_title}" target="_blank" rel="noopener">ВКонтакте</a>
            <button type="button" class="share-btn" onclick="navigator.clipboard.writeText(location.href).then(()=>{{this.textContent='Ссылка скопирована';setTimeout(()=>this.textContent='Скопировать ссылку',2000)}})">Скопировать ссылку</button>
            <button type="button" class="share-btn" onclick="window.print()">Печать / PDF</button>
          </div>'''

    related = get_related_articles(db, article, limit=3)
    related_html = ''
    if related:
        rel_cards = []
        for r in related:
            rimg = f'<a href="/article/{r["nid"]}"><img class="card-img" style="height:130px" src="{html.escape(media_url(r["cover_image"]))}" alt=""></a>' if r.get('cover_image') else ''
            rel_cards.append(f'''
            <article class="news-card">
              {rimg}
              <div class="card-body" style="padding:12px">
                <h4 class="card-title" style="font-size:15px;margin-bottom:6px"><a href="/article/{r["nid"]}">{html.escape(r["title"])}</a></h4>
                <div class="card-footer" style="padding-top:6px"><span>{fmt_date(r.get("created"))}</span><a class="admin-card-edit" href="/desk-8x4m/?edit={r["nid"]}" title="Редактировать" aria-label="Редактировать">✎</a></div>
              </div>
            </article>''')
        related_html = f'''
        <section class="related-section">
          <div class="section-head"><h2>Похожие материалы</h2></div>
          <div class="related-grid">{"".join(rel_cards)}</div>
        </section>'''

    og_desc = strip_tags(article.get('intro') or article.get('body'), 200)
    cov = article.get('cover_image') or ''
    og_image = cov if cov.startswith(('http://', 'https://')) else (f'https://anticorr.info/{cov.lstrip("/")}' if cov else '')
    read_min = estimate_read_minutes(article.get('intro'), body_str)

    main_html = f'''
    <div id="readProgress" class="read-progress"></div>
    <div class="main-grid">
      <div>
        <article class="article-box" id="articleBox">
          <div class="meta">
            <span><a href="/">← На главную</a></span>
            <span>{fmt_date(article.get("created"))}</span>
            <span>~{read_min} мин чтения</span>
            {f'<span>Автор: {html.escape(article["author"])}</span>' if article.get("author") else ''}
            <span id="adminEditLinkWrap" style="display:none"><a href="/desk-8x4m/?edit={article["nid"]}" style="color:var(--accent);font-weight:600">Редактировать</a></span>
          </div>
          <h1>{html.escape(article["title"])}</h1>
          {cover_html}
          {intro_html}
          <div class="article-content">{body_str}</div>
          {video_html}
          {gallery_html}
          {tags_html}
          {share_html}
        </article>
        <script>
          (function() {{
            if (localStorage.getItem('anticorr_gh_token')) {{
              var el = document.getElementById('adminEditLinkWrap');
              if (el) el.style.display = 'inline';
            }}
            var bar = document.getElementById('readProgress');
            var art = document.getElementById('articleBox');
            if (bar && art) {{
              function updateProgress() {{
                var rect = art.getBoundingClientRect();
                var total = Math.max(1, art.offsetHeight - window.innerHeight * 0.6);
                var passed = Math.min(total, Math.max(0, -rect.top));
                bar.style.width = ((passed / total) * 100).toFixed(1) + '%';
              }}
              window.addEventListener('scroll', updateProgress, {{passive: true}});
              window.addEventListener('resize', updateProgress);
              updateProgress();
            }}
          }})();
        </script>

        {related_html}
      </div>
      {sidebar_html}
    </div>'''
    return render_layout(
        db['site'], article['title'], main_html, active_nav='',
        og_desc=og_desc, og_image=og_image, og_url=art_url, og_type='article'
    )


def render_contact(db, top_themes, recent_articles, sent=False):
    site = db['site']
    site_mail = html.escape(site.get('site_mail', 'info@stophap.tv'))
    send_msg_block = get_block_body(site, 8, '')
    ok_banner = '<div class="alert-ok">Ваше сообщение отправлено в редакцию и сохранено в админке!</div>' if sent else ''
    sidebar_html = render_sidebar(db, top_themes, recent_articles)

    main_html = f'''
    <div class="main-grid">
      <div>
        <div class="article-box">
          <h1>Контакты и реквизиты редакции</h1>
          <p><strong>Проект:</strong> {html.escape(site.get("site_name", "StopHap"))} — {html.escape(site.get("site_slogan", "События. Новости"))}</p>
          <p><strong>Электронная почта редакции:</strong> <a href="mailto:{site_mail}">{site_mail}</a></p>
          <div>{send_msg_block}</div>
          <hr style="border:none;border-top:1px solid var(--border);margin:20px 0">
          <h2>Сообщить новость / Предложить тему</h2>
          {ok_banner}
          <form method="post" action="/contact">
            <div class="form-group">
              <label>Ваше имя</label>
              <input type="text" name="name" required placeholder="Как к вам обращаться">
            </div>
            <div class="form-group">
              <label>Ваш E-mail или телефон</label>
              <input type="text" name="email" required placeholder="email@example.com">
            </div>
            <div class="form-group">
              <label>Заголовок / Тема</label>
              <input type="text" name="subject" required placeholder="Краткая суть новости">
            </div>
            <div class="form-group">
              <label>Текст сообщения</label>
              <textarea name="message" rows="6" required placeholder="Подробности..."></textarea>
            </div>
            <button type="submit" class="btn-accent">Отправить в редакцию</button>
          </form>
        </div>
      </div>
      {sidebar_html}
    </div>'''
    return render_layout(db['site'], 'Контакты и реквизиты', main_html, active_nav='contact')


def render_privacy(db, top_themes, recent_articles):
    site = db['site']
    site_mail = html.escape(site.get('site_mail', 'mail@anticorr.info'))
    sidebar_html = render_sidebar(db, top_themes, recent_articles)

    main_html = f'''
    <div class="main-grid">
      <div>
        <article class="article-box">
          <div class="meta"><span><a href="/">← На главную</a></span></div>
          <h1>Политика конфиденциальности и обработки персональных данных</h1>
          <div class="article-content">
            <p>Настоящая Политика определяет порядок обработки и защиты персональных данных пользователей сайта <strong>AntiCorr.info</strong> (Информационное агентство «Агентство Антикоррупционной информации», свидетельство о регистрации СМИ ИА № ФС 77-62850 от 31.08.2015, учредитель и главный редактор — Ильина Марина Викторовна) в соответствии с Федеральным законом от 27.07.2006 № 152-ФЗ «О персональных данных».</p>
            <h2>1. Какие данные обрабатываются</h2>
            <p>При отправке обращения через форму обратной связи на странице <a href="/contact/">Контакты</a> пользователь добровольно передаёт редакции следующие сведения: имя (или псевдоним), контактные данные для обратной связи (e-mail или номер телефона), тему и текст сообщения.</p>
            <h2>2. Цели обработки</h2>
            <p>Переданные сведения используются исключительно для связи с автором обращения, проверки присланной информации и подготовки редакционных ответов. Данные не передаются третьим лицам в рекламных или коммерческих целях.</p>
            <h2>3. Передача и хранение</h2>
            <p>Для технической доставки сообщений с формы обратной связи на электронную почту редакции используется сервис обработки форм Web3Forms. Сайт не использует сторонние рекламные трекеры и не продаёт пользовательские данные. В локальном хранилище браузера (<code>localStorage</code>) сохраняется только выбранная пользователем тема оформления (светлая или тёмная).</p>
            <h2>4. Права пользователя и контакты</h2>
            <p>Пользователь вправе в любой момент отозвать согласие на обработку персональных данных или запросить их удаление, направив письмо на электронную почту редакции: <a href="mailto:{site_mail}"><strong>{site_mail}</strong></a>.</p>
          </div>
        </article>
      </div>
      {sidebar_html}
    </div>'''
    return render_layout(db['site'], 'Политика конфиденциальности', main_html, active_nav='')
