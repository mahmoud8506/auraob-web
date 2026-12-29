"""Page builders. One function per screen of the AuraOB program."""
import datetime as dt

import db
import ui
from ui import card, d, dshort, dtm, esc, field, layout, millis, money, pill, stat, status_pill, table, t

SERVICE_LABEL = {"PREGNANCY_FOLLOWUP": "Pregnancy follow-up", "GYNECOLOGY_EXAM": "Gynaecology",
                 "OVULATION_MONITORING": "Ovulation monitoring", "ICSI": "ICSI"}
SERVICE_SHORT = {"PREGNANCY_FOLLOWUP": "Pregnancy", "GYNECOLOGY_EXAM": "Gynaecology",
                 "OVULATION_MONITORING": "Ovulation", "ICSI": "ICSI"}


def settings():
    return db.q("SELECT * FROM clinic_settings WHERE id=1", one=True) or {"currency": "EGP", "clinic_name": "My Clinic"}


def currency():
    return (settings().get("currency") or "EGP")


def day_bounds(offset=0):
    d0 = dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=offset)
    d1 = d0 + dt.timedelta(days=1)
    return int(d0.timestamp() * 1000), int(d1.timestamp() * 1000)


def patient_row(p):
    return (f'<a class="nm ar" href="/patients/{p["id"]}">{esc(p["full_name"])}</a>')


