"""Punto de venta para tienditas — versión en Python (Flask).

Proyecto de Diego Rodriguez Zamora (GitHub: egooxX).
Una tiendita de barrio cobra, lleva su inventario y ve cuánto vendió
en el día, todo desde una sola pantalla.

Qué hace:
- Nueva venta: busca productos, arma el ticket con cantidades, cobra
  en efectivo (con cambio), tarjeta o transferencia y da un folio
  (VTA-2026-001). El stock baja solo al vender.
- Inventario: lista de productos con búsqueda y alerta de stock bajo.
- Historial: ventas del día y de siempre, con resumen de hoy y los
  productos más vendidos.
- Panel de administración: alertas de stock bajo, alta/baja/cambio de
  productos y resumen de ventas.

Uso:
    python -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python seed.py       # (opcional) carga productos de ejemplo
    .venv/bin/python app.py        # abre http://127.0.0.1:5000

La contraseña del panel de administración se configura con la variable de
entorno ADMIN_PASSWORD. Por defecto es "admin123" SOLO para desarrollo:
cámbiala antes de publicar (ver README.md).
"""

import os
import secrets
import sqlite3
import time
from datetime import date

from flask import (
    Flask, g, redirect, render_template, request, session, url_for, flash,
)

from ventas import (
    METODOS_PAGO, a_decimal, calcular_cambio, calcular_total, formato_mxn,
    registrar_venta, siguiente_folio, validar_venta,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "punto-de-venta-dev")
app.config["DATABASE"] = os.path.join(app.instance_path, "punto_de_venta.db")
os.makedirs(app.instance_path, exist_ok=True)

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


# ---------------------------------------------------------------- base de datos
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    with app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf-8"))
    db.commit()


with app.app_context():
    init_db()


def ahora_ms():
    return int(time.time() * 1000)


def hoy_inicio_ms():
    inicio = date.today()
    return int(time.mktime(inicio.timetuple()) * 1000)


def hay_ejemplos(db):
    fila = db.execute(
        "SELECT COUNT(*) AS n FROM productos WHERE es_ejemplo = 1 AND activo = 1"
    ).fetchone()
    return fila["n"] > 0


# ------------------------------------------------------------------------ venta
@app.route("/", methods=["GET", "POST"])
def venta():
    db = get_db()
    busqueda = request.args.get("q", "").strip()
    sql = "SELECT * FROM productos WHERE activo = 1"
    params = []
    if busqueda:
        sql += " AND nombre LIKE ?"
        params.append(f"%{busqueda}%")
    sql += " ORDER BY categoria, nombre"
    productos = db.execute(sql, params).fetchall()

    if request.method == "POST":
        items = []
        for p in productos:
            try:
                cantidad = int(request.form.get(f"cant_{p['id']}", 0) or 0)
            except ValueError:
                cantidad = 0
            if cantidad > 0:
                items.append((p["id"], cantidad))
        metodo_pago = request.form.get("metodo_pago", "efectivo").strip()
        monto_recibido = request.form.get("monto_recibido", "").strip()
        if not items:
            flash("Agrega al menos un producto con cantidad mayor a 0.", "error")
            return render_template(
                "venta.html", productos=productos, busqueda=busqueda,
                metodos=METODOS_PAGO, es_ejemplo=hay_ejemplos(db),
            )
        if metodo_pago not in METODOS_PAGO:
            flash("El método de pago no es válido.", "error")
            return render_template(
                "venta.html", productos=productos, busqueda=busqueda,
                metodos=METODOS_PAGO, es_ejemplo=hay_ejemplos(db),
            )
        try:
            monto = a_decimal(monto_recibido) if monto_recibido else None
            folio = registrar_venta(
                db, items, metodo_pago,
                monto if metodo_pago == "efectivo" else None,
            )
        except ValueError as e:
            flash(str(e), "error")
            return render_template(
                "venta.html", productos=productos, busqueda=busqueda,
                metodos=METODOS_PAGO, es_ejemplo=hay_ejemplos(db),
            )
        return redirect(url_for("confirmacion_venta", folio=folio))

    return render_template(
        "venta.html", productos=productos, busqueda=busqueda,
        metodos=METODOS_PAGO, es_ejemplo=hay_ejemplos(db),
    )


@app.route("/venta/<folio>")
def confirmacion_venta(folio):
    db = get_db()
    venta = db.execute("SELECT * FROM ventas WHERE folio = ?", (folio,)).fetchone()
    if venta is None:
        flash("No encontramos esa venta.", "error")
        return redirect(url_for("venta"))
    items = db.execute(
        "SELECT * FROM venta_items WHERE venta_id = ? ORDER BY id",
        (venta["id"],),
    ).fetchall()
    return render_template(
        "confirmacion.html", venta=venta, items=items,
        es_ejemplo=hay_ejemplos(db),
    )


# -------------------------------------------------------------------- inventario
@app.route("/productos")
def productos():
    db = get_db()
    busqueda = request.args.get("q", "").strip()
    sql = "SELECT * FROM productos WHERE activo = 1"
    params = []
    if busqueda:
        sql += " AND nombre LIKE ?"
        params.append(f"%{busqueda}%")
    sql += " ORDER BY categoria, nombre"
    lista = db.execute(sql, params).fetchall()
    return render_template(
        "productos.html", productos=lista, busqueda=busqueda,
        es_ejemplo=hay_ejemplos(db),
    )


