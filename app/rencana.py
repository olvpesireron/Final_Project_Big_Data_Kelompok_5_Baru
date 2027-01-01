"""Rencana pribadi. Semua kueri mengikat identitas dari sesi ke akun SQLite."""
import json
from contextlib import contextmanager

import streamlit as st

from auth import _connect, _now, _timestamp, is_logged_in
from finance_ui import decimal, rupiah, payback


OWNER = "Calon Pengusaha"
MENTOR = "Pendamping UMKM"
LENDER = "Lembaga Pembiayaan"
STATUSES = ("Dalam penilaian", "Perlu perbaikan", "Layak", "Tidak layak")


def init_plans():
    with _connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS rencana_usaha (
                id INTEGER PRIMARY KEY, pemilik INTEGER NOT NULL REFERENCES users(id),
                judul TEXT NOT NULL, isi TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Draf',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS berbagi_rencana (
                id_rencana INTEGER NOT NULL REFERENCES rencana_usaha(id),
                id_penerima INTEGER NOT NULL REFERENCES users(id),
                catatan TEXT, status TEXT, PRIMARY KEY (id_rencana, id_penerima)
            );
            CREATE INDEX IF NOT EXISTS idx_rencana_pemilik ON rencana_usaha(pemilik);
            CREATE INDEX IF NOT EXISTS idx_rencana_penerima ON berbagi_rencana(id_penerima);
        """)


@contextmanager
def _actor(*roles):
    if not is_logged_in(touch=False):
        raise PermissionError("Silakan masuk kembali.")
    with _connect() as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        user = db.execute("SELECT id, username, role FROM users WHERE username = ?",
                          (st.session_state.get('username'),)).fetchone()
        if not user or user["role"] != st.session_state.get("role") or user["role"] not in roles:
            raise PermissionError("Akses rencana ditolak.")
        yield db, user


def _audit(db, user, event):
    db.execute("INSERT INTO audit_log(username,event_type,created_at) VALUES (?,?,?)",
               (user["username"], event, _timestamp(_now())))


def save_plan(title, snapshot):
    title = title.strip()
    if not 1 <= len(title) <= 100:
        raise ValueError("Isi nama rencana antara 1 dan 100 karakter.")
    with _actor(OWNER) as (db, user):
        plan_id = db.execute("""INSERT INTO rencana_usaha(pemilik,judul,isi,created_at)
            VALUES (?,?,?,?)""", (user["id"], title, json.dumps(snapshot, allow_nan=False),
                                  _timestamp(_now()))).lastrowid
        _audit(db, user, f"plan_saved:{plan_id}")
        return plan_id


def visible_plans(plan_id=None):
    with _actor(OWNER, MENTOR, LENDER) as (db, user):
        rows = db.execute("""
            SELECT r.id, r.judul, r.status, CASE WHEN ? IS NOT NULL THEN r.isi END AS isi, u.username AS pemilik_nama FROM rencana_usaha r
            JOIN users u ON u.id=r.pemilik
            WHERE (? IS NULL OR r.id=?) AND
             ((?=? AND r.pemilik=?) OR
              (? IN (?,?) AND EXISTS (SELECT 1 FROM berbagi_rencana b
                WHERE b.id_rencana=r.id AND b.id_penerima=?)))
            ORDER BY r.id DESC
        """, (plan_id, plan_id, plan_id, user["role"], OWNER, user["id"],
              user["role"], MENTOR, LENDER, user["id"])).fetchall()
        plans = []
        for row in rows:
            item = dict(row)
            if plan_id is not None:
                item["isi"] = json.loads(item["isi"])
            item["akses"] = db.execute("""
                SELECT u.username, u.role, b.catatan, b.status
                FROM berbagi_rencana b JOIN users u ON u.id=b.id_penerima
                WHERE b.id_rencana=? AND (?=? OR b.id_penerima=?)
            """, (row["id"], user["role"], OWNER, user["id"])).fetchall()
            if user["role"] != OWNER and plan_id is not None:
                _audit(db, user, f"plan_opened:{row['id']}")
            plans.append(item)
        return plans


def recipients():
    with _actor(OWNER) as (db, _):
        return [r["username"] for r in db.execute(
            "SELECT username FROM users WHERE role IN (?,?) ORDER BY username", (MENTOR, LENDER))]


def share(plan_id, recipient, revoke=False):
    with _actor(OWNER) as (db, user):
        target = db.execute("SELECT id FROM users WHERE username=? AND role IN (?,?)",
                            (recipient, MENTOR, LENDER)).fetchone()
        if not target or not db.execute("SELECT 1 FROM rencana_usaha WHERE id=? AND pemilik=?",
                                        (plan_id, user["id"])).fetchone():
            raise PermissionError("Rencana atau penerima tidak tersedia.")
        if revoke:
            db.execute("DELETE FROM berbagi_rencana WHERE id_rencana=? AND id_penerima=?",
                       (plan_id, target["id"]))
        else:
            db.execute("INSERT OR IGNORE INTO berbagi_rencana(id_rencana,id_penerima) VALUES (?,?)",
                       (plan_id, target["id"]))
        db.execute("""UPDATE rencana_usaha SET status=CASE WHEN EXISTS (
                    SELECT 1 FROM berbagi_rencana WHERE id_rencana=?) THEN 'Dibagikan' ELSE 'Draf' END
                    WHERE id=? AND pemilik=?""", (plan_id, plan_id, user["id"]))
        _audit(db, user, f"{'plan_revoked' if revoke else 'plan_shared'}:{plan_id}:{target['id']}")


def respond(plan_id, value):
    with _actor(MENTOR, LENDER) as (db, user):
        note = user["role"] == MENTOR
        if not value.strip() or len(value) > 1000 or (not note and value not in STATUSES):
            raise ValueError("Catatan atau status tidak valid.")
        column = "catatan" if note else "status"
        changed = db.execute(f"UPDATE berbagi_rencana SET {column}=? WHERE id_rencana=? AND id_penerima=?",
                             (value.strip(), plan_id, user["id"]))
        if not changed.rowcount:
            raise PermissionError("Rencana belum dibagikan kepada Anda.")
        _audit(db, user, f"plan_{column}:{plan_id}")


def save_button(row, key, finance=None):
    if st.session_state.role != OWNER:
        return
    with st.expander("Simpan rencana usaha"):
        title = st.text_input("Nama rencana", value=f"{row['jenis_usaha']} - {row['kecamatan']}",
                              max_chars=100, key=f"title_{key}")
        if st.button("Simpan rencana", key=f"save_{key}"):
            snapshot = json.loads(row.to_json())
            if finance:
                snapshot.update(finance)
            try:
                init_plans()
                save_plan(title, snapshot)
                st.success("Tersimpan. Buka Rencana Usaha Saya untuk memilih penerima.")
            except (PermissionError, ValueError) as exc:
                st.warning(str(exc))


def render_plans():
    init_plans()
    try:
        plans = visible_plans()
        if not plans:
            st.info("Pilih kandidat di wizard lalu klik Simpan rencana usaha." if st.session_state.role == OWNER
                    else "Belum ada rencana untuk akun ini. Minta pengusaha membuka Rencana Usaha Saya lalu memilih Bagikan ke " + st.session_state.username + ".")
            return
        items = {p["id"]: p for p in plans}
        pid = st.selectbox("Pilih rencana", list(items), format_func=lambda i: f"#{i} · {items[i]['judul']} · {items[i]['pemilik_nama']}")
        current = visible_plans(pid)
        if not current:
            st.warning("Akses rencana sudah berubah. Muat kembali halaman.")
            return
        plan = current[0]
        row = plan["isi"]
        st.subheader(plan["judul"])
        st.caption(f"Pemilik: {plan['pemilik_nama']} · {row['jenis_usaha']} · {row['kecamatan']} · {row['h3_8']}")
        for col, (label, field) in zip(st.columns(3), [("Modal awal", "modal_awal"), ("Laba realistis/bulan", "laba_realistis"), ("BEP/bulan", "bep_unit")]):
            col.metric(label, rupiah(row[field]) if field != "bep_unit" else decimal(row[field]))
        st.caption("Angka simulasi saat rencana disimpan. Hasil aktual bisa berbeda.")
        if row.get("produk_awal"):
            st.write("Produk awal: " + ", ".join(row["produk_awal"]))
        for col, scenario in zip(st.columns(3), ("pesimis", "realistis", "optimis")):
            col.write(f"**{scenario.title()}**")
            col.write(rupiah(row["laba_" + scenario]) + "/bulan")
            col.caption(payback(row["balik_modal_" + scenario], row["laba_" + scenario]))
        for entry in plan["akses"]:
            st.write(entry["username"], "·", entry["catatan"] or entry["status"] or "Belum ada tanggapan")
        if st.session_state.role == OWNER:
            st.caption("Pilih akun yang boleh membaca rencana ini. Pencabutan akses juga menghapus tanggapan penerima tersebut.")
            for target in recipients():
                shared = any(r["username"] == target for r in plan["akses"])
                if st.button(("Cabut akses " if shared else "Bagikan ke ") + target, key=f"share_{pid}_{target}_{shared}"):
                    share(pid, target, revoke=shared)
                    st.rerun()
        else:
            with st.form(f"reply_{pid}"):
                if st.session_state.role == MENTOR:
                    value = st.text_area("Catatan pendamping", value=plan["akses"][0]["catatan"] or "", max_chars=1000)
                else:
                    value = st.selectbox("Status kelayakan", STATUSES, index=STATUSES.index(plan["akses"][0]["status"] or STATUSES[0]))
                if st.form_submit_button("Simpan tanggapan"):
                    respond(pid, value)
                    st.rerun()
    except (PermissionError, ValueError) as exc:
        st.warning(str(exc))