# ------------------------------------------------------------------ dashboard
def dashboard():
    a0, a1 = day_bounds()
    cur = currency()

    patients_today = db.q("""SELECT COUNT(DISTINCT patient_id) c FROM appointments
                             WHERE appointment_time_millis>=? AND appointment_time_millis<?""", (a0, a1), one=True)["c"]
    visits_today = db.q("SELECT COUNT(*) c FROM visits WHERE visit_date_millis>=? AND visit_date_millis<?",
                        (a0, a1), one=True)["c"]
    revenue_today = db.q("""SELECT COALESCE(SUM(price*quantity),0) s FROM clinic_expenses
                            WHERE expense_date_millis>=? AND expense_date_millis<?""", (a0, a1), one=True)["s"]
    pending = db.q("SELECT COUNT(*) c FROM booking_requests WHERE status='PENDING'", one=True)["c"]
    arrived = db.q("""SELECT COUNT(*) c FROM appointments WHERE status='ARRIVED'
                      AND appointment_time_millis>=? AND appointment_time_millis<?""", (a0, a1), one=True)["c"]

    stats = ('<div class="stats">'
             + stat("Patients today", patients_today, f"{arrived} arrived, {max(patients_today-arrived,0)} expected")
             + stat("Visits today", visits_today, f"{arrived} in the queue" if arrived else "No one waiting")
             + stat("Revenue today", f"{int(revenue_today):,}", "received today", unit=cur)
             + stat("Pending bookings", pending, "From the patient app" if pending else "Nothing waiting", down=bool(pending))
             + "</div>")

    rows = []
    appts = db.q("""SELECT a.*, p.full_name, p.file_number FROM appointments a
                    JOIN patients p ON p.id=a.patient_id
                    WHERE a.appointment_time_millis>=? AND a.appointment_time_millis<?
                    ORDER BY a.appointment_time_millis""", (a0, a1))
    for a in appts:
        rows.append([
            f'<span class="tm">{t(a["appointment_time_millis"])}</span>',
            f'<a class="nm ar" href="/patients/{a["patient_id"]}">{esc(a["full_name"])}</a>',
            esc(SERVICE_LABEL.get(a["service_type"], a["title"] or "")),
            esc(short_doc(a["doctor_name"])),
            status_pill(a["status"]),
            f'<a class="btn sm" href="/visits/new?patient={a["patient_id"]}">{ui.ICONS["plus"]} Visit</a>',
        ])
    todays = card(table(["Time", "Patient", "Service", "Doctor", "Status", ""], rows,
                        "No appointments booked for today."),
                  "Today's appointments", dt.datetime.now().strftime("%A, %d %B %Y"),
                  '<a class="btn" href="/bookings">Today booking</a>'
                  f'<a class="btn pri" href="/visits/new">{ui.ICONS["plus"]} New visit</a>')

    quick = card(f"""<div class="qa">
      <a href="/patients/new">{ui.ICONS['pat']} New patient</a>
      <a href="/visits/new">{ui.ICONS['vis']} New visit</a>
      <a href="/bookings">{ui.ICONS['book']} Booking</a>
      <a href="/revenue/new">{ui.ICONS['money']} Add payment</a>
    </div>""", "Quick actions")

    # this week
    bars = []
    week = db.q("""SELECT visit_date_millis v FROM visits WHERE visit_date_millis>=?""",
                (int((dt.datetime.now() - dt.timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000),))
    counts = {}
    for r in week:
        k = dt.datetime.fromtimestamp(r["v"] / 1000).strftime("%a")
        counts[k] = counts.get(k, 0) + 1
    order = [(dt.datetime.now() - dt.timedelta(days=i)).strftime("%a") for i in range(6, -1, -1)]
    top = max([counts.get(k, 0) for k in order] + [1])
    for k in order:
        c = counts.get(k, 0)
        bars.append(f'<div class="b"><span>{k}</span><div class="track">'
                    f'<div class="fill" style="width:{int(c/top*100)}%"></div></div><em>{c}</em></div>')
    weekcard = card(f'<div class="bars">{"".join(bars)}</div>', "Visits this week",
                    f"{sum(counts.values())} visits")

    recent = db.q("""SELECT p.*, (SELECT MAX(visit_date_millis) FROM visits v WHERE v.patient_id=p.id) last_visit,
                     (SELECT SUM(price*quantity) FROM clinic_expenses e WHERE e.title LIKE '%'||p.full_name||'%'
                        AND e.expense_date_millis >= ?) paid
                     FROM patients p ORDER BY p.updated_at_millis DESC, p.id DESC LIMIT 4""",
                  (int((dt.datetime.now() - dt.timedelta(days=30)).timestamp() * 1000),))
    rrows = []
    for p in recent:
        svc = db.q("SELECT * FROM service_records WHERE patient_id=? ORDER BY id DESC LIMIT 1", (p["id"],), one=True)
        status = ""
        if svc:
            if svc["service_type"] == "PREGNANCY_FOLLOWUP" and svc["edd_millis"]:
                status = pill(f"Pregnant · {ui.ga_from_edd(svc['edd_millis'])}", "g")
            else:
                status = pill(SERVICE_LABEL.get(svc["service_type"], ""), "b" if svc["service_type"] == "ICSI" else "")
        rrows.append([f'<a class="nm ar" href="/patients/{p["id"]}">{esc(p["full_name"])}</a>', status,
                      f'<span class="tiny">{d(p["last_visit"])}</span>',
                      f'<span class="num">{money(p["paid"] or 0, cur)}</span>',
                      '<span style="color:#A79C9C">›</span>'])
    recentcard = card(table(["Patient", "Status", "Last visit", "Paid (30 days)", ""], rrows),
                      "Recent patients", "last 4 files opened",
                      '<a class="btn" href="/patients">All patients</a>')

    low = db.q("SELECT COUNT(*) c FROM stock_items WHERE in_qty<=min_level", one=True)["c"]
    missed = db.q("""SELECT COUNT(*) c FROM appointments WHERE status='SCHEDULED'
                     AND appointment_time_millis < ? AND appointment_time_millis>=?""", (int(dt.datetime.now().timestamp()*1000), a0), one=True)["c"]
    alerts = card(f"""<div class="tiny" style="line-height:1.6">
      <div style="display:flex;gap:8px;padding:7px 0;border-bottom:1px solid #F1ECE4">
        {pill("Stock", "a")}<span>{low} items at or below the minimum</span></div>
      <div style="display:flex;gap:8px;padding:7px 0;border-bottom:1px solid #F1ECE4">
        {pill("Booking", "a")}<span>{pending} bookings waiting for confirmation</span></div>
      <div style="display:flex;gap:8px;padding:7px 0">
        {pill("Today", "g")}<span>{missed} booked and not marked arrived</span></div>
    </div>""", "Alerts", actions='<a class="btn sm" href="/alerts">Open</a>')

    body = (stats
            + f'<div class="row" style="align-items:stretch"><div class="grow">{todays}</div>'
              f'<div class="col side330">{quick}{weekcard}</div></div>'
            + f'<div class="row" style="align-items:stretch"><div class="grow">{recentcard}</div>'
              f'<div class="col side330">{alerts}</div></div>')
    return layout("Dashboard", f"{esc(settings().get('clinic_name') or 'My Clinic')} · {dt.datetime.now():%A, %d %B %Y}",
                  body, "/")


# ------------------------------------------------------------------ patients
PATIENT_SQL = """
SELECT p.*,
  (SELECT MAX(visit_date_millis) FROM visits v WHERE v.patient_id=p.id) last_visit,
  (SELECT MIN(appointment_time_millis) FROM appointments a WHERE a.patient_id=p.id
     AND a.appointment_time_millis>=? AND a.status='SCHEDULED') next_booking,
  (SELECT service_type FROM service_records s WHERE s.patient_id=p.id ORDER BY s.id DESC LIMIT 1) svc,
  (SELECT edd_millis FROM service_records s WHERE s.patient_id=p.id ORDER BY s.id DESC LIMIT 1) edd,
  (SELECT risk_level FROM service_records s WHERE s.patient_id=p.id ORDER BY s.id DESC LIMIT 1) risk
FROM patients p
"""

FILTERS = [("all", "All"), ("pregnancy", "Pregnant"), ("icsi", "ICSI"),
           ("gynae", "Gynaecology"), ("ovulation", "Ovulation"), ("inactive", "Inactive")]
FILTER_MATCH = {
    "pregnancy": lambda r: r["svc"] == "PREGNANCY_FOLLOWUP",
    "icsi": lambda r: r["svc"] == "ICSI",
    "gynae": lambda r: r["svc"] == "GYNECOLOGY_EXAM",
    "ovulation": lambda r: r["svc"] == "OVULATION_MONITORING",
    "inactive": lambda r: not r["svc"],
}


def short_doc(name):
    """'Dr. Mahmoud Mohamed Abo El-Ata' -> 'Dr. Mahmoud' in tables."""
    parts = (name or "").split()
    if len(parts) >= 2 and parts[0] == "Dr.":
        return " ".join(parts[:2])
    return name or ""


def patient_status(p):
    if not p.get("svc"):
        return pill("No active service")
    if p["svc"] == "PREGNANCY_FOLLOWUP":
        ga = ui.ga_from_edd(p.get("edd") or 0)
        kind = "r" if (p.get("risk") or "").startswith("High") else "g"
        return pill(f"Pregnant · {ga}" if ga else "Pregnant", kind)
    if p["svc"] == "ICSI":
        return pill("ICSI cycle", "b")
    return pill(SERVICE_LABEL.get(p["svc"], p["svc"]))


def patients_list(qs):
    now = int(dt.datetime.now().timestamp() * 1000)
    q = (qs.get("q", [""])[0] or "").strip()
    f = qs.get("f", ["all"])[0]
    page = max(1, int(qs.get("page", ["1"])[0] or 1))
    per = 12
    sql = PATIENT_SQL
    args = [now]
    if q:
        sql += " WHERE (p.full_name LIKE ? OR p.phone LIKE ? OR p.file_number LIKE ?)"
        args += [f"%{q}%"] * 3
    rows = db.q(sql, args)
    if f in FILTER_MATCH:
        rows = [r for r in rows if FILTER_MATCH[f](r)]
    rows.sort(key=lambda r: (r["next_booking"] is None, r["next_booking"] or 0, r["full_name"]))
    total = len(rows)
    rows = rows[(page - 1) * per: page * per]

    chips = "".join(
        f'<a class="chip{" on" if k == f else ""}" href="/patients?f={k}{"&q=" + esc(q) if q else ""}">{esc(lbl)}</a>'
        for k, lbl in FILTERS)
    body = []
    for p in rows:
        body.append([
            f'<a class="nm ar" href="/patients/{p["id"]}">{esc(p["full_name"])}</a>',
            f'<span class="tiny">{esc(p["file_number"])}</span>',
            f'<span class="num">{p["age"]}</span>',
            f'<span class="num">{esc(p["phone"])}</span>',
            patient_status(p),
            f'<span class="tiny" style="color:#231B1B">{dtm(p["next_booking"]) if p["next_booking"] else "—"}</span>',
            f'<span class="tiny">{d(p["last_visit"])}</span>',
            '<span style="color:#A79C9C">›</span>',
        ])
    pages_n = max(1, (total + per - 1) // per)
    pager = "".join(
        f'<a class="btn sm{" pri" if i == page else ""}" href="/patients?f={f}&page={i}{"&q=" + esc(q) if q else ""}">{i}</a>'
        for i in range(1, min(pages_n, 6) + 1))
    table_html = card(
        f"""<div style="display:flex;gap:10px;align-items:center;padding:14px 20px;border-bottom:1px solid var(--line);flex-wrap:wrap">
        <form class="search" style="margin:0;width:330px;background:#fff" action="/patients">
          {ui.ICONS['srch']}<input name="q" value="{esc(q)}" placeholder="Search name, phone, file number">
          <input type="hidden" name="f" value="{f}"></form>
        <div class="chips">{chips}</div>
        <span class="tiny" style="margin-left:auto">Sorted by next booking</span></div>
        {table(["Patient", "File", "Age", "Phone", "Status", "Next booking", "Last visit", ""], body,
               "No patients match.")}
        <div style="display:flex;align-items:center;padding:14px 20px;border-top:1px solid var(--line)">
          <span class="tiny">Showing {len(rows)} of {total}</span>
          <div style="margin-left:auto;display:flex;gap:6px">{pager}</div></div>""",
        "Patients", f"{total} registered",
        f'<a class="btn" href="/patients/export">{ui.ICONS["down"]} Export</a>'
        f'<a class="btn pri" href="/patients/new">{ui.ICONS["plus"]} New patient</a>')
    return layout("Patients", f"{esc(settings().get('clinic_name') or 'My Clinic')} · {total} registered",
                  table_html, "/patients")


def patient_new(qs=None, form=None, error=""):
    f = form or {}
    err = f'<div class="card pad" style="border-color:#F0CFCF;background:#FBEAEA;color:#A93A3A">{esc(error)}</div>' if error else ""
    body = err + f"""<form method="post" action="/patients/new">
      <div class="card">
        <div class="chead"><h2>New patient</h2><span class="sub">the same fields as the app's patient form</span>
          <div class="right"><a class="btn" href="/patients">Cancel</a>
            <button class="btn pri" type="submit">Save patient</button></div></div>
        <div class="pad">
          <div class="grid3">
            {field("Full name", "full_name", f.get("full_name", ""))}
            {field("Phone", "phone", f.get("phone", ""))}
            {field("Age", "age", f.get("age", ""), "number")}
            {field("File number", "file_number", f.get("file_number", ""), placeholder="filled automatically")}
            {field("Blood type", "blood_type", f.get("blood_type", "Unknown"), "select",
                   ["Unknown", "O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"])}
            {field("Marital status", "marital_status", f.get("marital_status", ""), "select",
                   ["", "Married", "Single", "Widowed", "Divorced"])}
            {field("Gravidity", "gravidity", f.get("gravidity", "0"), "number")}
            {field("Parity", "parity", f.get("parity", "0"), "number")}
            {field("Abortions", "abortions", f.get("abortions", "0"), "number")}
            {field("Clinic", "clinic_name", f.get("clinic_name", "Al Mansurah"), "select",
                   [c["name"] for c in db.q("SELECT name FROM clinic_list ORDER BY sort_order")])}
            {field("Address", "address", f.get("address", ""))}
            {field("Emergency contact", "emergency_contact", f.get("emergency_contact", ""))}
            {field("Allergies", "allergies", f.get("allergies", ""), wide=True)}
            {field("Chronic conditions", "chronic_conditions", f.get("chronic_conditions", ""), wide=True)}
            {field("General notes", "general_notes", f.get("general_notes", ""), "textarea", wide=True)}
          </div>
        </div>
      </div></form>"""
    return layout("New patient", "Patients · new file", body, "/patients")


def create_patient(form):
    name = (form.get("full_name") or "").strip()
    if not name:
        return None
    now = int(dt.datetime.now().timestamp() * 1000)
    file_no = (form.get("file_number") or "").strip()
    if not file_no:
        last = db.q("SELECT file_number FROM patients ORDER BY CAST(file_number AS INTEGER) DESC LIMIT 1", one=True)
        file_no = str(int(last["file_number"]) + 1) if last and last["file_number"].isdigit() else "1001"
    return db.x("""INSERT INTO patients (file_number,full_name,phone,age,blood_type,gravidity,parity,abortions,
                allergies,chronic_conditions,emergency_contact,general_notes,address,clinic_name,
                created_at_millis,updated_at_millis,marital_status)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
               (file_no, name, form.get("phone", ""), int(form.get("age") or 0),
                form.get("blood_type", "Unknown"), int(form.get("gravidity") or 0),
                int(form.get("parity") or 0), int(form.get("abortions") or 0),
                form.get("allergies", ""), form.get("chronic_conditions", ""),
                form.get("emergency_contact", ""), form.get("general_notes", ""),
                form.get("address", ""), form.get("clinic_name", "Al Mansurah"), now, now,
                form.get("marital_status", "")))


def patient_file(pid, qs):
    p = db.q("SELECT * FROM patients WHERE id=?", (pid,), one=True)
    if not p:
        return None
    tab = qs.get("tab", ["visits"])[0]
    now = int(dt.datetime.now().timestamp() * 1000)
    services = db.q("SELECT * FROM service_records WHERE patient_id=? ORDER BY id DESC", (pid,))
    svc = services[0] if services else None
    visits = db.q("SELECT * FROM visits WHERE patient_id=? ORDER BY visit_date_millis DESC", (pid,))
    nxt = db.q("""SELECT * FROM appointments WHERE patient_id=? AND appointment_time_millis>=?
                  AND status='SCHEDULED' ORDER BY appointment_time_millis LIMIT 1""", (pid, now), one=True)

    header = f"""<div class="card pad" style="display:flex;gap:18px;align-items:center">
      <div style="width:56px;height:56px;border-radius:14px;background:#F3EDE2;color:var(--burgundy);
        display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:700">
        {esc(p['full_name'][:1])}</div>
      <div style="min-width:0">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <h2 class="ar" style="font-size:19px;font-weight:600">{esc(p['full_name'])}</h2>
          {patient_status({'svc': svc['service_type'] if svc else None,
                           'edd': svc['edd_millis'] if svc else None,
                           'risk': svc['risk_level'] if svc else None})}
          {pill('File ' + p['file_number'])}
          {pill(p['blood_type']) if p['blood_type'] and p['blood_type'] != 'Unknown' else ''}
        </div>
        <div class="tiny" style="margin-top:6px">{p['age']} years · {esc(p['phone'])} ·
          {esc(p['address'])} · last visit {d(visits[0]['visit_date_millis']) if visits else '—'} ·
          next booking {dtm(nxt['appointment_time_millis']) if nxt else '—'}</div>
      </div>
      <div style="margin-left:auto;display:flex;gap:8px">
        <a class="btn" href="/patients/{pid}/print">{ui.ICONS['print']} Patient file</a>
        <a class="btn pri" href="/visits/new?patient={pid}">{ui.ICONS['plus']} New visit</a>
      </div></div>"""

    tabs = [("visits", "Visits"), ("protocols", "Protocols"), ("rosheta", "Rosheta"),
            ("instructions", "Instructions"), ("payments", "Payments"), ("details", "Details")]
    tabbar = '<div class="tabs">' + "".join(
        f'<a class="{"on" if k == tab else ""}" href="/patients/{pid}?tab={k}">{esc(lbl)}</a>'
        for k, lbl in tabs) + "</div>"

    if tab == "visits":
        cards = []
        for i, v in enumerate(visits):
            openattr = " open" if i == 0 else ""
            rx = "".join(f"<div>{esc(line)}</div>" for line in (v["prescription"] or "").split("\n") if line.strip()) or '<span class="muted">—</span>'
            cards.append(f"""<details class="visitcard"{openattr}>
              <summary class="vh" style="cursor:pointer;list-style:none">
                <span class="d">{d(v['visit_date_millis'])}</span>
                <span class="s">{esc(v['visit_type'])} · {esc(v['service_label'] or SERVICE_LABEL.get(v['service_type'], ''))}</span>
                {pill(money(v['price'], currency())) if v['price'] else ''}
                <span class="arrow">open</span></summary>
              <div class="pad">
                <div class="kv">
                  <div><div class="k">Complaint</div><div class="v">{esc(v['chief_complaint']) or '—'}</div></div>
                  <div><div class="k">Blood pressure</div><div class="v">{esc(v['blood_pressure']) or '—'}</div></div>
                  <div><div class="k">Weight</div><div class="v">{esc(v['body_weight_kg']) + ' kg' if v['body_weight_kg'] else '—'}</div></div>
                  <div><div class="k">Examination</div><div class="v">{esc(v['clinical_examination']) or '—'}</div></div>
                  <div><div class="k">Ultrasound</div><div class="v">{esc(v['ultrasound_findings']) or '—'}</div></div>
                  <div><div class="k">Diagnosis</div><div class="v">{esc(v['diagnosis']) or '—'}</div></div>
                </div>
                <div class="hr"></div>
                <div class="k" style="font-size:10.5px;letter-spacing:.09em;text-transform:uppercase;color:var(--faint)">Rosheta</div>
                <div style="font-size:13px;line-height:1.7;margin-top:6px">{rx}</div>
                <div class="hr"></div>
                <div class="kv">
                  <div><div class="k">Next visit</div><div class="v">{d(v['next_visit_date_millis'])}</div></div>
                  <div><div class="k">Investigations</div><div class="v">{esc(v['requested_investigations']) or '—'}</div></div>
                  <div><div class="k">Actions</div><div class="v">
                    <a class="btn sm" href="/visits/{v['id']}">{ui.ICONS['edit']} Edit</a>
                    <a class="btn sm" href="/visits/{v['id']}/rosheta">{ui.ICONS['print']} Rosheta</a></div></div>
                </div>
              </div></details>""")
        content = (f'<div class="pad" style="background:#FCFAF7">{"".join(cards) or "<div class=empty>No visits yet.</div>"}'
                   f'<div class="footer-note">Visits newest first · the arrow opens the visit in place, every field shown</div></div>')
    elif tab == "protocols":
        content = protocols_panel(svc)
    elif tab == "rosheta":
        content = rosheta_panel(pid, visits)
    elif tab == "instructions":
        content = instructions_panel(svc)
    elif tab == "payments":
        content = payments_panel(pid, p)
    else:
        content = details_panel(p)

    side = f"""<div class="col side330">
      {pregnancy_card(svc)}
      {card(f'''<div class="tiny" style="line-height:1.7">Allergies: {esc(p['allergies']) or 'none recorded'}<br>
        Chronic: {esc(p['chronic_conditions']) or 'none recorded'}<br>
        Emergency: {esc(p['emergency_contact']) or '—'}</div>''', "Medical flags")}
    </div>"""
    body = header + f'<div class="row" style="align-items:flex-start"><div class="grow card">{tabbar}{content}</div>{side}</div>'
    return layout("Patient file", f"Patients · File {esc(p['file_number'])}", body, "/patients")


def pregnancy_card(svc):
    if not svc:
        return card('<div class="tiny">No service record yet.</div>', "Service")
    if svc["service_type"] != "PREGNANCY_FOLLOWUP":
        rows = f"""<div class="kv two">
          <div><div class="k">Service</div><div class="v">{esc(SERVICE_LABEL.get(svc['service_type'], ''))}</div></div>
          <div><div class="k">Status</div><div class="v">{esc(svc['status'].title())}</div></div>
          <div><div class="k">Episode</div><div class="v">{esc(svc['episode_label']) or '—'}</div></div>
          <div><div class="k">Next follow-up</div><div class="v">{d(svc['next_follow_up_millis'])}</div></div>
        </div>"""
        return card(rows, "Service")
    lmp = d(svc["lmp_millis"]) if svc["lmp_millis"] else "—"
    edd = d(svc["edd_millis"]) if svc["edd_millis"] else "—"
    ga = ui.ga_from_edd(svc["edd_millis"] or 0)
    return card(f"""<div class="kv two">
      <div><div class="k">LMP</div><div class="v">{lmp}</div></div>
      <div><div class="k">EDD</div><div class="v">{edd}</div></div>
      <div><div class="k">Gestational age</div><div class="v">{ga or '—'}</div></div>
      <div><div class="k">Risk</div><div class="v">{esc(svc['risk_level'])}</div></div>
    </div>""", "Pregnancy")


def protocols_panel(svc):
    if not svc:
        return '<div class="empty">No service record, so no protocol week yet.</div>'
    if svc["service_type"] == "PREGNANCY_FOLLOWUP" and svc["edd_millis"]:
        ga = ui.ga_from_edd(svc["edd_millis"])
        week = int(ga.split("w")[0]) if ga else 0
        items = db.q("SELECT * FROM protocol_items WHERE week<=? ORDER BY week DESC, sort_order LIMIT 12", (week,))
        rows = []
        for it in items:
            rows.append([f'<span class="num">W{it["week"]}</span>', esc(it["section"]),
                         f'<div><b>{esc(it["english_text"])}</b><div class="ar tiny" style="margin-top:4px">{esc(it["arabic_text"])}</div></div>',
                         pill(it["urgency"].title(), "a" if it["urgency"] == "MANDATORY" else "")])
        return (f'<div class="pad"><div class="tiny" style="margin-bottom:12px">Current week {week} · items for this week and before</div>'
                + table(["Week", "Section", "Item", "Urgency"], rows) +
                '<div class="footer-note" style="margin-top:14px">Week card, Settings › Protocols and this tab are the same screen</div></div>')
    return '<div class="empty">This service has no protocol weeks.</div>'


def rosheta_panel(pid, visits):
    rows = []
    for v in visits[:6]:
        first = (v["prescription"] or "").splitlines()
        rows.append([d(v["visit_date_millis"]), esc(v["diagnosis"]) or "—",
                     f'<span class="tiny">{esc(first[0]) if first else "—"}</span>',
                     f'<a class="btn sm" href="/visits/{v["id"]}/rosheta">{ui.ICONS["print"]} Print</a>'])
    return ('<div class="pad">' + table(["Visit", "Diagnosis", "First drug", ""], rows, "No rosheta yet.")
            + '<div class="footer-note" style="margin-top:14px">The visit rosheta is the reference: logo left, doctor header, drugs under the diagnosis</div></div>')


def instructions_panel(svc):
    if not svc or not svc["edd_millis"]:
        return '<div class="empty">No pregnancy dates, so no instructions yet.</div>'
    ga = ui.ga_from_edd(svc["edd_millis"])
    week = int(ga.split("w")[0]) if ga else 0
    items = db.q("SELECT * FROM protocol_items WHERE week<=? ORDER BY week DESC, sort_order LIMIT 10", (week,))
    blocks = "".join(f"""<div style="display:flex;gap:12px;padding:12px 0;border-bottom:1px solid #F1ECE4">
        <span style="color:var(--gold)">{ui.ICONS['check']}</span>
        <div><div style="font-size:13.5px">{esc(it['english_text'])}</div>
        <div class="ar" dir="rtl" style="font-size:13px;margin-top:5px;color:#3A2C2C">{esc(it['arabic_text'])}</div>
        {f'<div class="tiny" style="margin-top:5px">Why: {esc(it["why"])}</div>' if it['why'] else ''}</div></div>"""
                    for it in items)
    return f"""<div class="pad">
      <div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">
        <b style="font-size:14px">Patient instructions · week {week}</b>
        <span class="tiny">Arabic printed for the patient, English kept for the file</span>
        <a class="btn sm" style="margin-left:auto" href="/protocols/instructions/print">{ui.ICONS['print']} Print</a>
      </div>{blocks}</div>"""


def payments_panel(pid, p):
    rows = db.q("SELECT * FROM clinic_expenses WHERE title LIKE ? ORDER BY expense_date_millis DESC",
                (f"%{p['full_name']}%",))
    trows = [[d(r["expense_date_millis"]), esc(r["title"].split("—")[0].strip()), esc(r["category"]),
              f'<span class="num">{money(r["price"] * r["quantity"], currency())}</span>', esc(r["notes"])] for r in rows]
    total = sum(r["price"] * r["quantity"] for r in rows)
    return ('<div class="pad">' + table(["Date", "Service", "Category", "Amount", "Method"], trows, "No payments recorded.")
            + f'<div style="display:flex;padding-top:14px"><span class="tiny">Total paid</span>'
              f'<span class="num" style="margin-left:auto;font-weight:600">{money(total, currency())}</span></div></div>')


def details_panel(p):
    return f"""<form method="post" action="/patients/{p['id']}">
      <div class="pad"><div class="grid3">
        {field("Full name", "full_name", p["full_name"])}
        {field("Phone", "phone", p["phone"])}
        {field("Age", "age", p["age"], "number")}
        {field("File number", "file_number", p["file_number"])}
        {field("Blood type", "blood_type", p["blood_type"], "select",
               ["Unknown", "O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"])}
        {field("Marital status", "marital_status", p["marital_status"], "select",
               ["", "Married", "Single", "Widowed", "Divorced"])}
        {field("Gravidity", "gravidity", p["gravidity"], "number")}
        {field("Parity", "parity", p["parity"], "number")}
        {field("Abortions", "abortions", p["abortions"], "number")}
        {field("Address", "address", p["address"])}
        {field("Emergency contact", "emergency_contact", p["emergency_contact"])}
        {field("Clinic", "clinic_name", p["clinic_name"])}
        {field("Allergies", "allergies", p["allergies"], wide=True)}
        {field("Chronic conditions", "chronic_conditions", p["chronic_conditions"], wide=True)}
        {field("General notes", "general_notes", p["general_notes"], "textarea", wide=True)}
      </div>
      <div style="display:flex;gap:8px;margin-top:18px">
        <button class="btn pri" type="submit">Save changes</button>
        <span class="tiny" style="align-self:center">Created {d(p['created_at_millis'])} · last updated {d(p['updated_at_millis'])}</span>
      </div></div></form>"""


def update_patient(pid, form):
    now = int(dt.datetime.now().timestamp() * 1000)
    db.x("""UPDATE patients SET full_name=?,phone=?,age=?,file_number=?,blood_type=?,marital_status=?,
            gravidity=?,parity=?,abortions=?,address=?,emergency_contact=?,clinic_name=?,allergies=?,
            chronic_conditions=?,general_notes=?,updated_at_millis=? WHERE id=?""",
         (form.get("full_name", ""), form.get("phone", ""), int(form.get("age") or 0),
          form.get("file_number", ""), form.get("blood_type", "Unknown"), form.get("marital_status", ""),
          int(form.get("gravidity") or 0), int(form.get("parity") or 0), int(form.get("abortions") or 0),
          form.get("address", ""), form.get("emergency_contact", ""), form.get("clinic_name", ""),
          form.get("allergies", ""), form.get("chronic_conditions", ""), form.get("general_notes", ""),
          now, pid))


# ------------------------------------------------------------------ visits
def visits_list(qs):
    now = dt.datetime.now()
    f = qs.get("f", ["today"])[0]
    a0, a1 = day_bounds()
    if f == "today":
        where, args = "v.visit_date_millis>=? AND v.visit_date_millis<?", [a0, a1]
    elif f == "week":
        w0 = int((now - dt.timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
        where, args = "v.visit_date_millis>=?", [w0]
    else:
        where, args = "1=1", []
    rows = db.q(f"""SELECT v.*, p.full_name, p.file_number FROM visits v JOIN patients p ON p.id=v.patient_id
                    WHERE {where} ORDER BY v.visit_date_millis DESC LIMIT 60""", args)
    body = []
    for v in rows:
        body.append([f'<span class="tm">{d(v["visit_date_millis"])}</span>',
                     f'<a class="nm ar" href="/patients/{v["patient_id"]}?tab=visits">{esc(v["full_name"])}</a>',
                     esc(v["service_label"] or SERVICE_LABEL.get(v["service_type"], "")),
                     esc(v["visit_type"]), esc(v["diagnosis"]) or '<span class="muted">—</span>',
                     f'<span class="num">{money(v["price"], currency())}</span>',
                     f'<a class="btn sm" title="Print rosheta" href="/visits/{v["id"]}/rosheta">{ui.ICONS["print"]}</a>'
                     f'<a class="btn sm" title="Edit visit" href="/visits/{v["id"]}">{ui.ICONS["edit"]}</a>'])
    chips = "".join(f'<a class="chip{" on" if k == f else ""}" href="/visits?f={k}">{esc(lbl)}</a>'
                    for k, lbl in [("today", "Today"), ("week", "This week"), ("all", "All visits")])
    queue = db.q("""SELECT a.*, p.full_name FROM appointments a JOIN patients p ON p.id=a.patient_id
                    WHERE a.appointment_time_millis>=? AND a.appointment_time_millis<? 
                    ORDER BY a.appointment_time_millis""", (a0, a1))
    qrows = []
    for a in queue:
        qrows.append(f"""<a class="li" href="/visits/new?patient={a['patient_id']}&appt={a['id']}">
          <div style="min-width:0"><b class="ar">{esc(a['full_name'])}</b>
          <span>{esc(a['title'] or SERVICE_LABEL.get(a['service_type'], ''))} · {esc(a['doctor_name'].replace('Dr. ',''))}</span></div>
          <div class="meta"><span class="tm">{t(a['appointment_time_millis'])}</span>{status_pill(a['status'])}</div></a>""")
    queue_card = card(f'<div>{"".join(qrows) or "<div class=empty>No one booked today.</div>"}</div>',
                      "Visit queue", f"{len(queue)} today")
    body_html = (f'<div class="card" style="display:flex;align-items:center;gap:14px;padding:14px 20px">'
                 f'<div class="chips">{chips}</div>'
                 f'<form class="search" style="margin-left:auto;width:280px;background:#fff" action="/patients">'
                 f'{ui.ICONS["srch"]}<input name="q" placeholder="Search patients"></form>'
                 f'<a class="btn pri" href="/visits/new">{ui.ICONS["plus"]} New visit</a></div>'
                 f'<div class="row" style="align-items:flex-start">'
                 f'<div class="grow">{card(table(["Date", "Patient", "Service", "Type", "Diagnosis", "Price", ""], body, "No visits yet."), "Visits", f"{len(rows)} shown")}</div>'
                 f'<div class="col side330">{queue_card}</div></div>')
    return layout("Visits", f"{esc(settings().get('clinic_name') or 'My Clinic')} · {f}", body_html, "/visits")


VISIT_TABS = [("t1", "Complaint", "p1"), ("t2", "Examination", "p2"), ("t3", "Ultrasound", "p3"),
              ("t4", "Diagnosis", "p4"), ("t5", "Prescription", "p5"), ("t6", "Protocol", "p6")]


def visit_form(qs, visit_id=None):
    patient_id = int(qs.get("patient", ["0"])[0] or 0)
    v = db.q("SELECT * FROM visits WHERE id=?", (visit_id,), one=True) if visit_id else None
    if v:
        patient_id = v["patient_id"]
    p = db.q("SELECT * FROM patients WHERE id=?", (patient_id,), one=True)
    if not p:
        return layout("New visit", "Visits", '<div class="card pad">Choose a patient first. '
                      '<a class="btn" href="/patients">Open patients</a></div>', "/visits")
    svc = db.q("SELECT * FROM service_records WHERE patient_id=? ORDER BY id DESC LIMIT 1", (patient_id,), one=True)
    services = db.q("SELECT * FROM service_records WHERE patient_id=?", (patient_id,))
    docs = [r["name"] for r in db.q("SELECT name FROM doctors ORDER BY id")]
    appt = qs.get("appt", [""])[0]
    val = lambda k, dflt="": (v[k] if v and v.get(k) is not None else dflt)

    head = f"""<div class="card pad" style="display:flex;gap:16px;align-items:center">
      <div style="width:48px;height:48px;border-radius:12px;background:#F3EDE2;color:var(--burgundy);
        display:flex;align-items:center;justify-content:center;font-size:18px;font-weight:700">{esc(p['full_name'][:1])}</div>
      <div><div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <h2 class="ar" style="font-size:17px;font-weight:600">{esc(p['full_name'])}</h2>
        {patient_status({'svc': svc['service_type'] if svc else None, 'edd': svc['edd_millis'] if svc else None,
                         'risk': svc['risk_level'] if svc else None})}
        {pill('File ' + p['file_number'])}</div>
        <div class="tiny" style="margin-top:5px">{p['age']} years · {esc(p['phone'])} ·
          {esc(p['allergies']) or 'no allergies recorded'}</div></div>
      <div style="margin-left:auto;display:flex;gap:8px">
        <a class="btn" href="/patients/{patient_id}?tab=visits">Patient file</a>
        <button class="btn pri" type="submit" form="visitform">{ui.ICONS['check']} Save visit</button>
      </div></div>"""

    def pane(pid_, inner):
        return f'<div class="rpane" id="{pid_}">{inner}</div>'

    form = f"""<form method="post" action="/visits/save" id="visitform" class="card" style="margin-top:18px">
      <input type="hidden" name="visit_id" value="{visit_id or ''}">
      <input type="hidden" name="patient_id" value="{patient_id}">
      <input type="hidden" name="appt" value="{esc(appt)}">
      <div class="pad" style="border-bottom:1px solid var(--line)">
        <div class="grid4">
          {field("Visit date", "visit_date", (dt.datetime.fromtimestamp(v['visit_date_millis']/1000).strftime('%Y-%m-%d') if v else dt.datetime.now().strftime('%Y-%m-%d')), "date")}
          {field("Service", "service_type", val("service_type", svc["service_type"] if svc else "PREGNANCY_FOLLOWUP"), "select", list(SERVICE_LABEL.items()))}
          {field("Visit type", "visit_type", val("visit_type", "Follow-up"), "select",
                 ["First visit", "Follow-up", "Consultation", "ICSI monitoring", "Ultrasound", "Injections", "Postnatal"])}
          {field("Price", "price", val("price", ""), "text", placeholder=currency())}
        </div>
      </div>
      <input class="rtab-1" type="radio" name="rtab" id="rtab1" checked style="display:none">
      <input class="rtab-2" type="radio" name="rtab" id="rtab2" style="display:none">
      <input class="rtab-3" type="radio" name="rtab" id="rtab3" style="display:none">
      <input class="rtab-4" type="radio" name="rtab" id="rtab4" style="display:none">
      <input class="rtab-5" type="radio" name="rtab" id="rtab5" style="display:none">
      <input class="rtab-6" type="radio" name="rtab" id="rtab6" style="display:none">
      <div class="rtabs">{''.join(f'<label for="rtab{i+1}">{esc(lbl)}</label>' for i, (tid, lbl, pid_) in enumerate(VISIT_TABS))}</div>
      <div class="rpanes">
        {pane("p1", f'''<div class="grid2">
          {field("Chief complaint", "chief_complaint", val("chief_complaint"), "textarea")}
          {field("History since last visit", "history_notes", val("history_notes"), "textarea")}
          {field("Gestational age", "gestational_age", val("gestational_age"), placeholder="e.g. 28w 3d")}
          {field("Vitals or metrics", "vitals_or_metrics", val("vitals_or_metrics"))}</div>''')}
        {pane("p2", f'''<div class="grid3">
          {field("Blood pressure", "blood_pressure", val("blood_pressure"), placeholder="110/70")}
          {field("Weight (kg)", "body_weight_kg", val("body_weight_kg"))}
          {field("Pulse (bpm)", "pulse_bpm", val("pulse_bpm"))}
          {field("Fetal heart (bpm)", "fetal_heart_rate_bpm", val("fetal_heart_rate_bpm"))}
          {field("Clinical examination", "clinical_examination", val("clinical_examination"), "textarea", wide=True)}</div>''')}
        {pane("p3", f'''<div class="grid2">
          {field("Ultrasound findings", "ultrasound_findings", val("ultrasound_findings"), "textarea")}
          {field("Investigations results", "investigations_results", val("investigations_results"), "textarea")}</div>''')}
        {pane("p4", f'''<div class="grid2">
          {field("Diagnosis", "diagnosis", val("diagnosis"), "textarea")}
          {field("Requested investigations", "requested_investigations", val("requested_investigations"), "textarea")}</div>''')}
        {pane("p5", f'''<div class="grid2">
          {field("Rosheta (one drug per line)", "prescription", val("prescription"), "textarea")}
          {field("Treatments", "treatments", val("treatments"), "textarea")}
          {field("Medications notes", "medications_notes", val("medications_notes"), "textarea", wide=True)}</div>''')}
        {pane("p6", f'''<div class="grid2">
          {field("Screening notes", "screening_notes", val("screening_notes"), "textarea")}
          {field("Vaccinations", "vaccinations_notes", val("vaccinations_notes"), "textarea")}
          {field("Interventions", "interventions_notes", val("interventions_notes"), "textarea", wide=True)}
          <div class="tiny" style="grid-column:1/-1">The week card for this pregnancy opens in Protocols and prints with the visit.</div></div>''')}
      </div>
      <div class="pad" style="border-top:1px solid var(--line)">
        <div class="grid3">
          {field("Next visit", "next_visit_date", (dt.datetime.fromtimestamp(v['next_visit_date_millis']/1000).strftime('%Y-%m-%d') if v and v['next_visit_date_millis'] else ""), "date")}
          {field("Medical notes", "medical_notes", val("medical_notes"))}
          {field("Service record", "service_record_id", str(svc["id"]) if svc else "", "select",
                 [(str(s2["id"]), f"{SERVICE_LABEL.get(s2['service_type'], s2['service_type'])} · {d(s2['visit_date_millis'])}") for s2 in services])}
        </div>
        <div style="display:flex;gap:8px;margin-top:16px">
          <button class="btn pri" type="submit">Save visit</button>
          <a class="btn" href="/patients/{patient_id}?tab=visits">Cancel</a>
        </div>
      </div></form>"""
    return layout("Visit" if visit_id else "New visit",
                  f"Visits · File {esc(p['file_number'])}", head + form, "/visits")


def save_visit(form):
    now = int(dt.datetime.now().timestamp() * 1000)
    pid = int(form.get("patient_id") or 0)
    vdate = form.get("visit_date") or dt.datetime.now().strftime("%Y-%m-%d")
    try:
        vms = int(dt.datetime.strptime(vdate, "%Y-%m-%d").timestamp() * 1000)
    except ValueError:
        vms = now
    nxt = form.get("next_visit_date") or ""
    nms = int(dt.datetime.strptime(nxt, "%Y-%m-%d").timestamp() * 1000) if nxt else None
    svc = form.get("service_type", "PREGNANCY_FOLLOWUP")
    fields = ("service_type,service_label,visit_date_millis,visit_type,price,history_notes,investigations_results,"
              "medications_notes,chief_complaint,gestational_age,body_weight_kg,pulse_bpm,blood_pressure,"
              "fetal_heart_rate_bpm,clinical_examination,ultrasound_findings,diagnosis,requested_investigations,"
              "treatments,vitals_or_metrics,medical_notes,prescription,next_visit_date_millis,screening_notes,"
              "vaccinations_notes,interventions_notes").split(",")
    vals = [svc, SERVICE_LABEL.get(svc, ""), vms, form.get("visit_type", ""), form.get("price", ""),
            form.get("history_notes", ""), form.get("investigations_results", ""), form.get("medications_notes", ""),
            form.get("chief_complaint", ""), form.get("gestational_age", ""), form.get("body_weight_kg", ""),
            form.get("pulse_bpm", ""), form.get("blood_pressure", ""), form.get("fetal_heart_rate_bpm", ""),
            form.get("clinical_examination", ""), form.get("ultrasound_findings", ""), form.get("diagnosis", ""),
            form.get("requested_investigations", ""), form.get("treatments", ""), form.get("vitals_or_metrics", ""),
            form.get("medical_notes", ""), form.get("prescription", ""), nms, form.get("screening_notes", ""),
            form.get("vaccinations_notes", ""), form.get("interventions_notes", "")]
    vid = form.get("visit_id") or ""
    if vid:
        sets = ",".join(f"{f}=?" for f in fields)
        db.x(f"UPDATE visits SET {sets} WHERE id=?", vals + [int(vid)])
        return int(vid)
    cols = ",".join(fields + ["patient_id", "service_record_id", "created_at_millis"])
    qs_ = ",".join("?" * (len(fields) + 3))
    srid = form.get("service_record_id") or None
    return db.x(f"INSERT INTO visits ({cols}) VALUES ({qs_})",
                vals + [pid, int(srid) if srid else None, now])


def rosheta(visit_id):
    v = db.q("SELECT * FROM visits WHERE id=?", (visit_id,), one=True)
    if not v:
        return None
    p = db.q("SELECT * FROM patients WHERE id=?", (v["patient_id"],), one=True)
    s = settings()
    prof = db.q("SELECT * FROM doctor_profile WHERE id=1", one=True) or {}
    doc = db.q("SELECT name FROM doctors ORDER BY id LIMIT 1", one=True) or {"name": s.get("doctor_name", "")}
    quals = "".join(f"<div>{esc(q)}</div>" for q in (prof.get("qualifications") or "").split("|") if q)
    drugs = "".join(f'<div class="line">{esc(line)}</div>' for line in (v["prescription"] or "").split("\n") if line.strip())
    logo = s.get("logo_b64") or ""
    mark = f'<img src="{logo}" style="width:100%;height:100%;object-fit:cover;border-radius:10px">' if logo else "A"
    sheet = f"""<div class="sheet">
      <div class="rxhead">
        <div class="rxlogo">{mark}</div>
        <div class="rxdoc">
          <div class="t">{esc(prof.get('title') or '')}</div>
          <div class="n">{esc(s.get('doctor_name') or doc['name'])}</div>
          <div class="q">{quals or esc(prof.get('specialty') or '')}</div>
        </div>
      </div>
      <div class="pt">
        <div>Patient: <b class="ar">{esc(p['full_name'])}</b></div>
        <div>Age: <b>{p['age']}</b></div>
        <div>File: <b>{esc(p['file_number'])}</b></div>
        <div>Date: <b>{d(v['visit_date_millis'])}</b></div>
      </div>
      <h3>Diagnosis</h3>
      <div class="line">{esc(v['diagnosis']) or '—'}</div>
      <h3>Prescription</h3>
      <div>{drugs or '<div class="line">—</div>'}</div>
      {f'<h3>Investigations</h3><div class="line">{esc(v["requested_investigations"])}</div>' if v['requested_investigations'] else ''}
      {f'<h3>Advice</h3><div class="line">{esc(v["treatments"])}</div>' if v['treatments'] else ''}
      <div class="pt" style="margin-top:26px">
        {f'<div>Next visit: <b>{d(v["next_visit_date_millis"])}</b></div>' if v['next_visit_date_millis'] else ''}
        <div style="margin-left:auto">{esc(s.get('phone') or '')}</div>
      </div>
    </div>"""
    body = f'<div class="noprint" style="display:flex;gap:8px;justify-content:center;margin-bottom:16px">' \
           f'<a class="btn" href="/patients/{p["id"]}?tab=rosheta">Back</a>' \
           f'<button class="btn pri" onclick="window.print()">{ui.ICONS["print"]} Print</button></div>' + sheet
    return layout("Rosheta", f"Visits · File {esc(p['file_number'])} · {d(v['visit_date_millis'])}", body, "/visits")


# ------------------------------------------------------------------ appointments
def appointments(qs):
    date_s = qs.get("date", [dt.datetime.now().strftime("%Y-%m-%d")])[0]
    try:
        base = dt.datetime.strptime(date_s, "%Y-%m-%d")
    except ValueError:
        base = dt.datetime.now()
    a0 = int(base.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
    a1 = a0 + 86400000
    group = qs.get("g", ["clinic"])[0]
    rows = db.q("""SELECT a.*, p.full_name, p.file_number FROM appointments a
                   JOIN patients p ON p.id=a.patient_id
                   WHERE a.appointment_time_millis>=? AND a.appointment_time_millis<?
                   ORDER BY a.appointment_time_millis""", (a0, a1))
    body = []
    for a in rows:
        if a["status"] == "ARRIVED":
            actions = f'<a class="btn sm pri" href="/visits/new?patient={a["patient_id"]}&appt={a["id"]}">Start visit</a>'
        else:
            actions = (f'<form method="post" action="/appointments/status" style="display:inline">'
                       f'<input type="hidden" name="id" value="{a["id"]}">'
                       f'<input type="hidden" name="status" value="ARRIVED">'
                       f'<input type="hidden" name="date" value="{date_s}">'
                       f'<button class="btn sm" type="submit">Arrived</button></form> '
                       f'<a class="btn sm" href="/visits/new?patient={a["patient_id"]}&appt={a["id"]}">Start visit</a>')
        body.append([f'<span class="tm">{t(a["appointment_time_millis"])}</span>',
                     f'<a class="nm ar" href="/patients/{a["patient_id"]}">{esc(a["full_name"])}</a>',
                     f'<span class="tiny">{esc(a["file_number"])}</span>',
                     esc(a["title"] or SERVICE_LABEL.get(a["service_type"], "")),
                     esc(short_doc(a["doctor_name"])),
                     status_pill(a["status"]), actions])
    prev = (base - dt.timedelta(days=1)).strftime("%Y-%m-%d")
    nxt = (base + dt.timedelta(days=1)).strftime("%Y-%m-%d")
    nav = (f'<a class="btn sm" href="/appointments?date={prev}&g={group}">‹ {dt.datetime.strptime(prev, "%Y-%m-%d"):%d %b}</a>'
           f'<a class="btn sm" href="/appointments?g={group}">Today</a>'
           f'<a class="btn sm" href="/appointments?date={nxt}&g={group}">{dt.datetime.strptime(nxt, "%Y-%m-%d"):%d %b} ›</a>')
    chips = "".join(f'<a class="chip{" on" if k == group else ""}" href="/appointments?date={date_s}&g={k}">{esc(l)}</a>'
                    for k, l in [("clinic", "Clinic"), ("doctor", "Doctor")])
    counts = {}
    for a in rows:
        counts[a["status"]] = counts.get(a["status"], 0) + 1
    summary = card(f"""<div class="kv two">
        <div><div class="k">Booked</div><div class="v">{len(rows)}</div></div>
        <div><div class="k">Arrived</div><div class="v">{counts.get('ARRIVED', 0)}</div></div>
        <div><div class="k">Scheduled</div><div class="v">{counts.get('SCHEDULED', 0)}</div></div>
        <div><div class="k">Cancelled</div><div class="v">{counts.get('CANCELLED', 0)}</div></div>
      </div>""", "This day")
    events = db.q("SELECT * FROM doctor_events WHERE done=0 ORDER BY start_ms LIMIT 4")
    evrows = [[d(e["start_ms"]), esc(e["title"]), pill(e["kind"].title())] for e in events]
    doc_card = card(table(["Date", "Event", "Kind"], evrows, "No events."), "Doctor events")
    main = card(table(["Time", "Patient", "File", "Service", "Doctor", "Status", ""], body,
                      "Nothing booked for this day."), base.strftime("%A, %d %B %Y"), actions=nav)
    return layout("Appointments", f"{esc(settings().get('clinic_name') or 'My Clinic')} · day view",
                  f'<div class="card" style="display:flex;align-items:center;gap:12px;padding:14px 20px">'
                  f'<div class="chips">{chips}</div><div style="margin-left:auto;display:flex;gap:8px">{nav}</div></div>'
                  f'<div class="row" style="align-items:flex-start"><div class="grow">{main}</div>'
                  f'<div class="col side300">{summary}{doc_card}</div></div>', "/appointments")


# ------------------------------------------------------------------ bookings
def bookings(qs):
    tab = qs.get("tab", ["today"])[0]
    a0, a1 = day_bounds()
    reqs = db.q("SELECT * FROM booking_requests ORDER BY preferred_day_millis, created_at_millis")
    if tab == "today":
        reqs = [r for r in reqs if a0 <= r["preferred_day_millis"] < a1]
    elif tab == "upcoming":
        reqs = [r for r in reqs if r["preferred_day_millis"] >= a0]
    rows = []
    for r in reqs:
        act = ""
        if r["status"] == "PENDING":
            act = (f'<form method="post" action="/bookings/status" style="display:inline">'
                   f'<input type="hidden" name="id" value="{r["id"]}">'
                   f'<input type="hidden" name="status" value="CONFIRMED">'
                   f'<button class="btn sm pri" type="submit">Confirm</button></form> '
                   f'<form method="post" action="/bookings/status" style="display:inline">'
                   f'<input type="hidden" name="id" value="{r["id"]}">'
                   f'<input type="hidden" name="status" value="DECLINED">'
                   f'<button class="btn sm danger" type="submit">Decline</button></form>')
        rows.append([f'<span class="tiny">{esc(r["reference_number"])}</span>',
                     f'<b class="ar">{esc(r["full_name"])}</b>', f'<span class="num">{esc(r["phone"])}</span>',
                     esc(SERVICE_LABEL.get(r["service_type"], "")), d(r["preferred_day_millis"]),
                     esc(r["period"].title()), status_pill(r["status"]), act])
    chips = "".join(f'<a class="chip{" on" if k == tab else ""}" href="/bookings?tab={k}">{esc(l)}</a>'
                    for k, l in [("today", "Today booking"), ("upcoming", "Upcoming"), ("all", "All requests")])
    pending = db.q("SELECT COUNT(*) c FROM booking_requests WHERE status='PENDING'", one=True)["c"]
    body = (f'<div class="card" style="display:flex;align-items:center;gap:12px;padding:14px 20px">'
            f'<div class="chips">{chips}</div>'
            f'<span class="tiny" style="margin-left:auto">{pending} waiting for confirmation</span></div>'
            + card(table(["Ref", "Patient", "Phone", "Service", "Preferred day", "Period", "Status", ""],
                         rows, "No booking requests."), "Booking requests", f"{len(rows)} shown"))
    return layout("Bookings", f"{esc(settings().get('clinic_name') or 'My Clinic')} · patient app requests",
                  body, "/bookings")


# ------------------------------------------------------------------ revenue
def revenue(qs):
    cur = currency()
    period = qs.get("p", ["month"])[0]
    now = dt.datetime.now()
    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "week":
        start = (now - dt.timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    s0 = int(start.timestamp() * 1000)
    rows = db.q("SELECT * FROM clinic_expenses WHERE expense_date_millis>=? ORDER BY expense_date_millis DESC", (s0,))
    total = sum(r["price"] * r["quantity"] for r in rows)
    a0, a1 = day_bounds()
    today_total = db.q("""SELECT COALESCE(SUM(price*quantity),0) s FROM clinic_expenses
                          WHERE expense_date_millis>=? AND expense_date_millis<?""", (a0, a1), one=True)["s"]
    month_total = db.q("SELECT COALESCE(SUM(price*quantity),0) s FROM clinic_expenses WHERE expense_date_millis>=?",
                       (int(now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000),), one=True)["s"]
    units = db.q("SELECT COALESCE(SUM(in_qty),0) s FROM stock_items", one=True)["s"]
    low = db.q("SELECT COUNT(*) c FROM stock_items WHERE in_qty<=min_level", one=True)["c"]
    stats = ('<div class="stats three">'
             + stat("Today", f"{int(today_total):,}", "received today", unit=cur)
             + stat("This month", f"{int(month_total):,}", f"{len(rows)} payments in period", unit=cur)
             + stat("Stock on hand", f"{int(units):,}", f"{low} items at or below minimum", unit="units", down=bool(low))
             + '</div>')
    trows = [[d(r["expense_date_millis"]), esc(r["title"].split("—")[0].strip()), esc(r["category"]),
              f'<span class="num right">{money(r["price"] * r["quantity"], cur)}</span>', esc(r["notes"])] for r in rows]
    chips = "".join(f'<a class="chip{" on" if k == period else ""}" href="/revenue?p={k}">{esc(l)}</a>'
                    for k, l in [("today", "Today"), ("week", "This week"), ("month", "This month")])
    pay_card = card(f'<div style="display:flex;gap:10px;padding:14px 20px;border-bottom:1px solid var(--line)">'
                    f'<div class="chips">{chips}</div>'
                    f'<a class="btn pri" style="margin-left:auto" href="/revenue/new">{ui.ICONS["plus"]} Add payment</a></div>'
                    + table(["Date", "Service", "Category", "Amount", "Method"], trows, "No payments in this period.")
                    + f'<div style="display:flex;padding:14px 20px;border-top:1px solid var(--line)">'
                      f'<span class="tiny">{len(rows)} payments</span>'
                      f'<span class="num" style="margin-left:auto;font-weight:600">{money(total, cur)}</span></div>',
                    "Payments", start.strftime("%d %b %Y") + " to today")
    by = {}
    for r in rows:
        by[r["category"]] = by.get(r["category"], 0) + r["price"] * r["quantity"]
    top = max(by.values()) if by else 1
    bars = "".join(f'<div class="b"><span>{esc(k)}</span><div class="track">'
                   f'<div class="fill" style="width:{int(v/top*100)}%"></div></div><em>{int(v/1000)}k</em></div>'
                   for k, v in sorted(by.items(), key=lambda kv: -kv[1])[:6])
    side = card(f'<div class="bars">{bars or "<div class=tiny>No data.</div>"}</div>', "Revenue by service")
    cash = sum(r["price"] * r["quantity"] for r in rows if (r["notes"] or "") == "Cash")
    card_ = sum(r["price"] * r["quantity"] for r in rows if (r["notes"] or "") == "Card")
    closing = card(f"""<div class="kv two">
      <div><div class="k">Cash</div><div class="v">{money(cash, cur)}</div></div>
      <div><div class="k">Card</div><div class="v">{money(card_, cur)}</div></div>
      <div><div class="k">Payments</div><div class="v">{len(rows)}</div></div>
      <div><div class="k">Average</div><div class="v">{money(total / len(rows) if rows else 0, cur)}</div></div>
    </div>""", "This period")
    body = stats + f'<div class="row" style="align-items:flex-start"><div class="grow">{pay_card}</div>' \
                   f'<div class="col side330">{side}{closing}</div></div>'
    label = {"today": "today", "week": "this week", "month": "this month"}.get(period, period)
    return layout("Revenue", f"{esc(settings().get('clinic_name') or 'My Clinic')} · {label}", body, "/revenue")


def revenue_new(qs=None, form=None):
    f = form or {}
    cur = currency()
    opts = [(str(p["id"]), p["full_name"]) for p in db.q("SELECT id, full_name FROM patients ORDER BY full_name")]
    body = f"""<form method="post" action="/revenue/new"><div class="card">
      <div class="chead"><h2>Add payment</h2><span class="sub">one line per payment, as in the app</span>
        <div class="right"><a class="btn" href="/revenue">Cancel</a>
          <button class="btn pri" type="submit">Save payment</button></div></div>
      <div class="pad"><div class="grid3">
        {field("Patient", "patient_id", f.get("patient_id", ""), "select", opts)}
        {field("Service", "service", f.get("service", "Pregnancy follow-up"), "select",
               ["Consultation", "Pregnancy follow-up", "Ultrasound", "ICSI deposit", "Injections", "Postnatal check"])}
        {field("Amount", "amount", f.get("amount", ""), "text", placeholder=cur)}
        {field("Method", "method", f.get("method", "Cash"), "select", ["Cash", "Card", "Transfer"])}
        {field("Date", "date", f.get("date", dt.datetime.now().strftime("%Y-%m-%d")), "date")}
        {field("Category", "category", f.get("category", "Pregnancy"), "select",
               ["Pregnancy", "Gynaecology", "ICSI", "Ultrasound", "Injections", "Other"])}
        {field("Note", "note", f.get("note", ""), wide=True)}
      </div></div></div></form>"""
    return layout("Add payment", "Revenue · new payment", body, "/revenue")


def save_payment(form):
    p = db.q("SELECT full_name FROM patients WHERE id=?", (int(form.get("patient_id") or 0),), one=True)
    name = p["full_name"] if p else "Walk-in"
    date = form.get("date") or dt.datetime.now().strftime("%Y-%m-%d")
    ms_ = int(dt.datetime.strptime(date, "%Y-%m-%d").timestamp() * 1000)
    db.x("""INSERT INTO clinic_expenses (title,category,price,quantity,unit_label,expense_date_millis,notes,created_at_millis)
            VALUES (?,?,?,1,'visit',?,?,?)""",
         (f"{form.get('service','Payment')} — {name}", form.get("category", "Other"),
          float(form.get("amount") or 0), ms_, form.get("method", "Cash"),
          int(dt.datetime.now().timestamp() * 1000)))


# ------------------------------------------------------------------ stock
def stock(qs):
    items = db.q("SELECT * FROM stock_items ORDER BY in_qty<=min_level DESC, display_name")
    rows = []
    for it in items:
        low = it["in_qty"] <= it["min_level"]
        rows.append([f'<b>{esc(it["display_name"])}</b><div class="tiny">{esc(it["name"])}</div>',
                     f'<span class="num">{it["in_qty"]}</span>', f'<span class="num">{it["min_level"]}</span>',
                     pill("Low", "a") if low else pill("OK", "g"),
                     f'<form method="post" action="/stock/move" style="display:flex;gap:6px;align-items:center">'
                     f'<input type="hidden" name="item" value="{esc(it["name"])}">'
                     f'<input name="qty" type="number" value="1" style="width:64px;border:1px solid var(--line);border-radius:8px;padding:6px 8px;font:inherit">'
                     f'<select name="reason" style="border:1px solid var(--line);border-radius:8px;padding:6px 8px;font:inherit">'
                     f'<option value="PURCHASE">Purchase</option><option value="DISPENSE">Dispense</option>'
                     f'<option value="ADJUST">Adjust</option></select>'
                     f'<button class="btn sm" type="submit">Apply</button></form>'])
    moves = db.q("SELECT * FROM stock_moves ORDER BY ts DESC LIMIT 12")
    mrows = [[d(m["ts"]), esc(m["item_label"] or m["item_name"]),
              f'<span class="num">{m["qty"]:+d}</span>', esc(m["reason"].title())] for m in moves]
    low = sum(1 for it in items if it["in_qty"] <= it["min_level"])
    body = ('<div class="stats three">'
            + stat("Items tracked", len(items), "in the stock list")
            + stat("At or below minimum", low, "need a purchase order", down=bool(low))
            + stat("Units on hand", sum(it["in_qty"] for it in items), "across all items")
            + '</div>'
            + f'<div class="row" style="align-items:flex-start"><div class="grow">'
              f'{card(table(["Item", "On hand", "Minimum", "Status", "Move stock"], rows, "No stock items."), "Stock")}</div>'
              f'<div class="col side330">{card(table(["Date", "Item", "Qty", "Reason"], mrows, "No movements."), "Recent movements")}</div></div>')
    return layout("Stock", f"{esc(settings().get('clinic_name') or 'My Clinic')} · items and movements", body, "/stock")


def stock_move(form):
    item = form.get("item")
    qty = int(form.get("qty") or 0)
    reason = form.get("reason", "ADJUST")
    it = db.q("SELECT * FROM stock_items WHERE name=?", (item,), one=True)
    if not it:
        return
    delta = -qty if reason == "DISPENSE" else qty
    db.x("UPDATE stock_items SET in_qty=MAX(0,in_qty+?) WHERE name=?", (delta, item))
    db.x("INSERT INTO stock_moves (item_name,qty,ts,reason,item_label) VALUES (?,?,?,?,?)",
         (item, delta, int(dt.datetime.now().timestamp() * 1000), reason, it["display_name"]))

# ------------------------------------------------------------------ protocols
def protocols(qs):
    weeks = db.q("SELECT * FROM protocol_weeks ORDER BY week")
    week = int(qs.get("w", ["28"])[0] or 28)
    items = db.q("SELECT * FROM protocol_items WHERE week=? ORDER BY sort_order", (week,))
    wk = db.q("SELECT * FROM protocol_weeks WHERE week=?", (week,), one=True) or {}
    rows = []
    for it in items:
        cell = ["<b>" + esc(it["english_text"]) + "</b>"]
        if it["arabic_text"]:
            cell.append('<div class="ar" dir="rtl" style="margin-top:5px;font-size:13px;color:#3A2C2C">'
                        + esc(it["arabic_text"]) + "</div>")
        if it["why"]:
            cell.append('<div class="tiny" style="margin-top:6px">Why: ' + esc(it["why"]) + "</div>")
        if it["normal"]:
            cell.append('<div class="tiny">Normal: ' + esc(it["normal"]) + "</div>")
        rows.append(['<input type="checkbox" checked style="accent-color:var(--burgundy)">',
                     esc(it["section"]), "".join(cell),
                     pill(it["urgency"].title(), "a" if it["urgency"] == "MANDATORY" else "")])
    week_list = "".join(
        '<a class="li' + (" on" if w["week"] == week else "") + '" href="/protocols?w=' + str(w["week"]) + '">'
        + '<div><b>Week ' + str(w["week"]) + '</b><span>' + esc(w["name"]) + "</span></div></a>" for w in weeks)
    actions = ('<a class="btn" href="/protocols/print?w=' + str(week) + '">' + ui.ICONS["print"] + " Print</a>"
               '<a class="btn pri" href="/protocols/new?w=' + str(week) + '">' + ui.ICONS["plus"] + " Add item</a>")
    title = "Week " + str(week) + (" · " + wk["name"] if wk.get("name") else "")
    card_ = card(table(["", "Section", "Item", "Urgency"], rows, "Nothing for this week."),
                 title, "the week card, shared by Settings, EDD calc and the patient tab", actions)
    edd = card('<form method="get" action="/protocols">'
               '<div class="grid2" style="gap:10px">'
               + field("LMP", "lmp", qs.get("lmp", [""])[0], "date")
               + field("Cycle days", "cycle", qs.get("cycle", ["28"])[0], "number")
               + '</div><input type="hidden" name="w" value="' + str(week) + '">'
               '<button class="btn" style="width:100%;justify-content:center;margin-top:12px" type="submit">Calculate</button>'
               '</form>', "EDD calculator")
    calc = ""
    if qs.get("lmp"):
        try:
            lmp = dt.datetime.strptime(qs["lmp"][0], "%Y-%m-%d")
            cyc = int(qs.get("cycle", ["28"])[0] or 28)
            edd_d = lmp + dt.timedelta(days=280 + (cyc - 28))
            ga_days = max((dt.datetime.now() - lmp).days, 0)
            calc = card('<div class="kv two"><div><div class="k">EDD</div><div class="v">'
                        + edd_d.strftime("%d %b %Y") + '</div></div><div><div class="k">Gestational age</div><div class="v">'
                        + str(ga_days // 7) + "w " + str(ga_days % 7) + "d</div></div></div>", "Result")
        except ValueError:
            pass
    body = ('<div class="row" style="align-items:flex-start">'
            '<div class="card" style="width:260px;flex:0 0 260px">' + week_list + '</div>'
            '<div class="grow">' + card_ + '</div>'
            '<div class="col side300">' + edd + calc + '</div></div>')
    return layout("Protocols", (settings().get("clinic_name") or "My Clinic") + " · antenatal protocols",
                  body, "/protocols")


def protocols_print(qs):
    week = int(qs.get("w", ["28"])[0] or 28)
    items = db.q("SELECT * FROM protocol_items WHERE week<=? ORDER BY week, sort_order", (week,))
    s = settings()
    blocks = ""
    cur_week = None
    for it in items:
        if it["week"] != cur_week:
            cur_week = it["week"]
            blocks += "<h3>Week " + str(cur_week) + "</h3>"
        blocks += ('<div class="line" style="margin-bottom:8px"><b>' + esc(it["english_text"]) + "</b>"
                   '<div class="ar" dir="rtl">' + esc(it["arabic_text"]) + "</div></div>")
    sheet = ('<div class="sheet"><div class="rxhead"><div class="rxlogo">A</div>'
             '<div class="rxdoc"><div class="t">Patient instructions</div>'
             '<div class="n">' + esc(s.get("doctor_name") or "") + "</div>"
             '<div class="q">Up to week ' + str(week) + "</div></div></div>" + blocks + "</div>")
    body = ('<div class="noprint" style="display:flex;gap:8px;justify-content:center;margin-bottom:16px">'
            '<a class="btn" href="/protocols">Back</a>'
            '<button class="btn pri" onclick="window.print()">' + ui.ICONS["print"] + " Print</button></div>" + sheet)
    return layout("Patient instructions", "Protocols · up to week " + str(week), body, "/protocols")


# ------------------------------------------------------------------ services
SERVICE_TABS = [("PREGNANCY_FOLLOWUP", "Pregnancy"), ("GYNECOLOGY_EXAM", "Gynaecology"),
                ("OVULATION_MONITORING", "Ovulation"), ("ICSI", "ICSI")]


def services(qs):
    svc = qs.get("s", ["PREGNANCY_FOLLOWUP"])[0]
    rows = db.q("""SELECT p.*, s.patient_id patient_id, s.id sid, s.visit_date_millis, s.next_follow_up_millis, s.edd_millis,
                          s.risk_level, s.diagnosis, s.status
                   FROM service_records s JOIN patients p ON p.id=s.patient_id
                   WHERE s.service_type=? ORDER BY s.visit_date_millis DESC""", (svc,))
    body = []
    for r in rows:
        ga = ui.ga_from_edd(r["edd_millis"]) if r["edd_millis"] else ""
        body.append(['<a class="nm ar" href="/patients/' + str(r["patient_id"]) + '">' + esc(r["full_name"]) + "</a>",
                     '<span class="tiny">' + esc(r["file_number"]) + "</span>",
                     '<span class="tiny">' + d(r["visit_date_millis"]) + "</span>",
                     '<span class="tiny">' + d(r["next_follow_up_millis"]) + "</span>",
                     pill(ga, "g") if ga else '<span class="muted">—</span>',
                     esc(r["diagnosis"]) or '<span class="muted">—</span>',
                     status_pill(r["status"])])
    tabs = "".join('<a class="' + ("on" if k == svc else "") + '" href="/services?s=' + k + '">' + esc(l) + "</a>"
                   for k, l in SERVICE_TABS)
    fields_card = card('<div class="tiny" style="margin-bottom:12px">Fields kept for this service, as in the app</div>'
                       '<div class="grid3">'
                       + field("Episode label", "episode_label", "", "text", placeholder="e.g. G2P1")
                       + field("Next follow-up", "next_follow_up", "", "date")
                       + field("Periodic reminder", "periodic", "28", "number")
                       + field("Risk level", "risk", "Low Risk", "select", ["Low Risk", "Moderate Risk", "High Risk"])
                       + field("Diagnosis", "diagnosis", "")
                       + field("Notes", "notes", "")
                       + "</div>", "Service record", actions='<button class="btn pri" type="submit">Save</button>')
    main = card(table(["Patient", "File", "Last visit", "Next follow-up", "GA", "Diagnosis", "Status"], body,
                      "No patients on this service yet."), SERVICE_LABEL.get(svc, svc), str(len(rows)) + " patients")
    body_html = ('<div class="card" style="padding:0"><div class="tabs" style="border-radius:14px">' + tabs + "</div></div>"
                 '<div class="row" style="align-items:flex-start"><div class="grow">' + main + "</div>"
                 '<div class="col side330">' + fields_card + "</div></div>")
    return layout("Services", (settings().get("clinic_name") or "My Clinic") + " · " + SERVICE_LABEL.get(svc, svc),
                  body_html, "/services")


# ------------------------------------------------------------------ drugs
def drugs(qs):
    q = (qs.get("q", [""])[0] or "").strip()
    rows = db.q("SELECT * FROM drugs WHERE name LIKE ? OR category LIKE ? ORDER BY name", ("%" + q + "%", "%" + q + "%"))
    body = [["<b>" + esc(r["name"]) + "</b>", esc(r["form"]), esc(r["strength"]), esc(r["category"]),
             '<span class="tiny">' + esc(r["default_dose"]) + "</span>",
             '<span class="tiny">' + (esc(r["notes"]) or "—") + "</span>"] for r in rows]
    search = ('<form class="search" style="margin:0;width:240px" action="/drugs">' + ui.ICONS["srch"]
              + '<input name="q" value="' + esc(q) + '" placeholder="Search drugs"></form>')
    add = card('<div class="grid3">'
               + field("Name", "name", "")
               + field("Form", "form", "Tablet", "select", ["Tablet", "Capsule", "Injection", "Syrup", "Suppository", "Cream"])
               + field("Strength", "strength", "")
               + field("Category", "category", "")
               + field("Default dose", "default_dose", "")
               + field("Notes", "notes", "")
               + '</div><button class="btn pri" style="margin-top:14px" type="submit">Add drug</button>', "Add a drug")
    body_html = ('<div class="row" style="align-items:flex-start"><div class="grow">'
                 + card(table(["Name", "Form", "Strength", "Category", "Default dose", "Notes"], body, "No drugs match."),
                        "Drug library", str(len(rows)) + " drugs", search)
                 + '</div><div class="col side330"><form method="post" action="/drugs/new">' + add + "</form></div></div>")
    return layout("Drugs", (settings().get("clinic_name") or "My Clinic") + " · drug library", body_html, "/drugs")


def add_drug(form):
    db.x("INSERT INTO drugs (name,form,strength,category,default_dose,notes,active) VALUES (?,?,?,?,?,?,1)",
         (form.get("name", ""), form.get("form", ""), form.get("strength", ""), form.get("category", ""),
          form.get("default_dose", ""), form.get("notes", "")))


# ------------------------------------------------------------------ reports
def reports(qs):
    cur = currency()
    now = dt.datetime.now()
    months = []
    for i in range(6):
        m = (now.month - i - 1) % 12 + 1
        y = now.year - ((now.month - i - 1) // 12)
        m0 = dt.datetime(y, m, 1)
        m1 = dt.datetime(y + (1 if m == 12 else 0), (m % 12) + 1, 1)
        s0, s1 = int(m0.timestamp() * 1000), int(m1.timestamp() * 1000)
        pay = db.q("""SELECT COALESCE(SUM(price*quantity),0) s FROM clinic_expenses
                      WHERE expense_date_millis>=? AND expense_date_millis<?""", (s0, s1), one=True)["s"]
        vis = db.q("SELECT COUNT(*) c FROM visits WHERE visit_date_millis>=? AND visit_date_millis<?",
                   (s0, s1), one=True)["c"]
        newp = db.q("SELECT COUNT(*) c FROM patients WHERE created_at_millis>=? AND created_at_millis<?",
                    (s0, s1), one=True)["c"]
        months.append([m0.strftime("%B %Y"), '<span class="num">' + str(vis) + "</span>",
                       '<span class="num">' + str(newp) + "</span>",
                       '<span class="num right">' + money(pay, cur) + "</span>"])
    by_svc = db.q("SELECT service_type, COUNT(*) c FROM visits GROUP BY service_type ORDER BY c DESC")
    top = max([r["c"] for r in by_svc] + [1])
    bars = "".join('<div class="b"><span>' + esc(SERVICE_SHORT.get(r["service_type"], r["service_type"]))
                   + '</span><div class="track"><div class="fill" style="width:'
                   + str(int(r["c"] / top * 100)) + '%"></div></div><em>' + str(r["c"]) + "</em></div>"
                   for r in by_svc)
    monthly = card(table(["Month", "Visits", "New patients", "Revenue"], months), "Monthly report",
                   "last 6 months", '<a class="btn" href="/reports/monthly/print">' + ui.ICONS["print"] + " Print</a>")
    svc_card = card('<div class="bars">' + bars + "</div>", "Visits by service")
    file_card = card('<div class="tiny" style="line-height:1.7">The patient file prints as one document: header, '
                     'visits, protocols and rosheta.</div>'
                     '<a class="btn" style="width:100%;justify-content:center;margin-top:12px" href="/patients">'
                     "Open a patient file</a>", "Patient file")
    body = ('<div class="row" style="align-items:flex-start"><div class="grow">' + monthly + "</div>"
            '<div class="col side330">' + svc_card + file_card + "</div></div>")
    return layout("Reports", (settings().get("clinic_name") or "My Clinic") + " · reports", body, "/reports")
# ------------------------------------------------------------------ settings
def settings_home(qs):
    tiles = [
        ("/settings/clinic", "Clinic info", "Name, phone, logo and the doctor's printed header", "set"),
        ("/settings/clinics", "Clinics", "Branches, addresses and phones", "dash"),
        ("/settings/doctors", "Doctors", "The doctors whose names print on the rosheta", "pat"),
        ("/settings/hours", "Clinic hours", "Opening days and hours used by booking", "clock"),
        ("/settings/accounts", "Accounts and roles", "Staff accounts, roles and permissions", "user"),
        ("/settings/services", "Services and prices", "Visit prices per service", "money"),
        ("/protocols", "Protocols", "The antenatal week card", "pro"),
        ("/settings/backup", "Backup", "Export and import the database", "down"),
        ("/settings/occasions", "Occasions", "Banners on the patient booking pages", "app"),
        ("/alerts", "Alerts", "Stock, bookings and reminders", "bell"),
        ("/about", "About", "Version and build", "rep"),
    ]
    grid = "".join('<a href="' + p + '"><span class="ic">' + ui.ICONS[ic] + "</span><b>" + esc(t) + "</b>"
                   "<span>" + esc(sub) + "</span></a>" for p, t, sub, ic in tiles)
    return layout("Settings", (settings().get("clinic_name") or "My Clinic") + " · settings",
                  '<div class="menu">' + grid + "</div>", "/settings")


def settings_clinic(qs):
    s = settings()
    prof = db.q("SELECT * FROM doctor_profile WHERE id=1", one=True) or {}
    body = ('<form method="post" action="/settings/clinic"><div class="card">'
            '<div class="chead"><h2>Clinic info</h2><span class="sub">what prints on every rosheta and page</span>'
            '<div class="right"><button class="btn pri" type="submit">Save</button></div></div>'
            '<div class="pad"><div class="grid3">'
            + field("Clinic name", "clinic_name", s.get("clinic_name", ""))
            + field("Doctor name", "doctor_name", s.get("doctor_name", ""))
            + field("Phone", "phone", s.get("phone", ""))
            + field("Currency", "currency", s.get("currency", "EGP"), "select", ["EGP", "USD", "SAR", "AED"])
            + field("Credentials line", "credentials", s.get("credentials", ""), wide=True)
            + "</div></div></div>"
            '<div class="card" style="margin-top:18px"><div class="chead"><h2>Doctor profile</h2>'
            '<span class="sub">title, name and qualifications as they print</span></div><div class="pad"><div class="grid3">'
            + field("Title", "title", prof.get("title", ""))
            + field("Degrees", "degrees", prof.get("degrees", ""))
            + field("Specialty", "specialty", prof.get("specialty", ""))
            + field("Subspecialty", "subspecialty", prof.get("subspecialty", ""))
            + field("License", "license", prof.get("license", ""))
            + field("Qualifications (one per line)", "qualifications",
                    (prof.get("qualifications") or "").replace("|", "\n"), "textarea", wide=True)
            + "</div></div></div></form>")
    return layout("Clinic info", "Settings · clinic info", body, "/settings")


def save_settings(form):
    db.x("UPDATE clinic_settings SET clinic_name=?,doctor_name=?,phone=?,credentials=?,currency=? WHERE id=1",
         (form.get("clinic_name", ""), form.get("doctor_name", ""), form.get("phone", ""),
          form.get("credentials", ""), form.get("currency", "EGP")))
    db.x("UPDATE doctor_profile SET title=?,degrees=?,specialty=?,subspecialty=?,license=?,qualifications=? WHERE id=1",
         (form.get("title", ""), form.get("degrees", ""), form.get("specialty", ""), form.get("subspecialty", ""),
          form.get("license", ""), "\n".join(x.strip() for x in (form.get("qualifications") or "").split("\n") if x.strip())))


def settings_clinics(qs):
    rows = db.q("SELECT * FROM clinic_list ORDER BY sort_order")
    body = [[esc(r["name"]), esc(r["address"]), f'<span class="num">{esc(r["phone"])}</span>'] for r in rows]
    return layout("Clinics", "Settings · clinics",
                  card(table(["Clinic", "Address", "Phone"], body), "Clinics", str(len(rows)) + " branches"), "/settings")


def settings_doctors(qs):
    rows = db.q("SELECT * FROM doctors ORDER BY id")
    body = [[esc(r["name"]), esc(r["clinic_name"])] for r in rows]
    add = card('<div class="grid2">' + field("Name", "name", "") + field("Clinic", "clinic_name", "Al Mansurah") + "</div>"
               '<button class="btn pri" style="margin-top:14px" type="submit">Add doctor</button>', "Add a doctor")
    return layout("Doctors", "Settings · doctors",
                  '<div class="row" style="align-items:flex-start"><div class="grow">'
                  + card(table(["Doctor", "Clinic"], body), "Doctors", str(len(rows)))
                  + '</div><div class="col side330"><form method="post" action="/settings/doctors">' + add + "</form></div></div>",
                  "/settings")


def add_doctor(form):
    db.x("INSERT INTO doctors (clinic_name,name) VALUES (?,?)", (form.get("clinic_name", "Al Mansurah"), form.get("name", "")))


def settings_hours(qs):
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    hours = {r["weekday"]: r for r in db.q("SELECT * FROM clinic_hours_default")}
    rows = []
    for wd in range(7):
        h = hours.get(wd, {"is_open": 1, "open_minutes": 600, "close_minutes": 1140})
        rows.append([names[wd], pill("Open", "g") if h["is_open"] else pill("Closed"),
                     f'<span class="num">{h["open_minutes"]//60:02d}:{h["open_minutes"]%60:02d}</span>',
                     f'<span class="num">{h["close_minutes"]//60:02d}:{h["close_minutes"]%60:02d}</span>'])
    return layout("Clinic hours", "Settings · hours",
                  card(table(["Day", "Status", "Opens", "Closes"], rows), "Weekly hours",
                       "used by the patient booking page"), "/settings")


def settings_accounts(qs):
    rows = db.q("SELECT * FROM staff_users ORDER BY id")
    body = [[f'<b>{esc(r["display_name"])}</b>', esc(r["username"]), pill(r["role"].title()),
             pill("Active", "g") if r["is_active"] else pill("Inactive"),
             esc(r["language"].upper())] for r in rows]
    perms = card('<div class="tiny" style="line-height:1.9">'
                 '<b>Manager</b> everything, including accounts, prices and protocols<br>'
                 '<b>Doctor</b> patients, visits, rosheta, protocols, revenue read<br>'
                 '<b>Secretary</b> patients, bookings, arrivals and payments, no medical cards</div>',
                 "What each role sees")
    return layout("Accounts and roles", "Settings · accounts",
                  '<div class="row" style="align-items:flex-start"><div class="grow">'
                  + card(table(["Name", "Username", "Role", "Status", "Language"], body), "Staff accounts", str(len(rows)))
                  + '</div><div class="col side330">' + perms + "</div></div>", "/settings")


def settings_services(qs):
    rows = db.q("SELECT * FROM clinic_services ORDER BY id")
    cur = currency()
    body = [[esc(r["name"]), f'<span class="num">{money(r["price"], cur)}</span>',
             f'<span class="num">{r["duration_minutes"]} min</span>',
             pill("Active", "g") if r["active"] else pill("Off")] for r in rows]
    fee_card = card('<div class="tiny">Visit types per service are kept as lists, as in the app.</div>',
                    "Visit types")
    return layout("Services and prices", "Settings · services and prices",
                  '<div class="row" style="align-items:flex-start"><div class="grow">'
                  + card(table(["Service", "Price", "Duration", "Status"], body), "Services", str(len(rows)))
                  + '</div><div class="col side330">' + fee_card + "</div></div>", "/settings")


def settings_backup(qs):
    counts = {t: db.q("SELECT COUNT(*) c FROM " + t, one=True)["c"] for t in
              ["patients", "visits", "appointments", "clinic_expenses", "stock_items", "protocol_items"]}
    rows = [[esc(k.replace("_", " ").title()), f'<span class="num">{v}</span>'] for k, v in counts.items()]
    body = ('<div class="row" style="align-items:flex-start"><div class="grow">'
            + card(table(["Table", "Rows"], rows), "What the database holds")
            + "</div><div class=\"col side330\">"
            + card('<div class="tiny" style="line-height:1.8">Export writes one .db file with every record. '
                   'Import replaces everything, so export first.<br><br>'
                   'On the phone the same file opens with Settings › Backup.</div>'
                   '<a class="btn" style="width:100%;justify-content:center;margin-top:12px" href="/patients/export">'
                   + ui.ICONS["down"] + " Export database</a>", "Backup")
            + "</div></div>")
    return layout("Backup", "Settings · backup", body, "/settings")


def settings_occasions(qs):
    rows = db.q("SELECT * FROM occasions ORDER BY start_millis")
    body = [[esc(r["name"]), d(r["start_millis"]), d(r["end_millis"]),
             pill("On", "g") if r["is_enabled"] else pill("Off")] for r in rows]
    return layout("Occasions", "Settings · occasions",
                  card(table(["Occasion", "From", "To", "Banner"], body, "No occasions."), "Occasions",
                       "banners on the patient booking pages"), "/settings")


def about(qs):
    return layout("About", "Settings · about",
                  card('<div class="dl"><dt>Program</dt><dd>AuraOB web</dd>'
                       '<dt>Same program as</dt><dd>the AuraOB Android app, every page</dd>'
                       '<dt>Database</dt><dd>the app\'s own schema, so one set of records serves both</dd>'
                       '<dt>Build</dt><dd>desktop web build, 29 Dec 2026</dd></div>', "About"), "/settings")


def alerts(qs):
    low = db.q("SELECT * FROM stock_items WHERE in_qty<=min_level ORDER BY display_name")
    pending = db.q("SELECT * FROM booking_requests WHERE status='PENDING' ORDER BY preferred_day_millis")
    now = int(dt.datetime.now().timestamp() * 1000)
    a0, _ = day_bounds()
    late = db.q("""SELECT a.*, p.full_name FROM appointments a JOIN patients p ON p.id=a.patient_id
                   WHERE a.status='SCHEDULED' AND a.appointment_time_millis<? AND a.appointment_time_millis>=?""", (now, a0))
    lrows = [[esc(r["display_name"]), f'<span class="num">{r["in_qty"]}</span>', f'<span class="num">{r["min_level"]}</span>'] for r in low]
    brows = [[f'<b class="ar">{esc(r["full_name"])}</b>', esc(r["phone"]), d(r["preferred_day_millis"])] for r in pending]
    trows = [[f'<a class="ar" href="/patients/{r["patient_id"]}">{esc(r["full_name"])}</a>',
              f'<span class="tm">{t(r["appointment_time_millis"])}</span>'] for r in late]
    body = ('<div class="row" style="align-items:flex-start"><div class="grow">'
            + card(table(["Item", "On hand", "Minimum"], lrows, "Stock is fine."), "Low stock", str(len(low)) + " items")
            + '<div style="height:18px"></div>'
            + card(table(["Patient", "Phone", "Preferred day"], brows, "No pending bookings."), "Bookings waiting", str(len(pending)))
            + '</div><div class="col side330">'
            + card(table(["Patient", "Time"], trows, "Nobody is late."), "Past booking time, not arrived")
            + "</div></div>")
    return layout("Alerts", (settings().get("clinic_name") or "My Clinic") + " · alerts", body, "/alerts")


# ------------------------------------------------------------------ login
def login(qs=None, error=""):
    s = settings()
    err = ('<div style="color:#A93A3A;font-size:12.5px;margin-bottom:10px">' + esc(error) + "</div>") if error else ""
    body = ('<div class="card" style="width:400px;padding:30px 30px 26px">'
            '<div style="text-align:center;margin-bottom:18px">'
            '<div class="mark" style="margin:0 auto 12px;width:52px;height:52px;background:var(--burgundy);color:var(--gold)">A</div>'
            '<div style="font-size:18px;font-weight:600">' + esc(s.get("clinic_name") or "My Clinic") + "</div>"
            '<div class="tiny" style="margin-top:4px">' + esc(s.get("doctor_name") or "") + "</div></div>"
            + err +
            '<form method="post" action="/login"><div style="display:flex;flex-direction:column;gap:12px">'
            + field("Username", "username", "")
            + field("Password", "password", "", "password")
            + '<button class="btn pri" style="width:100%;justify-content:center;height:42px" type="submit">Sign in</button>'
            "</div></form>"
            '<div class="tiny" style="text-align:center;margin-top:16px">Staff sign in. Patients use the booking page.</div>'
            "</div>")
    return ui.bare_layout("Sign in", body)


# ------------------------------------------------------------------ patient side (Arabic, RTL)
def patient_home(qs=None, account=None):
    now = int(dt.datetime.now().timestamp() * 1000)
    acc = account or {}
    pat = db.q("SELECT * FROM patients WHERE phone=?", (acc.get("phone") or "",), one=True)
    if pat:
        nxt = db.q("""SELECT a.*, p.full_name FROM appointments a JOIN patients p ON p.id=a.patient_id
                      WHERE a.appointment_time_millis>=? AND a.status='SCHEDULED' AND a.patient_id=?
                      ORDER BY a.appointment_time_millis LIMIT 1""", (now, pat["id"]), one=True)
    else:
        nxt = db.q("""SELECT a.*, p.full_name FROM appointments a JOIN patients p ON p.id=a.patient_id
                      WHERE a.appointment_time_millis>=? AND a.status='SCHEDULED'
                      ORDER BY a.appointment_time_millis LIMIT 1""", (now,), one=True)
    notifs = db.q("SELECT * FROM patient_notifications ORDER BY created_at_millis DESC LIMIT 3")
    when = ('<span dir="ltr" style="unicode-bidi:isolate">'
            + dt.datetime.fromtimestamp(nxt["appointment_time_millis"] / 1000).strftime("%d %b %Y · %H:%M")
            + "</span>") if nxt else "لا يوجد موعد قادم"
    booking_card = card('<div style="font-size:15px">موعدك القادم'
                        '<div style="font-size:20px;font-weight:700;margin-top:8px">' + when + "</div></div>", "مواعيدي")
    actions = card('<div class="qa" style="grid-template-columns:1fr">'
                   '<a href="/patient/booking">احجزي الآن</a>'
                   '<a href="/patient/account">بياناتي</a></div>', "خدمات")
    rows = [[esc(n["title"]), '<span class="tiny" dir="ltr">' + d(n["created_at_millis"]) + "</span>"] for n in notifs]
    body = ('<div class="row" style="align-items:flex-start"><div class="grow">' + booking_card + "</div>"
            '<div class="col side330">' + actions
            + card(table(["إشعار", "التاريخ"], rows, "لا توجد إشعارات."), "الإشعارات") + "</div></div>")
    return ui.patient_layout("عيادتي", body, "/patient/home", settings())


def patient_booking(qs=None, error=""):
    """The patient's booking page: service, day, time, then name and phone.

    The chips are real radio buttons, so the page works with no JavaScript and
    the chosen day and time reach the server with the form.
    """
    today = dt.datetime.now()
    ar_days = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    ar_months = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس",
                 "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    services = [("PREGNANCY_FOLLOWUP", "متابعة حمل"), ("OBGYN", "نساء وتوليد"),
                ("OVULATION", "متابعة تبويض"), ("INJECTION", "حقن")]
    svc = "".join('<label class="chip"><input type="radio" name="service" value="' + v + '"' +
                  (" checked" if i == 0 else "") + ' hidden><span>' + esc(l) + "</span></label>"
                  for i, (v, l) in enumerate(services))
    days = []
    for i in range(7):
        dd = today + dt.timedelta(days=i)
        val = dd.strftime("%Y-%m-%d")
        label = ar_days[dd.weekday()] + " " + str(dd.day) + " " + ar_months[dd.month - 1]
        days.append('<label class="chip"><input type="radio" name="day" value="' + val + '"' +
                    (" checked" if i == 0 else "") + ' hidden><span>' + label + "</span></label>")
    slots = "".join('<label class="chip"><input type="radio" name="time" value="' + f"{h:02d}:00" + '"' +
                    (" checked" if h == 10 else "") + ' hidden><span>' + f"{h:02d}:00" + "</span></label>"
                    for h in [10, 11, 12, 17, 18, 19])
    err = ('<div style="color:#A93A3A;font-size:13px;margin-bottom:12px">' + esc(error) + "</div>") if error else ""
    body = ('<form method="post" action="/patient/booking"><div class="card pad">'
            + err +
            '<div style="font-size:15px;font-weight:600;margin-bottom:10px">اختر الخدمة</div>'
            '<div class="chips">' + svc + "</div>"
            '<div style="font-size:15px;font-weight:600;margin:18px 0 10px">المواعيد المتاحة</div>'
            '<div class="chips">' + "".join(days) + "</div>"
            '<div class="chips" style="margin-top:12px">' + slots + "</div>"
            '<div class="grid2" style="margin-top:20px">'
            + field("الاسم بالكامل", "full_name", "")
            + field("رقم الموبايل", "phone", "")
            + "</div>"
            '<div style="margin-top:18px"><button class="btn pri" type="submit">تأكيد الحجز</button></div>'
            "</div></form>")
    return ui.patient_layout("حجز موعد", body, "/patient/booking", settings())


def patient_booking_save(form):
    """Store the request the patient just sent, and return its reference."""
    import datetime as _dt
    name = (form.get("full_name") or "").strip()
    phone = (form.get("phone") or "").strip()
    if not name or not phone:
        return None, "من فضلك اكتب الاسم ورقم الموبايل."
    if not phone.replace(" ", "").isdigit() or len(phone.replace(" ", "")) < 8:
        return None, "رقم الموبايل مش صحيح. اكتب الأرقام بس."
    day = form.get("day") or _dt.date.today().strftime("%Y-%m-%d")
    hhmm = form.get("time") or "10:00"
    try:
        when = _dt.datetime.strptime(day + " " + hhmm, "%Y-%m-%d %H:%M")
    except ValueError:
        when = _dt.datetime.now().replace(minute=0, second=0, microsecond=0)
    ms = int(when.timestamp() * 1000)
    now_ms = int(_dt.datetime.now().timestamp() * 1000)
    db.x("""INSERT INTO booking_requests (full_name,phone,age,service_type,clinic_name,
            preferred_day_millis,period,requested_time_millis,note,status,patient_id,appointment_id,
            created_at_millis) VALUES (?,?,0,?,?,?,'ANY',?,'','PENDING',0,0,?)""",
         (name, phone, form.get("service") or "PREGNANCY_FOLLOWUP",
          (settings().get("clinic_name") or ""), ms, ms, now_ms))
    row = db.q("SELECT id FROM booking_requests ORDER BY id DESC LIMIT 1", one=True)
    return row["id"], ""


def patient_booking_done(ref, form):
    import datetime as _dt
    day = form.get("day") or ""
    hhmm = form.get("time") or ""
    when = day
    try:
        when = _dt.datetime.strptime(day + " " + hhmm, "%Y-%m-%d %H:%M").strftime("%d/%m/%Y · %H:%M")
    except ValueError:
        pass
    names = {"PREGNANCY_FOLLOWUP": "متابعة حمل", "OBGYN": "نساء وتوليد",
             "OVULATION": "متابعة تبويض", "INJECTION": "حقن"}
    rows = [["رقم الحجز", '<span dir="ltr">BR-' + str(ref) + "</span>"],
            ["الخدمة", names.get(form.get("service"), "متابعة حمل")],
            ["الميعاد المطلوب", '<span dir="ltr">' + esc(when) + "</span>"],
            ["الاسم", esc((form.get("full_name") or "").strip())],
            ["رقم الموبايل", '<span dir="ltr">' + esc((form.get("phone") or "").strip()) + "</span>"]]
    body = ('<div class="card pad" style="text-align:center">'
            '<div style="font-size:18px;font-weight:700;margin-bottom:6px">تم إرسال طلب الحجز</div>'
            '<div class="muted" style="font-size:13px">العيادة هتأكد الميعاد وتوصلك رسالة. '
            "خد رقم الحجز ده معاك.</div></div>"
            + card("".join('<div style="display:flex;justify-content:space-between;gap:14px;'
                           'padding:12px 20px;border-bottom:1px solid var(--line)">'
                           '<span class="muted" style="font-size:12.5px">' + r[0] + "</span>"
                           '<span style="font-size:13.5px;font-weight:600">' + r[1] + "</span></div>"
                           for r in rows), "تفاصيل الحجز")
            + '<div class="row"><div class="grow"></div><div class="col side330">'
            '<a class="btn pri" href="/patient/booking">حجز تاني</a>'
            '<a class="btn" href="/patient/home">الرئيسية</a></div></div>')
    return ui.patient_layout("تم الحجز", body, "/patient/booking", settings())


def patient_login(error=""):
    err = ('<div style="color:#A93A3A;font-size:13px;margin-bottom:12px">' + esc(error) + "</div>") if error else ""
    body = ('<div class="card" style="width:380px;padding:28px 26px 24px" dir="rtl">'
            '<div style="text-align:center;margin-bottom:16px">'
            '<div class="mark" style="margin:0 auto 12px;width:52px;height:52px;background:var(--burgundy);color:var(--gold)">A</div>'
            '<div style="font-size:14px;color:var(--muted)">عيادة الأستاذ الدكتور</div>'
            '<div style="font-size:16px;font-weight:700;margin-top:2px">محمود محمد أبوالعطا</div></div>'
            + err +
            '<form method="post" action="/patient/login">'
            '<div style="display:flex;flex-direction:column;gap:12px">'
            + field("رقم الموبايل", "phone", "")
            + field("كلمة المرور", "password", "", "password")
            + '<button class="btn pri" style="width:100%;justify-content:center;height:42px" type="submit">دخول</button>'
            "</div></form>"
            '<div class="tiny" style="text-align:center;margin-top:14px">'
            'مفيش حساب؟ <a href="/patient/booking" style="color:var(--burgundy);font-weight:600">احجزي بدون حساب</a></div>'
            "</div>")
    return ui.bare_layout("دخول المرضى", body, "rtl")


def patient_account(qs=None, account=None):
    """The signed-in patient's own details. Read only for now."""
    acc = account or {}
    phone = acc.get("phone") or ""
    pat = db.q("SELECT * FROM patients WHERE phone=?", (phone,), one=True) if phone else None
    rows = [["الاسم", esc(acc.get("full_name") or (pat or {}).get("full_name") or "")],
            ["رقم الموبايل", '<span dir="ltr">' + esc(phone) + "</span>"]]
    if pat:
        rows += [["رقم الملف", '<span dir="ltr">' + esc(str(pat["file_number"])) + "</span>"],
                 ["السن", esc(str(pat["age"] or ""))],
                 ["فصيلة الدم", esc(pat["blood_type"] or "")],
                 ["العنوان", esc(pat["address"] or "")]]
    body = ('<div class="card"><div class="chead"><h2>بياناتي</h2>'
            '<div class="right"><a class="btn sm" href="/patient/logout">خروج</a></div></div>'
            + "".join('<div style="display:flex;justify-content:space-between;gap:14px;padding:12px 20px;'
                      'border-bottom:1px solid var(--line)"><span class="muted" style="font-size:12.5px">'
                      + r[0] + '</span><span style="font-size:13.5px;font-weight:600">' + r[1] + "</span></div>"
                      for r in rows)
            + '<div class="pad muted" style="font-size:12px">لو فيه بيانات غلط، قوليها في العيادة '
              "وهي تتعدل من ملفك.</div></div>")
    return ui.patient_layout("بياناتي", body, "/patient/account", settings())


def forbidden(user):
    who = (user or {}).get("display_name") or "this account"
    role = (user or {}).get("role") or "STAFF"
    body = ('<div class="card pad" style="max-width:520px">'
            '<div style="font-size:16px;font-weight:600;margin-bottom:6px">This page is not open to you</div>'
            '<div class="muted" style="font-size:13px;line-height:1.6">'
            + esc(who) + " is signed in as " + esc(role) + ". Medical pages (visits, protocols, drugs, "
            "stock, services, reports and the staff accounts) belong to the doctor. "
            "If you need one of them, ask him to change the role on this account.</div>"
            '<div style="margin-top:16px"><a class="btn" href="/">Back to the dashboard</a></div></div>')
    return ui.layout("Not available", "Permissions", body, "/")


def set_password(user, error=""):
    """First sign-in: a staff account must choose its own password."""
    err = ('<div style="color:#A93A3A;font-size:12.5px;margin-bottom:10px">' + esc(error) + "</div>") if error else ""
    who = (user or {}).get("display_name") or ""
    body = ('<div class="card" style="width:430px;padding:28px 28px 24px">'
            '<div style="font-size:17px;font-weight:600;margin-bottom:4px">Choose your password</div>'
            '<div class="tiny" style="margin-bottom:16px">' + esc(who) +
            ", the program stays locked until you set a password of your own.</div>"
            + err +
            '<form method="post" action="/set-password"><div style="display:flex;flex-direction:column;gap:12px">'
            + field("New password", "password", "", "password")
            + field("Repeat it", "password2", "", "password")
            + '<button class="btn pri" style="width:100%;justify-content:center;height:42px" type="submit">Save and continue</button>'
            "</div></form>"
            '<div class="tiny" style="margin-top:14px">At least 8 characters. Nothing else in the program opens before this is done.</div>'
            "</div>")
    return ui.bare_layout("Set a password", body)
