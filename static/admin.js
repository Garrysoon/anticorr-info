let articlesCache = [];
let htmlMode = false;

function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.remove('hidden');
  setTimeout(() => t.classList.add('hidden'), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  if (res.status === 401) {
    showLogin();
    throw new Error('Unauthorized');
  }
  return res.json();
}

function showLogin() {
  document.getElementById('loginView').classList.remove('hidden');
  document.getElementById('appView').classList.add('hidden');
  document.getElementById('logoutBtn').classList.add('hidden');
}

function showApp() {
  document.getElementById('loginView').classList.add('hidden');
  document.getElementById('appView').classList.remove('hidden');
  document.getElementById('logoutBtn').classList.remove('hidden');
  loadArticles();
}

async function init() {
  try {
    const me = await api('/api/me');
    if (me.authenticated) showApp();
    else showLogin();
  } catch {
    showLogin();
  }
}

document.getElementById('loginBtn').onclick = async () => {
  const password = document.getElementById('loginPassword').value;
  const res = await fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password })
  });
  const data = await res.json();
  if (data.ok) {
    document.getElementById('loginErr').textContent = '';
    showApp();
  } else {
    document.getElementById('loginErr').textContent = data.error || 'Неверный пароль';
  }
};

document.getElementById('logoutBtn').onclick = async (e) => {
  e.preventDefault();
  await fetch('/api/logout', { method: 'POST' });
  showLogin();
};

// Tabs
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const tab = btn.dataset.tab;
    ['articles', 'comments', 'messages', 'settings'].forEach(t => {
      document.getElementById('tab-' + t).classList.toggle('hidden', t !== tab);
    });
    if (tab === 'articles') loadArticles();
    if (tab === 'comments') loadComments();
    if (tab === 'messages') loadMessages();
    if (tab === 'settings') loadSettings();
  };
});

// Articles
async function loadArticles() {
  const data = await api('/api/articles');
  articlesCache = data.articles || [];
  renderArticlesTable();
}

function renderArticlesTable() {
  const q = document.getElementById('artSearch').value.toLowerCase();
  const st = document.getElementById('artFilter').value;
  const tbody = document.getElementById('articlesTbody');
  const filtered = articlesCache.filter(a => {
    if (st !== 'all' && String(a.status) !== st) return false;
    if (q && !a.title.toLowerCase().includes(q)) return false;
    return true;
  });
  tbody.innerHTML = filtered.map(a => `
    <tr>
      <td>${a.nid}</td>
      <td><a href="/article/${a.nid}" target="_blank"><strong>${esc(a.title)}</strong></a></td>
      <td>${esc(a.type)}<br><small style="color:#64748b">${esc((a.theme || []).join(', '))}</small></td>
      <td>${a.status == 1 ? '<span class="status-pub">Опубликовано</span>' : '<span class="status-draft">Черновик</span>'}</td>
      <td style="white-space:nowrap">
        <button class="btn btn-secondary" onclick="editArticle(${a.nid})">Редактировать</button>
        <button class="btn btn-danger" onclick="deleteArticle(${a.nid})">Удалить</button>
      </td>
    </tr>
  `).join('');
}

document.getElementById('artSearch').oninput = renderArticlesTable;
document.getElementById('artFilter').onchange = renderArticlesTable;

document.getElementById('newArticleBtn').onclick = () => {
  openEditor({ nid: '', title: '', type: 'news_full', status: 1, theme: [], cover_image: '', intro: '', body: '<p></p>' });
};

document.getElementById('backToListBtn').onclick = () => {
  document.getElementById('articleEditMode').classList.add('hidden');
  document.getElementById('articlesListMode').classList.remove('hidden');
};

async function editArticle(nid) {
  const data = await api('/api/articles/' + nid);
  openEditor(data.article);
}

function openEditor(a) {
  document.getElementById('articlesListMode').classList.add('hidden');
  document.getElementById('articleEditMode').classList.remove('hidden');
  document.getElementById('editorTitle').textContent = a.nid ? `Редактирование #${a.nid}` : 'Новая статья';
  document.getElementById('edNid').value = a.nid || '';
  document.getElementById('edTitle').value = a.title || '';
  document.getElementById('edType').value = a.type || 'news_full';
  document.getElementById('edStatus').value = String(a.status ?? 1);
  document.getElementById('edThemes').value = (a.theme || []).join(', ');
  document.getElementById('edCover').value = a.cover_image || '';
  document.getElementById('edIntro').value = a.intro || '';
  htmlMode = false;
  document.getElementById('edVisual').classList.remove('hidden');
  document.getElementById('edHtml').classList.add('hidden');
  document.getElementById('edVisual').innerHTML = a.body || '';
  document.getElementById('edHtml').value = a.body || '';
}

