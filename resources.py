"""HTML-шаблоны стартовых страниц и утилиты для них."""

from __future__ import annotations

import json
from urllib.parse import quote

from PyQt6.QtCore import QUrl

from .theme import GAMING, SIMPLE, Theme

SIMPLE_FAVORITES = [
    ("Яндекс", "https://yandex.ru", "Я"),
    ("Google", "https://google.com", "G"),
    ("YouTube", "https://youtube.com", "▶"),
 ("Википедия", "https://ru.wikipedia.org", "W"),
    ("GitHub", "https://github.com", "⌘"),
    ("Почта", "https://mail.yandex.ru", "✉"),
]

GAMING_TILES = [
    ("Discord", "https://discord.com/app", "💬", "#5865f2"),
    ("Twitch", "https://twitch.tv", "📺", "#9146ff"),
    ("YouTube", "https://youtube.com", "▶", "#ff0000"),
    ("Steam", "https://store.steampowered.com", "🎮", "#1b2838"),
    ("Modrinth", "https://modrinth.com", "🧩", "#1bd96a"),
    ("Википедия", "https://ru.wikipedia.org", "📚", "#6b4da0"),
]

GAMING_NOTES = """Игровой дневник
----------------
• Записать идеи для проекта
• Список желаемых игр
• Важные даты и задачи"""


def _petal_css(theme: Theme) -> str:
    return f"""
    .petal-layer {{ position: fixed; inset: 0; pointer-events: none; z-index: 50; overflow: hidden; }}
    .petal {{
      position: absolute; top: -8%; width: 12px; height: 16px;
      background: {theme.petal}; border-radius: 12px 2px 12px 2px;
      opacity: {theme.petal_alpha / 255:.2f};
      animation: fall linear infinite;
    }}
    @keyframes fall {{
      0% {{ transform: translate3d(0,-10vh,0) rotate(0deg); opacity: 0; }}
      10% {{ opacity: .8; }}
      90% {{ opacity: .7; }}
      100% {{ transform: translate3d(90px,110vh,0) rotate(420deg); opacity: 0; }}
    }}
    @media (prefers-reduced-motion: reduce) {{ .petal {{ animation: none; display: none; }} }}
    """


def _petal_script(count: str) -> str:
    return f"""
    <script>
    (function () {{
      const layer = document.getElementById('petals');
      let petals = [];
      function build() {{
        layer.innerHTML = '';
        petals = [];
        for (let i = 0; i < {count}; i++) {{
          const p = document.createElement('div');
          p.className = 'petal';
          p.style.left = Math.random() * 100 + 'vw';
          p.style.animationDuration = (8 + Math.random() * 10) + 's';
          p.style.animationDelay = (-Math.random() * 16) + 's';
          const size = 8 + Math.random() * 9;
          p.style.width = size + 'px';
          p.style.height = (size * 1.3) + 'px';
          layer.appendChild(p);
          petals.push(p);
        }}
      }}
      build();
      window.setPetalIntensity = function (value) {{
        build.call({{}});
        const target = Math.max(0, Math.min(60, Math.round(value / 100 * 60)));
        while (petals.length > target) {{ petals.pop().remove(); }}
        while (petals.length < target) {{
          const p = document.createElement('div');
          p.className = 'petal';
          p.style.left = Math.random() * 100 + 'vw';
          p.style.animationDuration = (8 + Math.random() * 10) + 's';
          p.style.animationDelay = (-Math.random() * 16) + 's';
          layer.appendChild(p);
          petals.push(p);
        }}
      }};
      window.setPetalPaused = function (paused) {{
        petals.forEach(p => p.style.animationPlayState = paused ? 'paused' : 'running');
      }};
    }})();
    </script>
    """


