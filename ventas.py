"""Lógica de ventas del Punto de venta para tienditas.

Proyecto de Diego Rodriguez Zamora (GitHub: egooxX).
Todo el dinero se maneja con Decimal para no perder centavos.
"""

from decimal import Decimal, ROUND_HALF_UP

METODOS_PAGO = ["efectivo", "tarjeta", "transferencia"]


def a_decimal(valor):
    """Convierte un precio (float, str o Decimal) a Decimal con 2 decimales."""
    return Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calcular_total(precio_unitario, cantidad=1):
    """Total de una línea: precio x cantidad, en Decimal."""
    precio = a_decimal(precio_unitario)
    cantidad = int(cantidad)
    if cantidad < 1:
        raise ValueError("La cantidad debe ser al menos 1")
    return (precio * cantidad).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calcular_cambio(monto_recibido, total):
    """Cambio en efectivo: lo que se recibió menos el total, en Decimal."""
    recibido = a_decimal(monto_recibido)
    total = a_decimal(total)
    if recibido < total:
        raise ValueError("El monto recibido es menor que el total de la venta")
    return (recibido - total).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def formato_mxn(valor):
    """$1,899.00"""
    total = a_decimal(valor)
    return f"${total:,.2f}"


def siguiente_folio(db):
    """VTA-2026-001, consecutivo por año."""
    from datetime import date

    anio = date.today().year
    fila = db.execute(
        "SELECT folio FROM ventas WHERE folio LIKE ? ORDER BY id DESC LIMIT 1",
        (f"VTA-{anio}-%",),
    ).fetchone()
    n = int(fila["folio"].rsplit("-", 1)[1]) + 1 if fila else 1
    return f"VTA-{anio}-{n:03d}"


def validar_venta(items, db):
    """Valida los renglones de una venta antes de registrarla.

    items: lista de (producto_id, cantidad).
    Lanza ValueError si alguna cantidad es menor que 1, si el producto
    no existe o no está activo, o si no hay stock suficiente.
    Devuelve la lista de (producto, cantidad) validada.
    """
    validados = []
    for producto_id, cantidad in items:
        cantidad = int(cantidad)
        if cantidad < 1:
            raise ValueError("La cantidad debe ser al menos 1")
        producto = db.execute(
            "SELECT * FROM productos WHERE id = ? AND activo = 1",
            (producto_id,),
        ).fetchone()
        if producto is None:
            raise ValueError(f"El producto {producto_id} no existe o no está disponible")
        if producto["stock"] < cantidad:
            raise ValueError(
                f"No hay stock suficiente de {producto['nombre']}: "
                f"quedan {producto['stock']} y se pidieron {cantidad}"
            )
        validados.append((producto, cantidad))
    if not validados:
        raise ValueError("La venta no tiene productos")
    return validados


def registrar_venta(db, items, metodo_pago, monto_recibido=None):
    """Registra una venta con sus renglones y descuenta el stock.

    items: lista de (producto_id, cantidad).
    metodo_pago: 'efectivo', 'tarjeta' o 'transferencia'.
    monto_recibido: solo para efectivo; debe ser >= total.
    Devuelve el folio de la venta. Todo se guarda en una sola
    transacción (un solo commit).
    """
    import time

    if metodo_pago not in METODOS_PAGO:
        raise ValueError("El método de pago no es válido")
    validados = validar_venta(items, db)
    total = Decimal("0.00")
    lineas = []
    for producto, cantidad in validados:
        subtotal = calcular_total(producto["precio_venta"], cantidad)
        total += subtotal
        lineas.append((producto, cantidad, subtotal))
    cambio = None
    if metodo_pago == "efectivo":
        if monto_recibido is None:
            raise ValueError("En efectivo hay que indicar el monto recibido")
        cambio = calcular_cambio(monto_recibido, total)
    folio = siguiente_folio(db)
    ahora = int(time.time() * 1000)
    cur = db.execute(
        """INSERT INTO ventas
           (folio, metodo_pago, total, monto_recibido, cambio, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (folio, metodo_pago, float(total),
         float(a_decimal(monto_recibido)) if monto_recibido is not None else None,
         float(cambio) if cambio is not None else None, ahora),
    )
    venta_id = cur.lastrowid
    for producto, cantidad, subtotal in lineas:
        db.execute(
            """INSERT INTO venta_items
               (venta_id, producto_id, nombre, precio_unitario, cantidad,
                subtotal)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (venta_id, producto["id"], producto["nombre"],
             float(a_decimal(producto["precio_venta"])), cantidad, float(subtotal)),
        )
        db.execute(
            "UPDATE productos SET stock = stock - ? WHERE id = ?",
            (cantidad, producto["id"]),
        )
    db.commit()
    return folio