function fmt(cmd, val = null) {
  document.execCommand(cmd, false, val);
  document.getElementById('edVisual').focus();
}

document.getElementById('addLinkBtn').onclick = () => {
  const url = prompt('Введите URL ссылки:');
  if (url) fmt('createLink', url);
};

function sanitizeArticleHtml(rawHtml) {
  const doc = new DOMParser().parseFromString(rawHtml || '', 'text/html');
  const allowed = new Set(['P', 'H2', 'H3', 'STRONG', 'B', 'EM', 'I', 'U', 'UL', 'OL', 'LI', 'A', 'IMG', 'BLOCKQUOTE', 'BR']);
  function cleanNode(node) {
    if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.textContent);
    if (node.nodeType !== Node.ELEMENT_NODE) return null;
    const tag = node.tagName.toUpperCase();
    if (['SCRIPT', 'STYLE', 'IFRAME', 'OBJECT', 'EMBED', 'FORM'].includes(tag)) return null;
    const frag = document.createDocumentFragment();
    if (!allowed.has(tag)) {
      for (const ch of Array.from(node.childNodes)) {
        const c = cleanNode(ch);
        if (c) frag.appendChild(c);
      }
      if (tag === 'DIV' && frag.childNodes.length) {
        const p = document.createElement('p');
        p.appendChild(frag);
        return p;
      }
      return frag;
    }
    const el = document.createElement(tag === 'B' ? 'strong' : (tag === 'I' ? 'em' : tag.toLowerCase()));
    if (tag === 'A') {
      const href = (node.getAttribute('href') || '').trim();
      if (/^(https?:|mailto:|\/|#)/i.test(href)) {
        el.setAttribute('href', href);
        if (href.startsWith('http')) { el.setAttribute('target', '_blank'); el.setAttribute('rel', 'noopener'); }
      }
    } else if (tag === 'IMG') {
      const src = (node.getAttribute('src') || '').trim();
      if (/^(https?:|\/|media\/)/i.test(src)) {
        el.setAttribute('src', src);
        el.setAttribute('alt', (node.getAttribute('alt') || '').trim());
      } else return null;
    }
    for (const ch of Array.from(node.childNodes)) {
      const c = cleanNode(ch);
      if (c) el.appendChild(c);
    }
    if ((tag === 'P' || tag === 'H2' || tag === 'H3' || tag === 'LI') && !el.textContent.replace(/\u00a0/g, '').trim() && !el.querySelector('img')) return null;
    return el;
  }
  const out = document.createElement('div');
  for (const ch of Array.from(doc.body.childNodes)) {
    const c = cleanNode(ch);
    if (c) out.appendChild(c);
  }
  return out.innerHTML || '<p></p>';
}

