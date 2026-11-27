"""Pruebas del Punto de venta para tienditas."""

import os
import sqlite3
from decimal import Decimal

import pytest

from ventas import (
    a_decimal, calcular_cambio, calcular_total, registrar_venta,
    siguiente_folio, validar_venta,
)

ANIO = __import__("datetime").date.today().year


@pytest.fixture
def db():
    ruta = os.path.join(os.path.dirname(__file__), "..", "schema.sql")
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    with open(ruta, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.execute(
        """INSERT INTO productos
           (nombre, categoria, precio_venta, costo, stock, stock_minimo,
            activo, es_ejemplo, created_at)
           VALUES ('Pan dulce', 'Panadería', 12.50, 6.00, 10, 2, 1, 1, 0)"""
    )
    conn.execute(
        """INSERT INTO productos
           (nombre, categoria, precio_venta, costo, stock, stock_minimo,
            activo, es_ejemplo, created_at)
           VALUES ('Refresco 600 ml', 'Bebidas', 22.00, 14.00, 5, 2, 1, 1, 0)"""
    )
    conn.commit()
    yield conn
    conn.close()


def test_total_con_decimal_sin_error_de_flotante():
    assert calcular_total(12.50, 3) == Decimal("37.50")
    # El clásico error de float: 0.1 + 0.2 = 0.30000000000000004
    assert calcular_total("0.10", 1) + calcular_total("0.20", 1) == Decimal("0.30")
    assert a_decimal(0.1) == Decimal("0.10")


def test_venta_baja_el_stock(db):
    folio = registrar_venta(db, [(1, 2)], "tarjeta")
    assert folio == f"VTA-{ANIO}-001"
    stock = db.execute("SELECT stock FROM productos WHERE id = 1").fetchone()["stock"]
    assert stock == 8
    fila = db.execute("SELECT * FROM ventas WHERE folio = ?", (folio,)).fetchone()
    assert a_decimal(fila["total"]) == Decimal("25.00")
    items = db.execute(
        "SELECT * FROM venta_items WHERE venta_id = ?", (fila["id"],)
    ).fetchall()
    assert len(items) == 1
    assert items[0]["cantidad"] == 2
    assert a_decimal(items[0]["subtotal"]) == Decimal("25.00")


def test_venta_rechazada_por_stock_insuficiente(db):
    with pytest.raises(ValueError):
        registrar_venta(db, [(2, 6)], "efectivo", "200")
    stock = db.execute("SELECT stock FROM productos WHERE id = 2").fetchone()["stock"]
    assert stock == 5  # el stock no cambió
    n = db.execute("SELECT COUNT(*) AS n FROM ventas").fetchone()["n"]
    assert n == 0


def test_venta_rechazada_por_cantidad_cero_o_negativa(db):
    with pytest.raises(ValueError):
        registrar_venta(db, [(1, 0)], "tarjeta")
    with pytest.raises(ValueError):
        registrar_venta(db, [(1, -2)], "tarjeta")
    with pytest.raises(ValueError):
        validar_venta([(1, 0)], db)


def test_folio_formato_y_consecutivo(db):
    assert siguiente_folio(db) == f"VTA-{ANIO}-001"
    registrar_venta(db, [(1, 1)], "tarjeta")
    assert siguiente_folio(db) == f"VTA-{ANIO}-002"
    folio2 = registrar_venta(db, [(1, 1)], "transferencia")
    assert folio2 == f"VTA-{ANIO}-002"
    assert siguiente_folio(db) == f"VTA-{ANIO}-003"


def test_cambio_en_efectivo(db):
    assert calcular_cambio("100", "37.50") == Decimal("62.50")
    assert calcular_cambio(50, Decimal("50.00")) == Decimal("0.00")
    folio = registrar_venta(db, [(1, 3)], "efectivo", "50")
    fila = db.execute("SELECT * FROM ventas WHERE folio = ?", (folio,)).fetchone()
    assert a_decimal(fila["total"]) == Decimal("37.50")
    assert a_decimal(fila["monto_recibido"]) == Decimal("50.00")
    assert a_decimal(fila["cambio"]) == Decimal("12.50")


def test_efectivo_insuficiente_es_error(db):
    with pytest.raises(ValueError):
        calcular_cambio("20", "37.50")
    with pytest.raises(ValueError):
        registrar_venta(db, [(1, 3)], "efectivo", "20")
    n = db.execute("SELECT COUNT(*) AS n FROM ventas").fetchone()["n"]
    assert n == 0
