# 🖥️ RemoteLab

**Универсальный удалённый доступ агента (ИИ) к твоему ПК через стабильный HTTP-туннель.**
Тяжёлая работа — на твоём ПК (любой проект: рендер, сборка, обучение, обработка данных).
Агент получает только URL + токен и управляет через HTTP API.

```
[Твой ПК]                          [Агент в любом чате]
RemoteLab Server (HTTP :8080)  ←→  Cloudflare Quick Tunnel  ←→  agent/client.py
                                      (https://xxx.trycloudflare.com)
```

## Что умеет

- **`/exec`** — выполнить любую команду на ПК (синхронно, с таймаутом)
- **`/task`** — запустить долгую задачу в фоне (асинхронно), смотреть лог, убить
- **`/upload` `/download` `/ls`** — обмен файлами (только в whitelist-папках)
- **`/script`** — загрузить скрипт в папку scripts
- **`/buildvideo` `/video` `/videos`** — собрать mp4 из кадров (ffmpeg) и скачать
- **`/ping` `/info`** — статус, система, диски, тулзы

Никакого хардкода: Blender, ffmpeg, python, node, docker — что угодно,
просто команды и задачи.

---

## 🚀 Запуск на ПК (Windows)

1. Установи Python 3 (python.org, галочка **Add to PATH**)
2. Скачай/склонируй репозиторий
3. Отредактируй `server/config.json`:
   - `token` — длинный секрет
   - `work_dir` — рабочая папка (создастся сама)
   - `output_dir` — куда складывать результаты
   - `whitelist` — папки, к которым агенту можно (пусто = только work_dir/scripts/output)
4. Запусти **`start.bat`** (впервые скачает `cloudflared.exe`)
5. В окне появится URL `https://random-words.trycloudflare.com`

**Этот URL + token — всё, что нужно агенту.**

---

## 🤖 Как агент подключается (в новом чате)

Скажи агенту: «проект RemoteLab, URL: https://..., token: ...».
Агент:

1. Склонирует репозиторий
2. `python agent/client.py --url https://... --token СЕКРЕТ ping`
3. Работает командами (таблица ниже)

| Команда клиента | Что делает |
|---|---|
| `ping` / `info` | статус, система, диски |
| `exec "dir"` | выполнить команду (stdout/stderr) |
| `task "python run.py" --cwd C:/x --name job1` | фоновая задача |
| `tasks` / `tasklog ID` / `taskkill ID` | управление задачами |
| `ls C:/папка` | список файлов (whitelist) |
| `upload local.py C:/папка/x.py` | закинуть файл |
| `download C:/папка/файл out` | забрать файл |
| `script myscript.py` | скрипт в scripts/ |
| `buildvideo C:/кадры 30 out.mp4` | собрать видео |
| `video out.mp4 local.mp4` / `videos` | скачать/список видео |

---

## 📱 Веб-дашборд (с телефона)

Открой в браузере (телефон или ПК): **`https://xxx.trycloudflare.com/`** (тот же URL, что у агента; токен введи через `?token=...` или заголовок — проще добавить в URL: `https://xxx.trycloudflare.com/?token=СЕКРЕТ`).

Дашборд показывает в реальном времени:
- **🖥️ КОНСОЛЬ** — как PowerShell: каждая команда агента, её вывод, статусы задач и завершения. Видно ВСЁ, что делает агент на твоём ПК (SSE-стрим, автоскролл)
- **CPU %** — живой график + текущее значение
- **RAM** — занято/всего + график
- **GPU** — нагрузка видеокарты, память, температура (nvidia-smi, одна карта)
- **Диски** — занято/свободно по каждому диску
- **Задачи** — таблица запущенных/готовых задач со статусами

Всё на чистом JS/canvas + SSE — без внешних библиотек, работает офлайн через туннель.

## 🗂️ Работа в папке проекта (например clear1)

RemoteLab умеет работать **прямо в папке твоего репозитория**:

1. В `server/config.json` укажи `project_dir` (например `C:/Users/georg/Desktop/clear1`) — агент получит доступ к этой папке (+ она попадёт в whitelist)
2. Агент работает так:
   - **читать код**: `client.py read C:/Users/georg/Desktop/clear1/2/trx-core/src/executor.rs`
   - **править файл**: скачивает → правит → `upload` обратно (перезаписывает на ПК)
   - **запускать сборку**: `client.py exec "trx native build" --cwd C:/Users/georg/Desktop/clear1`
   - **долгие задачи** (перф, G1): `client.py task "trx cls run --mode perf" --cwd C:/Users/georg/Desktop/clear1 --name perf`
   - **смотреть логи**: `tasks` / `tasklog ID`
3. Всё выполняется **твоим** компилятором на твоём GPU — агент только передаёт команды и файлы
4. В консоли дашборда ты видишь каждый запуск в реальном времени

Пример цикла «правка → сборка → замер»:
```bash
client.py read  C:/.../executor.rs            # посмотреть код
client.py exec "trx update && trx native build" --cwd C:/.../clear1
client.py task "trx cls run --mode g1" --cwd C:/.../clear1 --name g1
client.py tasklog task_XXX                    # вывод замера
```

## 🔔 Звук при завершении задач
Дашборд проигрывает звуковой сигнал, когда задача завершилась (зелёный — успех, красный — ошибка). Удобно с телефона: не надо обновлять страницу.

## 📁 Структура

```
RemoteLab/
├── start.bat                 ← запуск сервера + туннеля (1 клик)
├── server/
│   ├── api_server.py         ← HTTP API (exec, tasks, файлы, видео)
│   ├── config.json           ← настройки (token, пути, whitelist)
│   └── cloudflared.exe       ← (скачивается при первом запуске)
├── agent/
│   └── client.py             ← клиент для агента (stdlib, без зависимостей)
├── docs/AGENT_SETUP.md
└── .gitignore
```

## 🔒 Безопасность

- Токен обязателен (`X-RemoteLab-Token`) — без него 401
- `allow_exec` / `allow_tasks` — можно отключить в config
- Файлы — только в whitelist (+ work_dir/scripts/output автоматически)
- Туннель закрывается вместе с окном сервера