def simple_start_page(query: str = "") -> str:
    """Уютная стартовая страница простого режима."""
    cards = "".join(
        f'<a class="card" href="{url}"><span class="ico">{icon}</span>'
        f'<span>{name}</span></a>'
        for name, url, icon in SIMPLE_FAVORITES
    )
    search_value = query.replace('"', "&quot;")
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<title>Добро пожаловать в AngelBrowser</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; min-height: 100vh; font-family: 'Segoe UI', sans-serif;
    background: radial-gradient(circle at 50% 10%, #2a2130 0%, #18151c 60%, #120f16 100%);
    color: #f3e8ee; display: flex; flex-direction: column; align-items: center;
    justify-content: center; overflow-x: hidden; }}
  {_petal_css(SIMPLE)}
  .wrap {{ position: relative; z-index: 2; text-align: center; width: min(720px, 90vw); }}
  .logo {{ font-size: 40px; margin-bottom: 4px; }}
  h1 {{ font-size: 34px; margin: 4px 0; font-weight: 600; letter-spacing: .5px; color: #f8eef3; }}
  .sub {{ color: #a7929f; margin-bottom: 20px; font-size: 14px; }}
  .clock {{ font-size: 62px; font-weight: 300; letter-spacing: 3px;
    color: #f29eb9; text-shadow: 0 3px 22px rgba(232, 135, 168, .28); }}
  .date {{ font-size: 15px; color: #9f8d99; margin-bottom: 24px; }}
  .search {{ display: flex; gap: 8px; background: rgba(34, 30, 40, .9);
    border: 1px solid #3d3347; border-radius: 16px; padding: 8px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, .35); }}
  .search input {{ flex: 1; border: 0; outline: 0; background: transparent;
    font-size: 16px; padding: 8px 12px; color: #f3e8ee; }}
  .search button {{ border: 0; border-radius: 11px; padding: 8px 20px;
    background: #e887a8; color: #18151c; font-weight: 700; cursor: pointer; }}
  .cards {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 28px; }}
  .card {{ background: rgba(38, 33, 45, .82); border: 1px solid #3d3347;
    border-radius: 16px; padding: 18px 8px; text-decoration: none; color: #f3e8ee;
    display: flex; flex-direction: column; gap: 8px; align-items: center;
    transition: transform .18s, box-shadow .18s, border-color .18s; font-size: 13px; }}
  .card:hover {{ transform: translateY(-4px); border-color: #e887a8; box-shadow: 0 12px 24px rgba(0, 0, 0, .4); }}
  .ico {{ font-size: 26px; color: #e887a8; }}
  .hint {{ margin-top: 22px; font-size: 12px; color: #8c7a86; }}
</style></head><body>
<div class="petal-layer" id="petals"></div>
<div class="wrap">
  <div class="logo">🌸</div>
  <h1>AngelBrowser</h1>
  <div class="sub">Мягкий и уютный просмотр — с любовью к сакуре</div>
  <div class="clock" id="clock">--:--:--</div>
  <div class="date" id="date">…</div>
  <form class="search" onsubmit="return doSearch(event)">
    <input id="q" value="{search_value}" placeholder="Найти в Яндексе, Google или Bing…" autofocus>
    <button type="submit">Найти</button>
  </form>
  <div class="cards">{cards}</div>
  <div class="hint">Подсказка: введите адрес сайта или запрос в адресной строке выше</div>
</div>
<script>
  function tick() {{
    const d = new Date();
    document.getElementById('clock').textContent =
      d.toLocaleTimeString('ru-RU', {{hour:'2-digit', minute:'2-digit', second:'2-digit'}});
    document.getElementById('date').textContent =
      d.toLocaleDateString('ru-RU', {{weekday:'long', day:'numeric', month:'long', year:'numeric'}});
  }}
  tick(); setInterval(tick, 1000);
  function doSearch(e) {{
    e.preventDefault();
    const v = document.getElementById('q').value.trim();
    if (v && window.angelSearch) window.angelSearch(v);
    return false;
  }}
</script>
{_petal_script("22")}
</body></html>"""


def gaming_start_page(cpu: float, ram: float, notes: str = GAMING_NOTES) -> str:
    """Тёмный геймерский хаб с плитками и блокнотом."""
    tiles = "".join(
        f'<a class="tile" href="{url}" style="--tile:{color}">'
        f'<span class="ticon">{icon}</span><span>{name}</span></a>'
        for name, url, icon, color in GAMING_TILES
    )
    notes_json = json.dumps(notes, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<title>AngelBrowser — Игровой режим</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; min-height: 100vh; font-family: 'Segoe UI', sans-serif;
    background: radial-gradient(circle at 20% 0%, #361044 0%, #150b1b 55%, #0d0712 100%);
    color: #ffe9f5; padding: 30px 4vw; overflow-x: hidden; }}
  {_petal_css(GAMING)}
  .wrap {{ position: relative; z-index: 2; max-width: 1100px; margin: 0 auto; }}
  header {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px; }}
  h1 {{ margin: 0; font-size: 32px; text-shadow: 0 0 22px rgba(255,61,154,.65); }}
  h1 span {{ color: #ff3d9a; }}
  .sub {{ color: #b98aa9; font-size: 13px; margin-top: 4px; }}
  .sys {{ display: flex; gap: 12px; }}
  .meter {{ background: rgba(45,20,58,.8); border: 1px solid #7b2d62; border-radius: 14px;
    padding: 10px 16px; min-width: 130px; box-shadow: 0 0 18px rgba(255,61,154,.12); }}
  .meter .label {{ font-size: 11px; color: #b98aa9; letter-spacing: 1px; }}
  .meter .value {{ font-size: 22px; font-weight: 700; color: #ff3d9a; }}
  .bar {{ height: 5px; background: #2a1035; border-radius: 4px; margin-top: 6px; overflow: hidden; }}
  .bar i {{ display: block; height: 100%; background: linear-gradient(90deg,#ff3d9a,#ff9ad2); }}
  .section-title {{ margin: 30px 0 12px; font-size: 13px; letter-spacing: 2px;
    text-transform: uppercase; color: #ff6fb5; }}
  .tiles {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 14px; }}
  .tile {{ display: flex; flex-direction: column; align-items: center; gap: 10px;
    padding: 22px 10px; border-radius: 18px; text-decoration: none; color: #ffe9f5;
    background: linear-gradient(160deg, rgba(58,24,72,.95), rgba(28,12,38,.95));
    border: 1px solid var(--tile); box-shadow: 0 0 0 rgba(255,61,154,0);
    transition: transform .16s, box-shadow .16s; font-size: 13px; }}
  .tile:hover {{ transform: translateY(-5px) scale(1.02); box-shadow: 0 0 26px var(--tile); }}
  .ticon {{ font-size: 32px; }}
  .notes {{ margin-top: 26px; background: rgba(28,12,38,.85); border: 1px solid #7b2d62;
    border-radius: 18px; padding: 16px; box-shadow: 0 0 24px rgba(255,61,154,.1); }}
  .notes textarea {{ width: 100%; min-height: 150px; background: #1e0c28; color: #ffe9f5;
    border: 1px solid #4a1f52; border-radius: 12px; padding: 14px; resize: vertical;
    font-family: Consolas, monospace; font-size: 13px; outline: none; }}
  .notes textarea:focus {{ border-color: #ff3d9a; }}
  .toolbar {{ display: flex; gap: 10px; align-items: center; margin-top: 10px; }}
  .toolbar button {{ background: #ff3d9a; color: #160818; border: 0; border-radius: 9px;
    padding: 7px 16px; font-weight: 700; cursor: pointer; }}
  .status {{ color: #8d6a85; font-size: 12px; }}
</style></head><body>
<div class="petal-layer" id="petals"></div>
<div class="wrap">
  <header>
    <div><h1>ANGEL<span>BROWSER</span></h1><div class="sub">Игровой хаб · тёмная сакура · неоновый стиль</div></div>
    <div class="sys">
      <div class="meter"><div class="label">CPU</div><div class="value" id="cpu">{cpu:.0f}%</div>
        <div class="bar"><i id="cpuBar" style="width:{cpu:.0f}%"></i></div></div>
      <div class="meter"><div class="label">RAM</div><div class="value" id="ram">{ram:.0f}%</div>
        <div class="bar"><i id="ramBar" style="width:{ram:.0f}%"></i></div></div>
    </div>
  </header>
  <div class="section-title">Быстрый запуск</div>
  <div class="tiles">{tiles}</div>
  <div class="notes">
    <div class="section-title" style="margin-top:0">Блокнот заметок</div>
    <textarea id="noteArea" spellcheck="false"></textarea>
    <div class="toolbar">
      <button onclick="saveNote()">Сохранить заметку</button>
      <span class="status" id="noteStatus"></span>
    </div>
  </div>
</div>
<script>
  const initialNote = {notes_json};
  const area = document.getElementById('noteArea');
  area.value = initialNote;
  function saveNote() {{
    const text = area.value;
    if (window.angelSaveNote) window.angelSaveNote(text);
    const s = document.getElementById('noteStatus');
    s.textContent = 'Заметка сохранена';
    setTimeout(() => s.textContent = '', 2200);
  }}
  if (window.angelSetNote) window.angelSetNote(initialNote);
  if (window.angelRefreshStats) window.angelRefreshStats();
</script>
{_petal_script("30")}
</body></html>"""


def search_url(engine: str, query: str) -> QUrl:
    """Формирует адрес поиска для выбранной системы."""
    q = quote(query)
    templates = {
        "Яндекс": "https://yandex.ru/search/?text={q}",
        "Google": "https://www.google.com/search?q={q}",
        "Bing": "https://www.bing.com/search?q={q}",
    }
    return QUrl(templates.get(engine, templates["Яндекс"]).format(q=q))


SERVICES = [
    ("Яндекс", [
        ("Почта", "https://mail.yandex.ru"),
        ("Музыка", "https://music.yandex.ru"),
        ("Переводчик", "https://translate.yandex.ru"),
    ]),
    ("Google", [
        ("Поиск", "https://www.google.com"),
        ("YouTube", "https://www.youtube.com"),
        ("Диск", "https://drive.google.com"),
    ]),
    ("Microsoft", [
        ("Copilot", "https://copilot.microsoft.com"),
        ("Outlook", "https://outlook.live.com"),
        ("Office", "https://www.office.com"),
    ]),
]
