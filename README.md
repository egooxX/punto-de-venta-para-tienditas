# Punto de venta para tienditas

Punto de venta sencillo para una tiendita de barrio: cobrar, llevar el
inventario y ver cuánto se vendió en el día, todo desde una sola pantalla.

Proyecto de **Diego Rodriguez Zamora** (GitHub: [egooxX](https://github.com/egooxX)).
Hecho con Python + Flask + SQLite. Interfaz en español, precios en MXN.

## Qué hace

- **Nueva venta (`/`)**: busca productos por nombre, arma el ticket con
  cantidades, cobra en efectivo (calcula el cambio), tarjeta o
  transferencia y entrega un folio (`VTA-2026-001`). El stock baja solo
  al vender; si no alcanza, la venta se rechaza con un mensaje.
- **Inventario (`/productos`)**: lista de productos con búsqueda,
  precio, stock y aviso cuando el stock está bajo.
- **Historial (`/historial`)**: ventas más recientes, resumen de hoy
  (total vendido y número de tickets) y los productos más vendidos.
- **Panel de administración (`/admin`)**: alertas de stock bajo,
  alta/baja/cambio de productos y resumen de ventas.

El dinero se maneja con `Decimal` para no perder centavos.

## Cómo correrlo en local

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py       # opcional: carga 10 productos de ejemplo
.venv/bin/python app.py        # abre http://127.0.0.1:5000
```

## Pruebas

```bash
.venv/bin/python -m pytest tests/ -v
```

## Contraseña del panel de administración

Se configura con la variable de entorno `ADMIN_PASSWORD`. Por defecto es
`admin123` **solo para desarrollo**: cámbiala antes de publicar.

```bash
ADMIN_PASSWORD=mi-clave-segura .venv/bin/python app.py
```

## Publicar en Render

El repo incluye `render.yaml` (Blueprint de Render, plan gratis).
Crea el servicio desde el dashboard de Render como "New from Blueprint"
con el repo `egooxX/punto-de-venta-para-tienditas` y **define
`ADMIN_PASSWORD` en Environment antes del primer despliegue** (la
`SECRET_KEY` se genera sola). El build corre `seed.py`, así que el
primer despliegue carga los productos de ejemplo.

> Ojo: en el plan gratis de Render el disco es efímero y un
> redespliegue puede borrar las ventas y los productos reales (los de
> ejemplo se recargan solos con `seed.py`); además la instancia se
> duerme con la inactividad y la primera carga puede tardar ~50 s.

## Catálogo de ejemplo

Los productos que carga `seed.py` son **de ejemplo**: nombres, precios
y costos típicos de una tiendita, solo para probar la app. Mientras
quede algún producto de ejemplo activo, la app muestra el aviso
"Catálogo de ejemplo" arriba de cada página. Para quitarlo, borra los
productos de ejemplo desde el panel de administración (`/admin`) y
agrega los productos reales de la tiendita.