function normalizeThemes(raw) {
  const seen = new Set();
  return String(raw || '').split(',').map(s => s.replace(/^#+/, '').replace(/\s+/g, ' ').trim()).filter(s => {
    const k = s.toLowerCase();
    if (!k || seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}

document.getElementById('edVisual').addEventListener('paste', (e) => {
  const htmlData = e.clipboardData && e.clipboardData.getData('text/html');
  if (htmlData) {
    e.preventDefault();
    document.execCommand('insertHTML', false, sanitizeArticleHtml(htmlData));
    toast('Форматирование очищено при вставке');
  }
});

document.getElementById('cleanHtmlBtn').onclick = () => {
  const vis = document.getElementById('edVisual');
  const raw = document.getElementById('edHtml');
  const cleaned = sanitizeArticleHtml(htmlMode ? raw.value : vis.innerHTML);
  vis.innerHTML = cleaned;
  raw.value = cleaned;
  toast('Разметка очищена');
};

document.getElementById('toggleHtmlBtn').onclick = () => {
  const vis = document.getElementById('edVisual');
  const raw = document.getElementById('edHtml');
  if (!htmlMode) {
    raw.value = vis.innerHTML;
    vis.classList.add('hidden');
    raw.classList.remove('hidden');
    htmlMode = true;
  } else {
    vis.innerHTML = raw.value;
    raw.classList.add('hidden');
    vis.classList.remove('hidden');
    htmlMode = false;
  }
};

async function uploadImageFile(file) {
  const fd = new FormData();
  fd.append('file', file);
  const res = await fetch('/api/upload', { method: 'POST', body: fd });
  return res.json();
}

document.getElementById('coverFileInput').onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const data = await uploadImageFile(file);
  if (data.ok) {
    document.getElementById('edCover').value = data.path;
    toast('Обложка загружена');
  }
};

document.getElementById('inlineImgInput').onchange = async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const data = await uploadImageFile(file);
  if (data.ok) {
    fmt('insertHTML', `<p><img src="/${data.path}" alt=""></p>`);
    toast('Картинка вставлена');
  }
};

document.getElementById('saveArticleBtn').onclick = async () => {
  const nid = document.getElementById('edNid').value;
  const rawBody = htmlMode
    ? document.getElementById('edHtml').value
    : document.getElementById('edVisual').innerHTML;
  const body = sanitizeArticleHtml(rawBody);

  const payload = {
    title: document.getElementById('edTitle').value,
    type: document.getElementById('edType').value,
    status: parseInt(document.getElementById('edStatus').value, 10),
    theme: normalizeThemes(document.getElementById('edThemes').value),
    cover_image: document.getElementById('edCover').value.trim() || null,
    intro: document.getElementById('edIntro').value,
    body
  };

  const url = nid ? `/api/articles/${nid}` : '/api/articles';
  const method = nid ? 'PUT' : 'POST';
  const res = await api(url, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (res.ok) {
    toast('Статья сохранена');
    document.getElementById('articleEditMode').classList.add('hidden');
    document.getElementById('articlesListMode').classList.remove('hidden');
    loadArticles();
  }
};

async function deleteArticle(nid) {
  if (!confirm(`Удалить статью #${nid}?`)) return;
  await api(`/api/articles/${nid}`, { method: 'DELETE' });
  toast('Статья удалена');
  loadArticles();
}

// Comments
async function loadComments() {
  const data = await api('/api/comments');
  const tbody = document.getElementById('commentsTbody');
  tbody.innerHTML = (data.comments || []).map(c => `
    <tr>
      <td><strong>${esc(c.author)}</strong></td>
      <td><a href="/article/${c.nid}" target="_blank">${esc(c.article_title)}</a></td>
      <td>${c.body}</td>
      <td><button class="btn btn-danger" onclick="deleteComment(${c.nid}, ${c.cid})">Удалить</button></td>
    </tr>
  `).join('');
}

async function deleteComment(nid, cid) {
  if (!confirm('Удалить комментарий?')) return;
  await api(`/api/comments/${nid}/${cid}`, { method: 'DELETE' });
  toast('Комментарий удален');
  loadComments();
}

// Messages
async function loadMessages() {
  const data = await api('/api/messages');
  const box = document.getElementById('messagesList');
  if (!data.messages.length) {
    box.innerHTML = '<p style="color:#64748b">Сообщений пока нет.</p>';
    return;
  }
  box.innerHTML = data.messages.map(m => `
    <div style="border-bottom:1px solid #e2e8f0;padding:12px 0">
      <div><strong>${esc(m.subject)}</strong> — ${esc(m.name)} (${esc(m.email)})</div>
      <p style="margin:6px 0">${esc(m.message)}</p>
    </div>
  `).join('');
}

// Settings
async function loadSettings() {
  const data = await api('/api/settings');
  const s = data.site;
  document.getElementById('setSiteName').value = s.site_name || '';
  document.getElementById('setSiteSlogan').value = s.site_slogan || '';
  document.getElementById('setSiteMail').value = s.site_mail || '';
  const b2 = (s.blocks || []).find(b => b.bid === 2);
  const b8 = (s.blocks || []).find(b => b.bid === 8);
  document.getElementById('setCopyright').value = b2 ? b2.body : '';
  document.getElementById('setContactsBlock').value = b8 ? b8.body : '';
}

document.getElementById('saveSettingsBtn').onclick = async () => {
  await api('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      site_name: document.getElementById('setSiteName').value,
      site_slogan: document.getElementById('setSiteSlogan').value,
      site_mail: document.getElementById('setSiteMail').value,
      copyright: document.getElementById('setCopyright').value,
      contacts_block: document.getElementById('setContactsBlock').value
    })
  });
  toast('Реквизиты сохранены');
};

document.getElementById('changePassBtn').onclick = async () => {
  const password = document.getElementById('newAdminPass').value;
  if (password.length < 6) {
    toast('Пароль должен быть не менее 6 символов');
    return;
  }
  await api('/api/password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password })
  });
  document.getElementById('newAdminPass').value = '';
  toast('Пароль обновлен');
};

function esc(str) {
  return String(str || '').replace(/[&<>"']/g, s => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[s]);
}

init();
