"""Layout, icons and small view helpers for the AuraOB web pages."""
import datetime as dt
import html

# ------------------------------------------------------------------ icons
def _svg(path, size=18, extra=""):
    return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
            f'stroke-linejoin="round"{extra}>{path}</svg>')


ICONS = {
    "dash": _svg('<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>'),
    "pat": _svg('<circle cx="9" cy="8" r="3.2"/><path d="M2.8 20c.6-3.4 3.1-5.4 6.2-5.4s5.6 2 6.2 5.4"/><path d="M17 8.5h4M19 6.5v4"/>'),
    "vis": _svg('<rect x="4" y="4" width="16" height="17" rx="2.5"/><path d="M8 9h8M8 13h8M8 17h5"/>'),
    "app": _svg('<rect x="3.5" y="5" width="17" height="16" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/>'),
    "book": _svg('<path d="M4 5.5A2.5 2.5 0 016.5 3H20v15.5A2.5 2.5 0 0117.5 21H6.5A2.5 2.5 0 014 18.5z"/><path d="M8 8h8M8 12h5"/>'),
    "rev": _svg('<path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/>'),
    "stk": _svg('<path d="M3 8l9-4 9 4-9 4-9-4z"/><path d="M3 8v8l9 4 9-4V8"/>'),
    "pro": _svg('<path d="M5 4h9l5 5v11H5z"/><path d="M14 4v5h5M8.5 13h7M8.5 16.5h4"/>'),
    "srv": _svg('<path d="M4 7h16M4 12h16M4 17h10"/>'),
    "drug": _svg('<rect x="3" y="9" width="18" height="6" rx="3" transform="rotate(-45 12 12)"/><path d="M8.5 8.5l7 7"/>'),
    "rep": _svg('<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 12h6M9 16h6"/>'),
    "set": _svg('<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.4M12 18.8v2.4M4.5 7.5l2 1.2M17.5 15.3l2 1.2M4.5 16.5l2-1.2M17.5 8.7l2-1.2"/>'),
    "bell": _svg('<path d="M6 9a6 6 0 1112 0c0 4 1.5 5.5 1.5 5.5h-15S6 13 6 9z"/><path d="M10 18.5a2 2 0 004 0"/>'),
    "out": _svg('<path d="M15 4h3.5A1.5 1.5 0 0120 5.5v13a1.5 1.5 0 01-1.5 1.5H15"/><path d="M10 8l-4 4 4 4M6 12h9"/>'),
    "srch": _svg('<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>'),
    "plus": _svg('<path d="M12 5v14M5 12h14"/>', 14),
    "print": _svg('<path d="M7 9V3h10v6"/><rect x="4" y="9" width="16" height="7" rx="2"/><path d="M7 16h10v5H7z"/>', 14),
    "edit": _svg('<path d="M4 20h4L20 8l-4-4L4 16z"/>', 14),
    "trash": _svg('<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>', 14),
    "chev": _svg('<path d="M9 6l6 6-6 6"/>', 14),
    "check": _svg('<path d="M4 12l5 5L20 6"/>', 14),
    "x": _svg('<path d="M6 6l12 12M18 6L6 18"/>', 14),
    "clock": _svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3.5 2"/>'),
    "user": _svg('<circle cx="12" cy="8" r="3.4"/><path d="M5 20c.7-3.6 3.5-5.6 7-5.6s6.3 2 7 5.6"/>'),
    "down": _svg('<path d="M12 4v12M7 11l5 5 5-5M4 20h16"/>', 14),
    "up": _svg('<path d="M12 20V8M7 13l5-5 5 5M4 4h16"/>', 14),
    "money": _svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 7v10M9.5 9.5h3.2a1.8 1.8 0 010 3.6h-2a1.8 1.8 0 000 3.6H15"/>'),
    "flask": _svg('<path d="M9 3h6M10 3v6l-5 9a2 2 0 001.7 3h10.6a2 2 0 001.7-3l-5-9V3"/>'),
}

NAV = [
    ("main", None, None),
    ("/", "Dashboard", "dash"),
    ("/patients", "Patients", "pat"),
    ("/visits", "Visits", "vis"),
    ("/appointments", "Appointments", "app"),
    ("/bookings", "Bookings", "book"),
    ("money", None, None),
    ("/revenue", "Revenue", "rev"),
    ("/stock", "Stock", "stk"),
    ("clinical", None, None),
    ("/protocols", "Protocols", "pro"),
    ("/services", "Services", "srv"),
    ("/drugs", "Drugs", "drug"),
    ("system", None, None),
    ("/reports", "Reports", "rep"),
    ("/settings", "Settings", "set"),
]

