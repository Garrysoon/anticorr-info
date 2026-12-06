# StopHap.tv — автономный новостной портал

Полностью автономный сайт без внешних зависимостей (работает на стандартной библиотеке Python 3, без внешних баз данных, CDN и сторонних пакетов).

## Состав проекта

- `server.py` — встроенный HTTP-сервер (публичный сайт + API админки).
- `storage.py` — работа с базой `database.json`, загрузкой картинок и авторизацией.
- `templates.py` — HTML-шаблоны публичных страниц.
- `database.json` — единая база статей, комментариев, реквизитов и входящих сообщений.
- `database.sqlite` — копия базы в формате SQLite (для резервного хранения / сторонних выгрузок).
- `media/` — все изображения статей и загруженные через админку файлы.
- `static/` — стили (`style.css`, `admin.css`) и панель администратора (`admin.html`, `admin.js`).
- `admin_config.json` — хэш пароля администратора и секретный ключ сессий (создается автоматически при первом запуске).
- `start.bat` — скрипт быстрого запуска для Windows.

---

## 1. Локальный запуск

Требуется только **Python 3.8+** (никаких `pip install` не требуется).

### На Windows
1. Распакуйте архив в любую папку (например, `C:\Sites\stophap_site`).
2. Запустите файл `start.bat` двойным кликом (или в терминале: `python server.py`).
3. Откройте в браузере:
   - Сайт: `http://127.0.0.1:8080/`
   - Админ-панель: `http://127.0.0.1:8080/admin`

### На Linux / macOS
```bash
cd /path/to/stophap_site
python3 server.py
```

Чтобы запустить на другом порту (например, `8000`):
- Windows (PowerShell): `$env:PORT=8000; python server.py`
- Linux/macOS: `PORT=8000 python3 server.py`

### Вход в админ-панель
- Адрес: `/admin`
- Пароль по умолчанию: `admin123`
- **Важно:** сразу после первого входа перейдите во вкладку **«Реквизиты и настройки»** и смените пароль администратора.

---

## 2. Размещение на хостинге (VPS / VDS)

Поскольку сайт работает на Python, подойдет любой VPS/VDS (Ubuntu, Debian и т.д.) или хостинг с поддержкой Python-приложений.

### Шаг 1. Загрузка файлов на сервер
Скопируйте всю папку проекта на сервер (например, в `/var/www/stophap_site`) через SFTP/FileZilla или `scp`.

### Шаг 2. Настройка автозапуска через `systemd` (Ubuntu/Debian)
Создайте файл `/etc/systemd/system/stophap.service`:

```ini
[Unit]
Description=StopHap.tv News Portal
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/stophap_site
Environment=PORT=8080
ExecStart=/usr/bin/python3 /var/www/stophap_site/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

Выдайте права на запись для сохранения `database.json` и загрузки картинок в `media/`:
```bash
sudo chown -R www-data:www-data /var/www/stophap_site
sudo systemctl daemon-reload
sudo systemctl enable --now stophap
```

### Шаг 3. Настройка Nginx (привязка домена и HTTPS)
Создайте конфиг `/etc/nginx/sites-available/stophap.tv`:

```nginx
server {
    listen 80;
    server_name stophap.tv www.stophap.tv;

    client_max_body_size 25M;

    location /static/ {
        alias /var/www/stophap_site/static/;
        expires 7d;
    }

    location /media/ {
        alias /var/www/stophap_site/media/;
        expires 30d;
    }

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Активируйте сайт и выпустите бесплатный SSL-сертификат (HTTPS) через Let's Encrypt:
```bash
sudo ln -s /etc/nginx/sites-available/stophap.tv /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d stophap.tv -d www.stophap.tv
```

---

## 3. Резервное копирование и перенос

Вся информация сайта хранится в одном месте:
- `database.json` (тексты, комментарии, настройки, сообщения)
- `media/` (картинки)
- `admin_config.json` (пароль админки)

Для полного бэкапа или переноса на другой сервер достаточно скопировать папку целиком.