# --------------------------------------------------------------------- historial
@app.route("/historial")
def historial():
    db = get_db()
    ventas = db.execute(
        "SELECT * FROM ventas ORDER BY created_at DESC"
    ).fetchall()
    hoy = db.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total "
        "FROM ventas WHERE created_at >= ?",
        (hoy_inicio_ms(),),
    ).fetchone()
    mas_vendidos = db.execute(
        "SELECT nombre, SUM(cantidad) AS cantidad, SUM(subtotal) AS total "
        "FROM venta_items GROUP BY nombre ORDER BY cantidad DESC LIMIT 5"
    ).fetchall()
    return render_template(
        "historial.html", ventas=ventas, hoy=hoy,
        mas_vendidos=mas_vendidos, es_ejemplo=hay_ejemplos(db),
    )


# ------------------------------------------------------------- administración
def requiere_admin(func):
    from functools import wraps

    @wraps(func)
    def envuelta(*args, **kwargs):
        if not session.get("admin"):
            flash("Entra al panel de administración primero.", "error")
            return redirect(url_for("admin_login"))
        return func(*args, **kwargs)

    return envuelta


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        clave = request.form.get("password", "")
        if secrets.compare_digest(clave, ADMIN_PASSWORD):
            session["admin"] = True
            return redirect(url_for("admin_panel"))
        flash("Contraseña incorrecta.", "error")
    return render_template("admin_login.html")


@app.route("/admin/salir")
def admin_salir():
    session.pop("admin", None)
    return redirect(url_for("venta"))


@app.route("/admin")
@requiere_admin
def admin_panel():
    db = get_db()
    productos = db.execute("SELECT * FROM productos ORDER BY categoria, nombre").fetchall()
    ventas = db.execute("SELECT * FROM ventas ORDER BY created_at DESC LIMIT 20").fetchall()
    stock_bajo = [p for p in productos if p["activo"] and p["stock"] <= p["stock_minimo"]]
    total_ventas = db.execute("SELECT COUNT(*) AS n FROM ventas").fetchone()["n"]
    monto_total = db.execute(
        "SELECT COALESCE(SUM(total), 0) AS total FROM ventas"
    ).fetchone()["total"]
    hoy = db.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS total "
        "FROM ventas WHERE created_at >= ?",
        (hoy_inicio_ms(),),
    ).fetchone()
    return render_template(
        "admin.html", productos=productos, ventas=ventas,
        stock_bajo=stock_bajo, total_ventas=total_ventas,
        monto_total=monto_total, hoy=hoy,
    )


@app.route("/admin/productos/nuevo", methods=["GET", "POST"])
@requiere_admin
def nuevo_producto():
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        if not nombre:
            flash("El nombre del producto es obligatorio.", "error")
            return render_template("admin_producto.html", producto=None)
        db = get_db()
        db.execute(
            """INSERT INTO productos
               (nombre, categoria, precio_venta, costo, stock, stock_minimo,
                activo, es_ejemplo, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)""",
            (nombre, request.form.get("categoria", "").strip(),
             float(request.form.get("precio_venta", 0) or 0),
             float(request.form.get("costo", 0) or 0),
             int(request.form.get("stock", 0) or 0),
             int(request.form.get("stock_minimo", 0) or 0),
             1 if request.form.get("activo") else 0, ahora_ms()),
        )
        db.commit()
        flash(f"{nombre} agregado al inventario.", "ok")
        return redirect(url_for("admin_panel"))
    return render_template("admin_producto.html", producto=None)


@app.route("/admin/productos/<int:producto_id>/editar", methods=["GET", "POST"])
@requiere_admin
def editar_producto(producto_id):
    db = get_db()
    producto = db.execute(
        "SELECT * FROM productos WHERE id = ?", (producto_id,)
    ).fetchone()
    if producto is None:
        flash("Producto no encontrado.", "error")
        return redirect(url_for("admin_panel"))
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        if not nombre:
            flash("El nombre del producto es obligatorio.", "error")
            return render_template("admin_producto.html", producto=producto)
        db.execute(
            """UPDATE productos SET nombre = ?, categoria = ?,
               precio_venta = ?, costo = ?, stock = ?, stock_minimo = ?,
               activo = ? WHERE id = ?""",
            (nombre, request.form.get("categoria", "").strip(),
             float(request.form.get("precio_venta", 0) or 0),
             float(request.form.get("costo", 0) or 0),
             int(request.form.get("stock", 0) or 0),
             int(request.form.get("stock_minimo", 0) or 0),
             1 if request.form.get("activo") else 0, producto_id),
        )
        db.commit()
        flash(f"{nombre} actualizado.", "ok")
        return redirect(url_for("admin_panel"))
    return render_template("admin_producto.html", producto=producto)


@app.route("/admin/productos/<int:producto_id>/eliminar", methods=["POST"])
@requiere_admin
def eliminar_producto(producto_id):
    db = get_db()
    producto = db.execute(
        "SELECT * FROM productos WHERE id = ?", (producto_id,)
    ).fetchone()
    if producto:
        db.execute("DELETE FROM productos WHERE id = ?", (producto_id,))
        db.commit()
        flash(f"{producto['nombre']} eliminado del inventario.", "ok")
    return redirect(url_for("admin_panel"))


@app.template_filter("mxn")
def filtro_mxn(valor):
    return formato_mxn(valor)


@app.template_filter("fecha")
def filtro_fecha(ms):
    from datetime import datetime

    return datetime.fromtimestamp(ms / 1000).strftime("%d/%m/%Y %H:%M")


if __name__ == "__main__":
    app.run(debug=True)
