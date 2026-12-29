"""AuraOB web server. Python standard library only, so it runs anywhere."""
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import auth  # noqa: E402
import db as _db  # noqa: E402
import pages  # noqa: E402

PORT = int(os.environ.get("PORT", "8770"))
URL = "http://127.0.0.1:" + str(PORT)
STATIC = os.path.join(_db.res_dir(), "static")

ROUTES = {
    "/": pages.dashboard,
    "/patients": lambda qs: pages.patients_list(qs),
    "/patients/new": lambda qs: pages.patient_new(qs),
    "/visits": lambda qs: pages.visits_list(qs),
    "/visits/new": lambda qs: pages.visit_form(qs),
    "/appointments": lambda qs: pages.appointments(qs),
    "/bookings": lambda qs: pages.bookings(qs),
    "/revenue": lambda qs: pages.revenue(qs),
    "/revenue/new": lambda qs: pages.revenue_new(qs),
    "/stock": lambda qs: pages.stock(qs),
    "/protocols": lambda qs: pages.protocols(qs),
    "/protocols/print": lambda qs: pages.protocols_print(qs),
    "/services": lambda qs: pages.services(qs),
    "/drugs": lambda qs: pages.drugs(qs),
    "/reports": lambda qs: pages.reports(qs),
    "/settings": lambda qs: pages.settings_home(qs),
    "/settings/clinic": lambda qs: pages.settings_clinic(qs),
    "/settings/clinics": lambda qs: pages.settings_clinics(qs),
    "/settings/doctors": lambda qs: pages.settings_doctors(qs),
    "/settings/hours": lambda qs: pages.settings_hours(qs),
    "/settings/accounts": lambda qs: pages.settings_accounts(qs),
    "/settings/services": lambda qs: pages.settings_services(qs),
    "/settings/backup": lambda qs: pages.settings_backup(qs),
    "/settings/occasions": lambda qs: pages.settings_occasions(qs),
    "/about": lambda qs: pages.about(qs),
    "/alerts": lambda qs: pages.alerts(qs),
    "/login": lambda qs: pages.login(qs),
    "/patient/login": lambda qs: pages.patient_login(),
    "/patient/home": lambda qs: pages.patient_home(qs),
    "/patient/booking": lambda qs: pages.patient_booking(qs),
    "/patient/account": lambda qs: pages.patient_account(qs),
}

OPEN_PATHS = ("/login", "/logout", "/favicon.ico", "/set-password")
OPEN_PATIENT_PATHS = ("/patient/login", "/patient/booking")

# What each role may open. A page missing from a role's list is refused, which
# keeps the secretary out of the medical pages the doctor set on 19 December.
MANAGER_PAGES = None  # the manager may open every page
SECRETARY_PAGES = {"/", "/patients", "/patients/new", "/patients/export", "/appointments",
                   "/bookings", "/revenue", "/revenue/new", "/settings", "/settings/clinic",
                   "/settings/backup", "/settings/occasions", "/about", "/alerts"}
ROLE_PAGES = {"MANAGER": MANAGER_PAGES, "SECRETARY": SECRETARY_PAGES}