GROUP_LABEL = {"main": "", "money": "Money", "clinical": "Clinical", "system": "System"}


def esc(v):
    return html.escape("" if v is None else str(v))


# ------------------------------------------------------------------ dates
def d(ms):
    if not ms:
        return "—"
    return dt.datetime.fromtimestamp(ms / 1000).strftime("%d %b %Y")


def dshort(ms):
    if not ms:
        return "—"
    return dt.datetime.fromtimestamp(ms / 1000).strftime("%d %b")


def t(ms):
    if not ms:
        return "—"
    return dt.datetime.fromtimestamp(ms / 1000).strftime("%H:%M")


def dtm(ms):
    if not ms:
        return "—"
    return dt.datetime.fromtimestamp(ms / 1000).strftime("%d %b %Y, %H:%M")


def money(v, currency="EGP"):
    try:
        n = float(v or 0)
    except (TypeError, ValueError):
        return f"0 {currency}"
    if n == int(n):
        s = f"{int(n):,}"
    else:
        s = f"{n:,.2f}"
    return f"{s} {currency}"


def millis(y, m, day, hh=0, mm=0):
    return int(dt.datetime(y, m, day, hh, mm).timestamp() * 1000)


def ga_from_edd(edd_ms, now_ms=None):
    if not edd_ms:
        return ""
    now = dt.datetime.fromtimestamp((now_ms or dt.datetime.now().timestamp() * 1000) / 1000)
    edd = dt.datetime.fromtimestamp(edd_ms / 1000)
    days = 280 - (edd - now).days
    if days < 0:
        return ""
    return f"{days // 7}w {days % 7}d"


# ------------------------------------------------------------------ pieces
def stat(label, value, note="", unit="", down=False, accent=True):
    bar = '<div class="bar"></div>' if accent else ""
    unit_html = f"<small>{esc(unit)}</small>" if unit else ""
    trend = "trend down" if down else "trend"
    return (f'<div class="stat">{bar}'
            f'<div class="lab">{esc(label)}</div>'
            f'<div class="val">{value}{unit_html}</div>'
            f'<div class="{trend}">{esc(note)}</div></div>')


def card(body, title="", sub="", actions="", cls=""):
    head = ""
    if title:
        head = (f'<div class="chead"><h2>{esc(title)}</h2>'
                f'{f"<span class=sub>{esc(sub)}</span>" if sub else ""}'
                f'<div class="right">{actions}</div></div>')
    return f'<div class="card {cls}">{head}{body}</div>'


def table(headers, rows, empty="Nothing here yet."):
    if not rows:
        return f'<div class="empty">{esc(empty)}</div>'
    th = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def pill(text, kind=""):
    return f'<span class="pill {kind}">{esc(text)}</span>'


def status_pill(status):
    m = {"SCHEDULED": "", "COMPLETED": "g", "CANCELLED": "r", "NO_SHOW": "r",
         "ARRIVED": "g", "WAITING": "a", "IN_HOME": "", "PENDING": "a",
         "CONFIRMED": "g", "ACTIVE": "g", "INACTIVE": ""}
    return pill(status.replace("_", " ").title(), m.get(status, ""))


def field(label, name, value="", kind="text", options=None, placeholder="", wide=False):
    v = esc(value)
    if kind == "textarea":
        inp = f'<textarea name="{name}" placeholder="{esc(placeholder)}">{v}</textarea>'
    elif kind == "select":
        opts = ""
        for o in (options or []):
            val_, lbl = o if isinstance(o, tuple) else (o, o)
            opts += (f'<option value="{esc(val_)}"'
                     f'{" selected" if str(val_) == str(value) else ""}>{esc(lbl)}</option>')
        inp = f'<select name="{name}">{opts}</select>'
    else:
        inp = f'<input type="{kind}" name="{name}" value="{v}" placeholder="{esc(placeholder)}">'
    style = ' style="grid-column:1/-1"' if wide else ""
    return f'<div class="field"{style}><label>{esc(label)}</label>{inp}</div>'


