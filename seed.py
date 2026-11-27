"""Carga productos de EJEMPLO para el Punto de venta para tienditas.

Uso:  .venv/bin/python seed.py

Carga 10 productos típicos de una tiendita, con precios de ejemplo
en MXN. Son solo para probar la app: llevan es_ejemplo = 1, así que
la app muestra el aviso "Catálogo de ejemplo" mientras queden.
Para agregar, editar o eliminar productos se usa el panel de
administración (/admin).

El script es idempotente: primero borra los productos de ejemplo
que ya existan y nunca toca los productos reales (es_ejemplo = 0).
"""

import time

from app import app, init_db, get_db

# (nombre, categoría, precio de venta MXN, costo MXN, stock, stock mínimo)
EJEMPLOS = [
    ("Refresco de cola 600 ml", "Bebidas", 22.00, 14.00, 48, 12),
    ("Papas fritas 45 g", "Botanas", 18.00, 10.00, 36, 10),
    ("Pan dulce", "Panadería", 12.50, 6.00, 30, 8),
    ("Leche entera 1 L", "Lácteos", 30.00, 22.00, 24, 6),
    ("Huevo blanco (pieza)", "Básicos", 3.50, 2.50, 120, 30),
    ("Azúcar 1 kg", "Básicos", 32.00, 24.00, 20, 5),
    ("Aceite vegetal 1 L", "Básicos", 45.00, 34.00, 15, 4),
    ("Frijol 1 kg", "Básicos", 38.00, 28.00, 18, 5),
    ("Jabón de barra", "Limpieza", 15.00, 9.00, 25, 6),
    ("Papel higiénico (rollo)", "Limpieza", 12.00, 7.00, 40, 10),
]

with app.app_context():
    init_db()
    db = get_db()
    borrados = db.execute("DELETE FROM productos WHERE es_ejemplo = 1")
    db.commit()
    if borrados.rowcount:
        print(f"Se borraron {borrados.rowcount} productos de ejemplo antiguos.")
    ahora = int(time.time() * 1000)
    for nombre, categoria, precio, costo, stock, minimo in EJEMPLOS:
        db.execute(
            """INSERT INTO productos
               (nombre, categoria, precio_venta, costo, stock, stock_minimo,
                activo, es_ejemplo, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?)""",
            (nombre, categoria, precio, costo, stock, minimo, ahora),
        )
    db.commit()
    n = db.execute(
        "SELECT COUNT(*) AS n FROM productos WHERE es_ejemplo = 1"
    ).fetchone()["n"]
    print(f"Catálogo de ejemplo cargado: {n} productos. Abre http://127.0.0.1:5000")
