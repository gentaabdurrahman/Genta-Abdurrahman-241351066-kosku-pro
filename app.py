import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("SECRET_KEY environment variable is not set!")

DB_PATH = os.environ.get("DATABASE_PATH", "data/kos.db")


def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('ADMIN', 'USER'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS kamar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomor_kamar TEXT UNIQUE NOT NULL,
            tipe TEXT NOT NULL,
            harga INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Tersedia' CHECK(status IN ('Tersedia', 'Terisi')),
            fasilitas TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS penghuni (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            no_hp TEXT NOT NULL,
            kamar_id INTEGER UNIQUE,
            tanggal_masuk TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Aktif' CHECK(status IN ('Aktif', 'Keluar')),
            FOREIGN KEY (kamar_id) REFERENCES kamar(id) ON DELETE SET NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pembayaran (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            penghuni_id INTEGER NOT NULL,
            bulan TEXT NOT NULL,
            jumlah INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Lunas' CHECK(status IN ('Lunas', 'Belum Lunas')),
            tanggal_bayar TEXT,
            keterangan TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (penghuni_id) REFERENCES penghuni(id) ON DELETE CASCADE
        )
    """)

    admin_user = os.environ.get("ADMIN_USERNAME")
    admin_pass = os.environ.get("ADMIN_PASSWORD")
    if admin_user and admin_pass:
        cursor.execute("SELECT id FROM users WHERE username = ?", (admin_user,))
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (admin_user, generate_password_hash(admin_pass), "ADMIN"),
            )

    regular_user = os.environ.get("USER_USERNAME")
    regular_pass = os.environ.get("USER_PASSWORD")
    if regular_user and regular_pass:
        cursor.execute("SELECT id FROM users WHERE username = ?", (regular_user,))
        if not cursor.fetchone():
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (regular_user, generate_password_hash(regular_pass), "USER"),
            )

    cursor.execute("SELECT COUNT(*) as total FROM kamar")
    if cursor.fetchone()["total"] == 0:
        sample_kamar = [
            ("K-01", "AC + Kamar Mandi Dalam", 1500000, "Terisi", "AC, Kasur Queen, Lemari, WiFi, KMD"),
            ("K-02", "AC + Kamar Mandi Dalam", 1500000, "Tersedia", "AC, Kasur Queen, Lemari, WiFi, KMD"),
            ("K-03", "Non-AC + KMD", 950000, "Terisi", "Kipas, Kasur Single, Lemari, WiFi, KMD"),
            ("K-04", "Non-AC + KM Luar", 700000, "Tersedia", "Kipas, Kasur, Meja Belajar, WiFi"),
        ]
        cursor.executemany(
            "INSERT INTO kamar (nomor_kamar, tipe, harga, status, fasilitas) VALUES (?, ?, ?, ?, ?)",
            sample_kamar,
        )
        k1 = cursor.execute("SELECT id FROM kamar WHERE nomor_kamar = 'K-01'").fetchone()["id"]
        k3 = cursor.execute("SELECT id FROM kamar WHERE nomor_kamar = 'K-03'").fetchone()["id"]
        cursor.execute(
            "INSERT INTO penghuni (nama, no_hp, kamar_id, tanggal_masuk, status) VALUES (?, ?, ?, ?, 'Aktif')",
            ("Budi Santoso", "081234567890", k1, "2026-09-01"),
        )
        cursor.execute(
            "INSERT INTO penghuni (nama, no_hp, kamar_id, tanggal_masuk, status) VALUES (?, ?, ?, ?, 'Aktif')",
            ("Rina Wijaya", "085678901234", k3, "2026-10-15"),
        )
        p1 = cursor.execute("SELECT id FROM penghuni WHERE nama = 'Budi Santoso'").fetchone()["id"]
        cursor.execute(
            "INSERT INTO pembayaran (penghuni_id, bulan, jumlah, status, tanggal_bayar, keterangan) VALUES (?, ?, ?, ?, ?, ?)",
            (p1, "Desember 2026", 1500000, "Lunas", "2026-12-02", "Transfer Bank"),
        )

    conn.commit()
    conn.close()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def role_required(required_role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if session.get("role") != required_role:
                return render_template("denied.html"), 403
            return f(*args, **kwargs)
        return decorated
    return decorator


@app.route("/", methods=["GET"])
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash(f"Selamat datang kembali, {user['username']} ({user['role']}).", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Username atau password salah!", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah keluar dari sistem dengan aman.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    kamar_list = conn.execute("SELECT * FROM kamar ORDER BY nomor_kamar ASC").fetchall()
    penghuni_list = conn.execute("""
        SELECT p.*, k.nomor_kamar, k.harga
        FROM penghuni p
        LEFT JOIN kamar k ON p.kamar_id = k.id
        ORDER BY p.id DESC
    """).fetchall()
    pembayaran_list = conn.execute("""
        SELECT b.*, p.nama as nama_penghuni, k.nomor_kamar
        FROM pembayaran b
        JOIN penghuni p ON b.penghuni_id = p.id
        LEFT JOIN kamar k ON p.kamar_id = k.id
        ORDER BY b.created_at DESC
        LIMIT 10
    """).fetchall()

    total_kamar = len(kamar_list)
    kamar_tersedia = sum(1 for k in kamar_list if k["status"] == "Tersedia")
    total_penghuni = sum(1 for p in penghuni_list if p["status"] == "Aktif")
    total_pemasukan = conn.execute(
        "SELECT COALESCE(SUM(jumlah), 0) as total FROM pembayaran WHERE status = 'Lunas'"
    ).fetchone()["total"]
    conn.close()

    return render_template(
        "dashboard.html",
        kamar_list=kamar_list,
        penghuni_list=penghuni_list,
        pembayaran_list=pembayaran_list,
        total_kamar=total_kamar,
        kamar_tersedia=kamar_tersedia,
        total_penghuni=total_penghuni,
        total_pemasukan=total_pemasukan,
    )


@app.route("/admin")
@login_required
@role_required("ADMIN")
def admin_panel():
    conn = get_db()
    kamar_list = conn.execute("SELECT * FROM kamar ORDER BY nomor_kamar ASC").fetchall()
    kamar_kosong = conn.execute("SELECT * FROM kamar WHERE status = 'Tersedia' ORDER BY nomor_kamar ASC").fetchall()
    penghuni_list = conn.execute("""
        SELECT p.*, k.nomor_kamar, k.harga
        FROM penghuni p
        LEFT JOIN kamar k ON p.kamar_id = k.id
        ORDER BY p.id DESC
    """).fetchall()
    pembayaran_list = conn.execute("""
        SELECT b.*, p.nama as nama_penghuni, k.nomor_kamar
        FROM pembayaran b
        JOIN penghuni p ON b.penghuni_id = p.id
        LEFT JOIN kamar k ON p.kamar_id = k.id
        ORDER BY b.created_at DESC
    """).fetchall()
    conn.close()
    return render_template(
        "admin.html",
        kamar_list=kamar_list,
        kamar_kosong=kamar_kosong,
        penghuni_list=penghuni_list,
        pembayaran_list=pembayaran_list,
    )


@app.route("/admin/kamar/tambah", methods=["POST"])
@login_required
@role_required("ADMIN")
def tambah_kamar():
    nomor_kamar = request.form.get("nomor_kamar", "").strip().upper()
    tipe = request.form.get("tipe", "").strip()
    fasilitas = request.form.get("fasilitas", "").strip()
    try:
        harga = int(request.form.get("harga", 0))
    except ValueError:
        harga = -1

    if not nomor_kamar or not tipe or harga < 0:
        flash("Data kamar tidak valid.", "danger")
        return redirect(url_for("admin_panel"))

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO kamar (nomor_kamar, tipe, harga, status, fasilitas) VALUES (?, ?, ?, 'Tersedia', ?)",
            (nomor_kamar, tipe, harga, fasilitas),
        )
        conn.commit()
        flash(f"Kamar {nomor_kamar} berhasil ditambahkan.", "success")
    except sqlite3.IntegrityError:
        flash(f"Nomor kamar {nomor_kamar} sudah ada!", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_panel"))


@app.route("/admin/kamar/edit/<int:kamar_id>", methods=["GET", "POST"])
@login_required
@role_required("ADMIN")
def edit_kamar(kamar_id):
    conn = get_db()
    kamar = conn.execute("SELECT * FROM kamar WHERE id = ?", (kamar_id,)).fetchone()
    if not kamar:
        conn.close()
        flash("Kamar tidak ditemukan.", "danger")
        return redirect(url_for("admin_panel"))

    if request.method == "POST":
        nomor_kamar = request.form.get("nomor_kamar", "").strip().upper()
        tipe = request.form.get("tipe", "").strip()
        status = request.form.get("status", "Tersedia")
        fasilitas = request.form.get("fasilitas", "").strip()
        try:
            harga = int(request.form.get("harga", 0))
        except ValueError:
            harga = -1

        if not nomor_kamar or not tipe or harga < 0 or status not in ("Tersedia", "Terisi"):
            conn.close()
            flash("Data kamar tidak valid.", "danger")
            return redirect(url_for("edit_kamar", kamar_id=kamar_id))

        try:
            conn.execute(
                """
                UPDATE kamar
                SET nomor_kamar = ?, tipe = ?, harga = ?, status = ?, fasilitas = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (nomor_kamar, tipe, harga, status, fasilitas, kamar_id),
            )
            conn.commit()
            flash(f"Data kamar {nomor_kamar} berhasil diperbarui.", "success")
            return redirect(url_for("admin_panel"))
        except sqlite3.IntegrityError:
            flash(f"Nomor kamar {nomor_kamar} sudah digunakan!", "danger")
        finally:
            conn.close()

    conn.close()
    return render_template("edit_kamar.html", kamar=kamar)


@app.route("/admin/kamar/hapus/<int:kamar_id>", methods=["POST"])
@login_required
@role_required("ADMIN")
def hapus_kamar(kamar_id):
    conn = get_db()
    conn.execute("DELETE FROM kamar WHERE id = ?", (kamar_id,))
    conn.commit()
    conn.close()
    flash("Kamar berhasil dihapus.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/penghuni/tambah", methods=["POST"])
@login_required
@role_required("ADMIN")
def tambah_penghuni():
    nama = request.form.get("nama", "").strip()
    no_hp = request.form.get("no_hp", "").strip()
    tanggal_masuk = request.form.get("tanggal_masuk", "").strip()
    try:
        kamar_id = int(request.form.get("kamar_id", 0))
    except ValueError:
        kamar_id = 0

    if not nama or not no_hp or not tanggal_masuk or kamar_id <= 0:
        flash("Semua data penghuni wajib diisi.", "danger")
        return redirect(url_for("admin_panel"))

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO penghuni (nama, no_hp, kamar_id, tanggal_masuk, status) VALUES (?, ?, ?, ?, 'Aktif')",
            (nama, no_hp, kamar_id, tanggal_masuk),
        )
        conn.execute("UPDATE kamar SET status = 'Terisi' WHERE id = ?", (kamar_id,))
        conn.commit()
        flash(f"Penghuni {nama} berhasil didaftarkan.", "success")
    except sqlite3.IntegrityError:
        flash("Kamar tersebut sudah ditempati penghuni lain!", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_panel"))


@app.route("/admin/penghuni/hapus/<int:penghuni_id>", methods=["POST"])
@login_required
@role_required("ADMIN")
def hapus_penghuni(penghuni_id):
    conn = get_db()
    p = conn.execute("SELECT kamar_id FROM penghuni WHERE id = ?", (penghuni_id,)).fetchone()
    if p and p["kamar_id"]:
        conn.execute("UPDATE kamar SET status = 'Tersedia' WHERE id = ?", (p["kamar_id"],))
    conn.execute("DELETE FROM penghuni WHERE id = ?", (penghuni_id,))
    conn.commit()
    conn.close()
    flash("Data penghuni dihapus dan kamar kembali Tersedia.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/pembayaran/tambah", methods=["POST"])
@login_required
@role_required("ADMIN")
def tambah_pembayaran():
    try:
        penghuni_id = int(request.form.get("penghuni_id", 0))
        jumlah = int(request.form.get("jumlah", 0))
    except ValueError:
        flash("Input pembayaran tidak valid.", "danger")
        return redirect(url_for("admin_panel"))

    bulan = request.form.get("bulan", "").strip()
    status = request.form.get("status", "Lunas")
    tanggal_bayar = request.form.get("tanggal_bayar", "").strip()
    keterangan = request.form.get("keterangan", "").strip()

    if not bulan or jumlah <= 0 or status not in ("Lunas", "Belum Lunas"):
        flash("Data pembayaran tidak valid.", "danger")
        return redirect(url_for("admin_panel"))

    conn = get_db()
    conn.execute(
        """
        INSERT INTO pembayaran (penghuni_id, bulan, jumlah, status, tanggal_bayar, keterangan)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (penghuni_id, bulan, jumlah, status, tanggal_bayar, keterangan),
    )
    conn.commit()
    conn.close()
    flash(f"Pembayaran bulan {bulan} berhasil dicatat.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/pembayaran/status/<int:bayar_id>", methods=["POST"])
@login_required
@role_required("ADMIN")
def update_status_pembayaran(bayar_id):
    status_baru = request.form.get("status", "Lunas")
    if status_baru not in ("Lunas", "Belum Lunas"):
        flash("Status tidak valid.", "danger")
        return redirect(url_for("admin_panel"))
    conn = get_db()
    conn.execute("UPDATE pembayaran SET status = ? WHERE id = ?", (status_baru, bayar_id))
    conn.commit()
    conn.close()
    flash("Status pembayaran diperbarui.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/pembayaran/hapus/<int:bayar_id>", methods=["POST"])
@login_required
@role_required("ADMIN")
def hapus_pembayaran(bayar_id):
    conn = get_db()
    conn.execute("DELETE FROM pembayaran WHERE id = ?", (bayar_id,))
    conn.commit()
    conn.close()
    flash("Data pembayaran dihapus.", "success")
    return redirect(url_for("admin_panel"))


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