def layout(title, crumb, body, active="/", user=None, dir_="ltr", flash=""):
    if user is None:
        try:
            import auth
            live = auth.current()
        except Exception:
            live = None
        if live:
            user = {"display_name": live.get("display_name") or live.get("username"),
                    "role": (live.get("role") or "").title(),
                    "initials": "".join(w[0] for w in (live.get("display_name") or "AB").split()[:2]).upper()}
    user = user or {"display_name": "Dr. Mahmoud", "role": "Manager", "initials": "MA"}
    allowed = None
    try:
        import auth
        live_now = auth.current()
        if live_now:
            import server
            allowed = server.ROLE_PAGES.get(live_now.get("role"))
    except Exception:
        allowed = None
    items = []
    for path, label, icon in NAV:
        if label is None:
            lbl = GROUP_LABEL[path]
            if lbl:
                items.append(f'<div class="grp">{lbl}</div>')
            continue
        if allowed is not None and path not in allowed:
            continue
        on = " on" if path == active else ""
        items.append(f'<a class="nav-item{on}" href="{path}">{ICONS[icon]}<span>{esc(label)}</span></a>')
    cleaned = []
    for i, it in enumerate(items):
        if it.startswith('<div class="grp">'):
            nxt = items[i + 1] if i + 1 < len(items) else ""
            if not nxt or nxt.startswith('<div class="grp">'):
                continue
        cleaned.append(it)
    items = cleaned
    settings = {}
    try:
        import db
        settings = db.q("SELECT * FROM clinic_settings WHERE id=1", one=True) or {}
    except Exception:
        pass
    clinic = settings.get("clinic_name") or "My Clinic"
    logo = settings.get("logo_b64") or ""
    mark = f'<img src="{logo}" alt="">' if logo else esc(clinic[:1].upper())
    today = dt.datetime.now().strftime("%a, %d %b %Y")
    toast = f'<div class="toast">{esc(flash)}</div>' if flash else ""
    return f"""<!doctype html><html lang="{'ar' if dir_=='rtl' else 'en'}" dir="{dir_}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · AuraOB</title><link rel="stylesheet" href="/static/app.css"></head>
<body><div class="app">
<aside class="side">
  <div class="brand"><div class="mark">{mark}</div>
    <div><b>{esc(clinic)}</b><span>AuraOB</span></div></div>
  <nav class="nav">{''.join(items)}</nav>
  <div class="foot"><div class="av">{esc(user['initials'])}</div>
    <div><b>{esc(user['display_name'])}</b><span>{esc(user['role'])}</span></div></div>
</aside>
<div class="main">
  <div class="top">
    <div><h1>{esc(title)}</h1><div class="crumb">{crumb}</div></div>
    <form class="search" action="/patients" method="get">{ICONS['srch']}
      <input name="q" placeholder="Search patients, phone, file number"></form>
    <a class="iconbtn" href="/alerts" title="Alerts">{ICONS['bell']}<i class="dot"></i></a>
    <a class="iconbtn" href="/login" title="Log out">{ICONS['out']}</a>
    <div class="who"><div class="av">{esc(user['initials'])}</div>
      <div><b>{esc(user['display_name'])}</b><span>{today}</span></div></div>
  </div>
  <div class="body">{body}
    <div style="align-self:flex-end;font-size:10.5px;letter-spacing:.16em;text-transform:uppercase;color:#B6ABA6">
      AuraOB web · desktop</div>
  </div>
</div></div>{toast}</body></html>"""


def patient_layout(title, body, active="/patient/home", settings=None):
    """Patient pages: Arabic, right to left, and only the patient's own pages."""
    s = settings or {}
    tabs = [("/patient/home", "الرئيسية"), ("/patient/booking", "حجز موعد"),
            ("/patient/account", "بياناتي")]
    nav = "".join('<a class="chip' + (" on" if p == active else "") + '" href="' + p + '">' + esc(l) + "</a>"
                  for p, l in tabs)
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} · AuraOB</title>
<link rel="stylesheet" href="/static/app.css"></head><body>
<div style="max-width:1040px;margin:0 auto;padding:22px 20px 40px;display:flex;flex-direction:column;gap:18px">
  <div class="card pad phead">
    <div class="mark plogo">A</div>
    <div class="plines"><div class="p1">عيادة الأستاذ الدكتور</div>
      <div class="p2">محمود محمد أبوالعطا</div></div>
    <div class="pnav">{nav}<a class="btn sm" href="/login">خروج</a></div>
  </div>
  {body}
  <div style="text-align:center;font-size:10.5px;letter-spacing:.16em;color:#B6ABA6">AURAOB WEB</div>
</div></body></html>"""


def bare_layout(title, body, dir_="ltr"):
    return f"""<!doctype html><html lang="en" dir="{dir_}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} · AuraOB</title>
<link rel="stylesheet" href="/static/app.css"></head><body>
<div style="min-height:100vh;display:flex;align-items:center;justify-content:center;background:var(--bg)">
{body}</div></body></html>"""
