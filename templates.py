import html
import re
from datetime import datetime
from urllib.parse import quote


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


def get_block_body(site, bid, default=''):
    for b in site.get('blocks', []):
        if b.get('bid') == bid:
            return b.get('body', default)
    return default


def render_layout(site, title, content_html, active_nav='home', query=''):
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
  <title>{html.escape(title)} — {site_name}</title>
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <header class="site-header">
    <div class="container header-top">
      <a href="/" class="brand">
        <span class="brand-name">{brand_html}</span>
        <span class="brand-slogan">{slogan}</span>
      </a>
      <div class="header-actions">
        <form class="search-form" action="/" method="get">
          <input type="text" name="q" value="{html.escape(query)}" placeholder="Поиск по статьям...">
          <button type="submit">Найти</button>
        </form>
        <a href="/contact" class="btn-accent">Сообщить новость</a>
        <a href="/admin" class="btn-outline">Админка</a>
      </div>
    </div>
    <nav class="site-nav">
      <div class="container nav-links">
        <a href="/"{nav_cls('home')}>Все новости</a>
        <a href="/?type=reporter"{nav_cls('reporter')}>Наш Репортёр</a>
        <a href="/?type=video_band"{nav_cls('video_band')}>Видеолента</a>
        <a href="/?theme={quote('коррупция')}"{nav_cls('korrupciya')}>Коррупция</a>
        <a href="/?theme={quote('нарушения')}"{nav_cls('narusheniya')}>Нарушения</a>
        <a href="/?theme={quote('чиновники')}"{nav_cls('chinovniki')}>Чиновники</a>
        <a href="/?theme={quote('СИЗО')}"{nav_cls('sizo')}>СИЗО</a>
        <a href="/contact"{nav_cls('contact')}>Контакты и реквизиты</a>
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
      </div>
      <div>
        <strong>Редакция и реквизиты</strong>
        <p>E-mail: <a href="mailto:{site_mail}">{site_mail}</a></p>
        <p><a href="/contact">Отправить материал / Сообщить новость</a></p>
        <p><a href="/admin">Панель администратора</a></p>
      </div>
    </div>
  </footer>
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
    if page == 1 and page_items and not query:
        hero = page_items[0]
        grid_items = page_items[1:]
        img = f'<img class="hero-img" src="/{html.escape(hero["cover_image"])}" alt="">' if hero.get('cover_image') else ''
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
              <span>Комментариев: {len(hero.get("comments", []))}</span>
            </div>
            <p class="excerpt">{html.escape(excerpt)}</p>
          </div>
        </article>'''

    cards = []
    for a in grid_items:
        img = f'<a href="/article/{a["nid"]}"><img class="card-img" src="/{html.escape(a["cover_image"])}" alt=""></a>' if a.get('cover_image') else ''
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
              <span>Коммент.: {len(a.get("comments", []))}</span>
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
        {hero_html}
        <div class="section-head">
          <h2>{html.escape(heading)}</h2>
          <span style="font-size:13px;color:var(--ink-muted)">Всего: {total}</span>
        </div>
        {cards_html}
        {pag_html}
      </div>
      {sidebar_html}
    </div>'''
    return render_layout(db['site'], heading, main_html, active_nav=active_nav, query=query)


def render_article(db, article, top_themes, recent_articles, comment_posted=False):
    cover_html = ''
    if article.get('cover_image') and article['cover_image'] not in (article.get('body') or ''):
        cover_html = f'<img class="article-cover" src="/{html.escape(article["cover_image"])}" alt="">'

    intro_html = f'<div class="article-intro">{article["intro"]}</div>' if article.get('intro') else ''

    # Show extra images if any are not already embedded in body
    body_str = article.get('body') or ''
    extra_imgs = [
        p for p in article.get('images', [])
        if p != article.get('cover_image') and p not in body_str
    ]
    gallery_html = ''
    if extra_imgs:
        gallery_html = '<div class="article-gallery">' + ''.join(
            f'<a href="/{html.escape(p)}" target="_blank"><img src="/{html.escape(p)}" alt=""></a>'
            for p in extra_imgs
        ) + '</div>'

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

    comments = article.get('comments', [])
    comments_list = ''.join(f'''
      <div class="comment-item">
        <div class="comment-head">
          <strong>{html.escape(c.get("author") or "Гость")}</strong> · {fmt_date(c.get("created"))}
          {f' · <em>{html.escape(c["subject"])}</em>' if c.get("subject") else ''}
        </div>
        <div>{c.get("body", "")}</div>
      </div>''' for c in comments) or '<p style="color:var(--ink-muted)">Комментариев пока нет. Будьте первым!</p>'

    ok_banner = '<div class="alert-ok">Комментарий добавлен!</div>' if comment_posted else ''

    sidebar_html = render_sidebar(db, top_themes, recent_articles)

    main_html = f'''
    <div class="main-grid">
      <div>
        <article class="article-box">
          <div class="meta">
            <span><a href="/">← На главную</a></span>
            <span>{fmt_date(article.get("created"))}</span>
            {f'<span>Автор: {html.escape(article["author"])}</span>' if article.get("author") else ''}
          </div>
          <h1>{html.escape(article["title"])}</h1>
          {cover_html}
          {intro_html}
          <div class="article-content">{body_str}</div>
          {video_html}
          {gallery_html}
          {tags_html}
        </article>

        <section class="comments-box" id="comments">
          <h2 style="margin-top:0">Комментарии ({len(comments)})</h2>
          {ok_banner}
          {comments_list}
          <h3 style="margin-top:22px">Оставить комментарий</h3>
          <form method="post" action="/article/{article["nid"]}/comment">
            <div class="form-group">
              <label>Ваше имя</label>
              <input type="text" name="author" required placeholder="Иван Петров">
            </div>
            <div class="form-group">
              <label>Тема (необязательно)</label>
              <input type="text" name="subject" placeholder="Заголовок комментария">
            </div>
            <div class="form-group">
              <label>Комментарий</label>
              <textarea name="body" rows="4" required placeholder="Текст комментария..."></textarea>
            </div>
            <button type="submit" class="btn-accent">Отправить комментарий</button>
          </form>
        </section>
      </div>
      {sidebar_html}
    </div>'''
    return render_layout(db['site'], article['title'], main_html, active_nav='')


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