GET_WITH_QS = ("/patients", "/visits", "/visits/new", "/appointments", "/bookings", "/revenue",
               "/stock", "/protocols", "/protocols/print", "/services", "/drugs", "/reports",
               "/settings", "/settings/clinic", "/settings/clinics", "/settings/doctors",
               "/settings/hours", "/settings/accounts", "/settings/services", "/settings/backup",
               "/settings/occasions", "/about", "/alerts", "/login",
               "/patient/home", "/patient/booking", "/patient/account")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, body, status=200, ctype="text/html; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _token(self):
        raw = self.headers.get("Cookie") or ""
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "auraob_session":
                return v
        return ""

    def _pcookie(self):
        raw = self.headers.get("Cookie") or ""
        for part in raw.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "auraob_patient":
                return v
        return ""

    def _patient(self):
        pid = auth.session_ref(self._pcookie(), "patient")
        if not pid:
            return None
        import db
        return db.q("SELECT * FROM patient_accounts WHERE id=? AND is_active=1", (pid,), one=True)

    def _redirect_with_cookie(self, to, token, clear=False, name="auraob_session"):
        self.send_response(303)
        self.send_header("Location", to)
        cookie = (name + "=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax") if clear else \
                 (name + "=" + token + "; Path=/; HttpOnly; SameSite=Lax")
        self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _redirect(self, to):
        self.send_response(303)
        self.send_header("Location", to)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n).decode("utf-8")
        form = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
        if path == "/appointments/status":
            db = __import__("db")
            db.x("UPDATE appointments SET status=? WHERE id=?", (form.get("status", "SCHEDULED"), int(form.get("id") or 0)))
            return self._redirect(f"/appointments?date={form.get('date','')}")
        if path == "/bookings/status":
            db = __import__("db")
            db.x("UPDATE booking_requests SET status=?, handled_at_millis=? WHERE id=?",
                 (form.get("status", "PENDING"), int(__import__("datetime").datetime.now().timestamp() * 1000),
                  int(form.get("id") or 0)))
            return self._redirect("/bookings?tab=all")
        if path == "/revenue/new":
            pages.save_payment(form)
            return self._redirect("/revenue?p=today")
        if path == "/settings/clinic":
            pages.save_settings(form)
            return self._redirect("/settings/clinic")
        if path == "/settings/doctors":
            pages.add_doctor(form)
            return self._redirect("/settings/doctors")
        if path == "/login":
            import db, datetime as _dt
            u = db.q("SELECT * FROM staff_users WHERE username=? AND is_active=1",
                     ((form.get("username") or "").strip().lower(),), one=True)
            if u and auth.verify_password(form.get("password") or "", u["password_hash"], u["password_salt"]):
                db.x("UPDATE staff_users SET last_login_millis=? WHERE id=?",
                     (int(_dt.datetime.now().timestamp() * 1000), u["id"]))
                token = auth.new_session(u["id"])
                return self._redirect_with_cookie("/", token)
            return self._send(pages.login({}, "Wrong username or password"), 200)
        if path == "/patient/booking":
            ref, err = pages.patient_booking_save(form)
            if ref is None:
                return self._send(pages.patient_booking({}, err), 200)
            return self._send(pages.patient_booking_done(ref, form), 200)
        if path == "/set-password":
            import db
            uid = auth.session_ref(self._token(), "staff")
            user = db.q("SELECT * FROM staff_users WHERE id=?", (uid,), one=True) if uid else None
            if not user:
                return self._redirect("/login")
            pw = form.get("password") or ""
            if len(pw) < 8:
                return self._send(pages.set_password(user, "The password needs at least 8 characters."), 200)
            if pw != (form.get("password2") or ""):
                return self._send(pages.set_password(user, "The two passwords are not the same."), 200)
            if pw.strip().lower() == "auraob":
                return self._send(pages.set_password(user, "That is the demo password. Choose a different one."), 200)
            h, salt = auth.hash_password(pw)
            db.x("UPDATE staff_users SET password_hash=?, password_salt=?, must_change_password=0 WHERE id=?",
                 (h, salt, uid))
            return self._redirect("/")
        if path == "/patient/login":
            import db, datetime as _dt
            phone = (form.get("phone") or "").strip().replace(" ", "")
            acc = db.q("SELECT * FROM patient_accounts WHERE phone=? AND is_active=1", (phone,), one=True)
            if acc and auth.verify_password(form.get("password") or "", acc["password_hash"], acc["password_salt"]):
                db.x("UPDATE patient_accounts SET last_login_millis=? WHERE id=?",
                     (int(_dt.datetime.now().timestamp() * 1000), acc["id"]))
                return self._redirect_with_cookie("/patient/home", auth.new_session(acc["id"], "patient"),
                                                  name="auraob_patient")
            return self._send(pages.patient_login("رقم الموبايل أو كلمة المرور مش صح."), 200)
        if path == "/patient/logout":
            auth.drop_session(self._pcookie())
            return self._redirect_with_cookie("/patient/login", "", clear=True, name="auraob_patient")
        if path == "/logout":
            auth.drop_session(self._token())
            return self._redirect_with_cookie("/login", "", clear=True)
        if path == "/drugs/new":
            pages.add_drug(form)
            return self._redirect("/drugs")
        if path == "/stock/move":
            pages.stock_move(form)
            return self._redirect("/stock")
        if path == "/visits/save":
            vid = pages.save_visit(form)
            return self._redirect(f"/visits/{vid}/rosheta" if form.get("and_print") else f"/patients/{form.get('patient_id')}?tab=visits")
        if path == "/patients/new":
            pid = pages.create_patient(form)
            return self._redirect(f"/patients/{pid}" if pid else "/patients/new")
        if path.startswith("/patients/"):
            pid = int(path.split("/")[2])
            pages.update_patient(pid, form)
            return self._redirect(f"/patients/{pid}?tab=details")
        return self._send("bad request", 400, "text/plain")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if (path == "/patient" or path.startswith("/patient/")) and path not in OPEN_PATIENT_PATHS:
            acc = self._patient()
            if not acc:
                return self._redirect("/patient/login")
            auth.set_current(None)
            auth.set_patient(acc)
        elif not (path.startswith("/static/") or path in OPEN_PATHS or path == "/patient"
                  or path.startswith("/patient/")):
            uid = auth.session_user(self._token())
            if not uid:
                return self._redirect("/login")
            import db
            user = db.q("SELECT * FROM staff_users WHERE id=? AND is_active=1", (uid,), one=True)
            if not user:
                return self._redirect("/login")
            auth.set_current(user)
            if user["must_change_password"] and path != "/set-password":
                return self._redirect("/set-password")
            allowed = ROLE_PAGES.get(user["role"])
            if allowed is not None and path not in allowed:
                return self._send(pages.forbidden(user), 403)
        if path.startswith("/visits/"):
            parts = path.strip("/").split("/")
            if len(parts) == 2 and parts[1].isdigit():
                return self._send(pages.visit_form({}, int(parts[1])))
            if len(parts) == 3 and parts[1].isdigit() and parts[2] == "rosheta":
                html = pages.rosheta(int(parts[1]))
                return self._send(html) if html else self._send("not found", 404, "text/plain")
        if path.startswith("/patients/") and path not in ("/patients/new", "/patients/export"):
            parts = path.strip("/").split("/")
            if len(parts) == 2 and parts[1].isdigit():
                html = pages.patient_file(int(parts[1]), qs)
                if html is None:
                    return self._send("not found", 404, "text/plain")
                return self._send(html)
        if path.startswith("/static/"):
            fp = os.path.join(STATIC, path[len("/static/"):])
            if os.path.isfile(fp):
                ext = fp.rsplit(".", 1)[-1]
                ct = {"css": "text/css", "js": "application/javascript", "png": "image/png",
                      "svg": "image/svg+xml"}.get(ext, "application/octet-stream")
                with open(fp, "rb") as fh:
                    return self._send(fh.read(), ctype=ct)
            return self._send("not found", 404, "text/plain")
        fn = ROUTES.get(path)
        if path == "/patients/export":
            import csv, io, db
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["file_number", "full_name", "phone", "age", "blood_type", "gravidity", "parity",
                        "address", "allergies", "chronic_conditions"])
            for r in db.q("SELECT * FROM patients ORDER BY file_number"):
                w.writerow([r["file_number"], r["full_name"], r["phone"], r["age"], r["blood_type"],
                            r["gravidity"], r["parity"], r["address"], r["allergies"], r["chronic_conditions"]])
            body = buf.getvalue().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", "attachment; filename=auraob-patients.csv")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if path == "/set-password":
            import db
            uid = auth.session_ref(self._token(), "staff")
            user = db.q("SELECT * FROM staff_users WHERE id=?", (uid,), one=True) if uid else None
            if not user:
                return self._redirect("/login")
            return self._send(pages.set_password(user))
        if path == "/patient/account":
            return self._send(pages.patient_account(qs, auth.current_patient()))
        if path == "/patient/home":
            return self._send(pages.patient_home(qs, auth.current_patient()))
        if fn and path in GET_WITH_QS:
            return self._send(fn(qs))
        if not fn:
            return self._send(pages.layout("Not found", path, '<div class="card pad">Page not found.</div>'),
                              404)
        try:
            return self._send(fn())
        except Exception as exc:  # keep the page readable while building
            import traceback
            traceback.print_exc()
            return self._send(f"<pre>{exc}</pre>", 500, "text/html; charset=utf-8")


def main():
    _db.ensure_database()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print("")
        print("  The program is already running, or port %d is taken." % PORT)
        print("  البرنامج شغال بالفعل، أو المنفذ محجوز.")
        print("  اقفل النافذة السوداء التانية، وبعدين شغّل الملف تاني.")
        print("")
        return
    print("")
    print("  AuraOB is running:  " + URL)
    print("  البرنامج شغال على:  " + URL)
    print("")
    print("  Keep this black window open while you work.")
    print("  سيب النافذة السوداء دي مفتوحة وانت شغال.")
    print("  Close it when you finish. / اقفلها لما تخلص.")
    print("")
    if os.environ.get("AURAOB_OPEN_BROWSER", "1") == "1":
        import threading
        import webbrowser
        threading.Timer(1.2, lambda: webbrowser.open(URL)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
