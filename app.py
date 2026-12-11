import os
import socket
import io
import datetime
import calendar
import math
import uuid
import hmac
import secrets
import re
import html
import textwrap
import traceback
import unicodedata
from pathlib import Path
from werkzeug.utils import secure_filename

from flask import Flask, render_template, request, redirect, url_for, flash, send_file, g, session, send_from_directory, abort
from waitress import serve
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from database import get_db, init_db, DB_PATH, DATA_DIR, PRODUCT_IMAGE_DIR, OPCIONES_BASE
import backups
from changelog import VERSION, CAMBIOS

app = Flask(__name__)
MAX_IMAGEN_MB = 10
app.config["MAX_CONTENT_LENGTH"] = MAX_IMAGEN_MB * 1024 * 1024
ALLOWED_PRODUCT_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
# Clave de sesión: variable de entorno o archivo secret.key en la carpeta de datos
# (se crea una sola vez, así las sesiones sobreviven a reinicios del servidor).
def _clave_secreta():
    env = os.environ.get("REBELION_SECRET_KEY")
    if env:
        return env
    archivo = DB_PATH.parent / "secret.key"
    try:
        if archivo.exists():
            return archivo.read_text().strip()
        clave = secrets.token_hex(32)
        archivo.write_text(clave)
        return clave
    except OSError:
        return secrets.token_hex(32)


app.secret_key = _clave_secreta()
app.permanent_session_lifetime = datetime.timedelta(days=365)
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)
DEBUG = os.environ.get("REBELION_DEBUG", "0") == "1"

init_db()

ADMIN_PASSWORD = os.environ.get("REBELION_ADMIN_PASSWORD", "1917")

# Textos editables de los tickets (Ajustes). Los valores por defecto son los originales.
TICKET_DEFAULTS = {
    "venta_titulo": "COMPROBANTE DE VENTA",
    "venta_pie": "Gracias por colaborar",
    "balance_titulo": "RESUMEN DE ACTIVIDAD",
    "balance_pie": "Rendición consolidada",
    "contacto": "@rebelion.lp",
    "ticket_cols": "32",       # caracteres por renglón del comprobante (32 = papel de 58 mm, 42 = papel de 80 mm)
    "ticket_logo": "0",        # logo desactivado por defecto para evitar bloques gráficos defectuosos
    "ticket_logo_width": "40", # ancho del logo en milímetros
    "ticket_fondo": "0",           # usar la imagen (la subida en Ajustes o el logo) como fondo del ticket
    "ticket_fondo_contraste": "130",  # 50..300 (%): 100 = sin cambios
    "ticket_fondo_claridad": "55",    # 0..95 (%): cuánto se aclara el fondo hacia el blanco, para que el texto se lea
    "venta_extra_inicio": "",
    "venta_extra_pie": "",
    # --- Vale (letra grande, solo evento + ítem) ---
    "ticket_modo": "comprobante",   # "comprobante" (detalle con importes) o "vale" (un vale por unidad)
    "vale_fuente": "sans",          # clave de VALE_FUENTES
    "vale_tamano": "64",            # alto de letra del ítem, en puntos de la imagen (384 px = 48 mm)
    "vale_tamano_evento": "26",     # alto de letra del nombre del evento
    "vale_negrita": "1",
    "vale_mayusculas": "1",
    "vale_evento": "1",             # mostrar el nombre del evento
    "vale_formato": "unico",        # "unico": un solo vale por venta con la lista (2 × Fernet) · "unidad": un vale por cada unidad
    "vale_tamano_lista": "30",      # alto de letra de la lista del vale único (más chico que el vale grande)
    "vale_pie": "",                 # línea chica opcional debajo del ítem
}

# Tipografías para el vale (pila de fuentes CSS; se dibuja como imagen y se imprime tal cual).
VALE_FUENTES = {
    "sans": ("Sans (Arial / Roboto)", 'Arial, Helvetica, "Roboto", sans-serif'),
    "gruesa": ("Gruesa (Arial Black)", '"Arial Black", "Roboto Black", "sans-serif-black", Impact, sans-serif'),
    "condensada": ("Condensada", '"Arial Narrow", "Roboto Condensed", "sans-serif-condensed", Impact, sans-serif'),
    "serif": ("Serif (Georgia)", 'Georgia, "Times New Roman", "Noto Serif", serif'),
    "mono": ("Máquina de escribir", '"Courier New", "Roboto Mono", monospace'),
    "cursiva": ("Manuscrita", '"Comic Sans MS", "Chalkboard SE", "Comic Neue", "casual", cursive'),
}
VALE_CHECKS = ("ticket_logo", "ticket_fondo", "vale_negrita", "vale_mayusculas", "vale_evento")


@app.before_request
def requerir_ingreso():
    endpoint = request.endpoint or ""
    if endpoint in {"login", "static", "favicon", "diagnostico"}:
        return
    backups.diario_si_falta()
    if not session.get("nombre"):
        return redirect(url_for("login"))

    # El invitado solo ve Evento (sin dinero), Agenda y Venta; todo lo demás es del administrador.
    # No hay usuarios preconfigurados: cualquier nombre entra como invitado.
    permitidos_invitado = {
        "salir", "favicon", "index", "modo_evento", "evento", "nueva_venta", "ticket_venta", "venta_impresion", "anular_venta", "ventas_evento",
        "agenda", "versiones", "foto", "ticket_imagen",
    }
    if endpoint not in permitidos_invitado and not session.get("es_admin", False):
        flash("Esta función es exclusiva del administrador.", "danger")
        return redirect(url_for("index"))


@app.context_processor
def contexto_usuario():
    vigente = None
    if session.get("nombre"):
        try:
            vigente = get_conn().execute(
                "SELECT id FROM eventos WHERE estado='abierto' ORDER BY fecha DESC, id DESC LIMIT 1").fetchone()
        except Exception:
            pass
    return {"usuario_nombre": session.get("nombre"), "es_admin": session.get("es_admin", False),
            "app_version": VERSION, "evento_vigente_id": vigente["id"] if vigente else None}


@app.context_processor
def contexto_opciones():
    def opciones_de(tipo, actual=None):
        """Valores de una lista desplegable; si el producto tiene un valor que ya se quitó
        de la lista, se agrega igual para no perderlo al editar."""
        valores = [f["valor"] for f in get_conn().execute(
            "SELECT valor FROM opciones WHERE tipo=? ORDER BY id", (tipo,)).fetchall()]
        if actual and actual not in valores:
            valores.append(actual)
        return valores
    return {"opciones_de": opciones_de}


def textos_ticket():
    """Textos de ticket guardados, completando con los valores por defecto."""
    textos = dict(TICKET_DEFAULTS)
    try:
        for fila in get_conn().execute("SELECT clave, valor FROM config").fetchall():
            if fila["clave"] in textos:
                textos[fila["clave"]] = fila["valor"]
    except Exception:
        pass
    return textos


@app.errorhandler(413)
def archivo_muy_grande(_):
    flash(f"La foto supera los {MAX_IMAGEN_MB} MB. Probá con una más liviana.", "danger")
    return redirect(request.referrer or url_for("productos"))


# ================= CONEXIÓN A LA BASE (una por request, siempre se cierra) =================

def get_conn():
    """Devuelve la conexión SQLite de este request, creándola si hace falta.
    Se cierra sola en teardown_appcontext, incluso si la vista lanza una excepción
    (antes, un error a mitad de una ruta podía dejar la conexión abierta)."""
    if "db" not in g:
        g.db = get_db()
    return g.db


@app.teardown_appcontext
def cerrar_conn(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ================= FILTROS DE TEMPLATE =================

@app.template_filter("money")
def money(value):
    return f"${value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@app.template_filter("num_fmt")
def num_fmt(value):
    try:
        n = float(value)
        if abs(n - round(n)) < 1e-9:
            return f"{int(round(n)):,}".replace(",", ".")
        return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (ValueError, TypeError):
        return "0"

ETIQUETAS_PAGO = {"efectivo": "Efectivo", "transferencia": "Transferencia", "sin_cargo": "Sin cargo"}


@app.template_filter("pago")
def etiqueta_pago(medio):
    return ETIQUETAS_PAGO.get(medio, str(medio or "").capitalize())


@app.template_filter("int_fmt")
def int_fmt(value):
    try:
        return int(round(float(value)))
    except (ValueError, TypeError):
        return 0


# ================= HELPERS DE FORMULARIO =================

def form_float(campo, default=None):
    """Lee un campo numérico del form. Devuelve None (en vez de reventar con un
    500) si el campo falta o no es un número válido."""
    val = request.form.get(campo)
    if val is None or val.strip() == "":
        return default
    try:
        return float(val)
    except ValueError:
        return None


def form_int(campo, default=None):
    val = form_float(campo)
    if val is None:
        return default
    return int(round(val))


MODOS_STOCK = ("exacto", "rendimiento", "libre", "volumen", "receta")


def producto_config_form():
    """Lee la configuración de stock/venta. Devuelve (modo, unidad_stock, unidad_venta, rendimiento)."""
    modo = request.form.get("modo_stock", "exacto")
    if modo not in MODOS_STOCK:
        modo = "exacto"
    if modo == "volumen":      # insumo líquido: se guarda y se descuenta en ml
        return modo, "ml", "ml", 1
    if modo == "receta":       # se vende en vasos, sin stock propio
        return modo, "vaso", "vaso", 1
    unidad_venta = request.form.get("unidad_venta", "unidad").strip() or "unidad"
    unidad_stock = request.form.get("unidad_stock", unidad_venta).strip() or unidad_venta
    rendimiento = form_float("rendimiento", 1)
    if rendimiento is None or rendimiento <= 0:
        return None
    return modo, unidad_stock, unidad_venta, rendimiento


# ---------- Recetas (mezclas de insumos medidos en ml) ----------

def ml_por_vaso(receta, porcentaje):
    """ml de un insumo por vaso: el hielo ocupa parte del vaso y la merma suma un extra."""
    return (receta["vaso_ml"] * (1 - receta["hielo_pct"] / 100.0) * porcentaje / 100.0
            * (1 + receta["merma_pct"] / 100.0))


def detalle_receta(db, receta):
    """Ingredientes de una receta con ml por vaso, costo por vaso y vasos posibles con el stock actual."""
    filas = db.execute("""SELECT ri.porcentaje, i.id insumo_id, i.nombre, i.stock, i.costo
                          FROM receta_items ri JOIN productos i ON i.id=ri.insumo_id
                          WHERE ri.producto_id=? ORDER BY ri.id""", (receta["id"],)).fetchall()
    items, costo_vaso, disponible = [], 0.0, None
    for f in filas:
        ml = ml_por_vaso(receta, f["porcentaje"])
        costo_vaso += ml * f["costo"]
        posibles = int((f["stock"] + 1e-9) // ml) if ml > 0 else 0
        disponible = posibles if disponible is None else min(disponible, posibles)
        items.append({"insumo_id": f["insumo_id"], "nombre": f["nombre"], "porcentaje": f["porcentaje"],
                      "ml": ml, "stock": f["stock"], "costo_ml": f["costo"]})
    return {"items": items, "costo_vaso": costo_vaso, "disponible": disponible or 0}


def consumir_receta(db, receta, cantidad, detalle, motivo, evento_id=None, venta_id=None):
    """Descuenta de cada insumo lo que lleva `cantidad` vasos y deja un movimiento por insumo.
    Se usa tipo 'salida' (no 'perdida') para que el costo no se cuente dos veces en el evento."""
    for it in detalle["items"]:
        ml_total = it["ml"] * cantidad
        db.execute("UPDATE productos SET stock=stock-? WHERE id=?", (ml_total, it["insumo_id"]))
        db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,evento_id,costo_unitario,venta_id)
                      VALUES (?,'salida',?,?,?,?,?)""",
                   (it["insumo_id"], ml_total, f"{motivo}: {receta['nombre']} ×{cantidad}", evento_id, it["costo_ml"], venta_id))


def leer_receta_form(db, producto_id=None):
    """Lee vaso/hielo/merma y los ingredientes del form. Devuelve (params, items) o (None, mensaje)."""
    vaso = form_float("vaso_ml", 500)
    hielo = form_float("hielo_pct", 40)
    merma = form_float("merma_pct", 0)
    if None in (vaso, hielo, merma) or vaso <= 0 or not (0 <= hielo < 100) or merma < 0:
        return None, "Revisá el tamaño del vaso, el hielo (0 a 99 %) y la merma."
    insumos = request.form.getlist("receta_insumo")
    porcentajes = request.form.getlist("receta_pct")
    items, vistos = [], set()
    for raw_id, raw_pct in zip(insumos, porcentajes):
        if not raw_id and not raw_pct:
            continue
        try:
            iid, pct = int(raw_id), float(raw_pct)
        except ValueError:
            return None, "Cada ingrediente necesita un insumo y un porcentaje."
        if pct <= 0 or iid in vistos or iid == producto_id:
            return None, "Ingredientes repetidos o con porcentaje inválido."
        ins = db.execute("SELECT 1 FROM productos WHERE id=? AND modo_stock='volumen' AND activo=1", (iid,)).fetchone()
        if not ins:
            return None, "Los ingredientes deben ser insumos líquidos (en ml) activos."
        vistos.add(iid)
        items.append((iid, pct))
    if not items:
        return None, "Agregá al menos un ingrediente a la receta."
    if abs(sum(p for _, p in items) - 100) > 0.5:
        return None, f"Los porcentajes deben sumar 100 (ahora suman {sum(p for _, p in items):g})."
    return {"vaso_ml": vaso, "hielo_pct": hielo, "merma_pct": merma}, items


def guardar_receta(db, producto_id, params, items):
    db.execute("UPDATE productos SET vaso_ml=?, hielo_pct=?, merma_pct=? WHERE id=?",
               (params["vaso_ml"], params["hielo_pct"], params["merma_pct"], producto_id))
    db.execute("DELETE FROM receta_items WHERE producto_id=?", (producto_id,))
    for iid, pct in items:
        db.execute("INSERT INTO receta_items(producto_id,insumo_id,porcentaje) VALUES(?,?,?)", (producto_id, iid, pct))
    receta = db.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
    db.execute("UPDATE productos SET costo=? WHERE id=?", (detalle_receta(db, receta)["costo_vaso"], producto_id))


def datos_form_producto(db, producto=None):
    """Datos extra para producto_form.html: insumos disponibles y receta actual."""
    insumos = db.execute("SELECT id,nombre,costo FROM productos WHERE modo_stock='volumen' AND activo=1 ORDER BY nombre").fetchall()
    receta = []
    if producto:
        receta = [dict(r) for r in db.execute(
            "SELECT insumo_id, porcentaje FROM receta_items WHERE producto_id=? ORDER BY id", (producto["id"],))]
    return {"insumos": insumos, "receta_actual": receta}


def borrar_imagen_producto(nombre):
    """Elimina del disco una foto que ya no se usa."""
    if nombre:
        try:
            (PRODUCT_IMAGE_DIR / Path(nombre).name).unlink(missing_ok=True)
        except OSError:
            pass


def guardar_imagen_producto(archivo, imagen_actual=""):
    """Guarda una imagen de producto en static/productos y devuelve su nombre."""
    if not archivo or not archivo.filename:
        return imagen_actual or ""
    extension = Path(secure_filename(archivo.filename)).suffix.lower()
    if extension not in ALLOWED_PRODUCT_IMAGE_EXTENSIONS:
        raise ValueError("Formato de imagen no permitido. Usá JPG, PNG o WEBP.")
    nombre = f"{uuid.uuid4().hex}{extension}"
    archivo.save(PRODUCT_IMAGE_DIR / nombre)
    return nombre


def rango_mes(mes_str):
    """Convierte 'YYYY-MM' en (inicio, fin_exclusivo) como strings comparables
    con fecha_hora (TEXT). A diferencia de strftime('%Y-%m', fecha_hora)=?,
    esta comparación por rango puede usar un índice sobre fecha_hora."""
    try:
        inicio = datetime.datetime.strptime(mes_str, "%Y-%m")
    except (TypeError, ValueError):
        inicio = datetime.datetime.now().replace(day=1)
    ultimo_dia = calendar.monthrange(inicio.year, inicio.month)[1]
    fin = inicio.replace(day=ultimo_dia, hour=23, minute=59, second=59)
    return inicio.strftime("%Y-%m-%d 00:00:00"), fin.strftime("%Y-%m-%d 23:59:59")


# ================= RUTAS PRINCIPALES =================

@app.errorhandler(500)
def error_interno(error):
    """Con REBELION_DEBUG=1 (solo para pruebas) la pantalla de error muestra el detalle."""
    if os.environ.get("REBELION_DEBUG") == "1":
        detalle = traceback.format_exc()
        return ("<h1>Error interno</h1><p>Copiá este texto y pasaselo a Claude:</p>"
                f"<pre style='white-space:pre-wrap;font-size:13px'>{html.escape(detalle)}</pre>"), 500
    return error


@app.route("/diagnostico")
def diagnostico():
    """Página pública y sencilla (JavaScript antiguo) para saber si un navegador/WebView viejo puede usar la app."""
    return render_template("diagnostico.html")


@app.route("/favicon.ico")
def favicon():
    return redirect(url_for("static", filename="favicon.ico"))


@app.route("/fotos/<path:nombre>")
def foto(nombre):
    return send_from_directory(PRODUCT_IMAGE_DIR, Path(nombre).name, max_age=3600)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        password = request.form.get("password", "")
        if not nombre:
            flash("Ingresá tu nombre para entrar.", "danger")
            return redirect(url_for("login"))
        if password and not hmac.compare_digest(password.encode(), ADMIN_PASSWORD.encode()):
            flash("Contraseña incorrecta. Dejala vacía para entrar como invitado.", "danger")
            return redirect(url_for("login"))
        session.clear()
        session["nombre"] = nombre
        session["es_admin"] = bool(password)
        # "Mantener conectado": la sesión dura un año en este dispositivo (si no, se cierra con el navegador).
        session.permanent = request.form.get("mantener") == "1"
        flash(f"Bienvenido/a, {nombre}.", "success")
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/salir")
def salir():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index():
    db = get_conn()
    evento = db.execute("""
        SELECT * FROM eventos WHERE estado='abierto'
        ORDER BY fecha DESC, id DESC LIMIT 1
    """).fetchone()

    # Los invitados van directo a vender si hay un evento vigente.
    if not session.get("es_admin", False):
        if evento:
            return redirect(url_for("nueva_venta", evento_id=evento["id"]))
        return redirect(url_for("modo_evento"))

    totales = totales_caja(db)
    caja_disponible, gastos_total = totales["disponible"], totales["gastos"]

    resumen = None
    if evento:
        ventas_ev = db.execute("SELECT id, fecha_hora, medio_pago, total FROM ventas WHERE evento_id=? ORDER BY id DESC",
                               (evento["id"],)).fetchall()
        gastos_ev = db.execute("SELECT COALESCE(SUM(monto),0) FROM gastos WHERE evento_id=?", (evento["id"],)).fetchone()[0]
        resumen = {
            "recaudacion": sum(v["total"] for v in ventas_ev),
            "efectivo": sum(v["total"] for v in ventas_ev if v["medio_pago"] == "efectivo"),
            "transferencia": sum(v["total"] for v in ventas_ev if v["medio_pago"] == "transferencia"),
            "cantidad": len(ventas_ev),
            "gastos": gastos_ev,
            "ultimas": ventas_ev[:4],
            "responsables": db.execute("""SELECT * FROM evento_responsables WHERE evento_id=?
                ORDER BY CASE rol WHEN 'Caja' THEN 1 WHEN 'Cocina' THEN 2 ELSE 3 END, hora_inicio, id
                LIMIT 6""", (evento["id"],)).fetchall(),
        }

    ultimos_eventos = db.execute("""
        SELECT e.*, COALESCE(SUM(v.total), 0) as recaudacion
        FROM eventos e
        LEFT JOIN ventas v ON v.evento_id = e.id
        GROUP BY e.id
        ORDER BY e.fecha DESC, e.id DESC
        LIMIT 5
    """).fetchall()

    proximas_actividades = db.execute("""
        SELECT * FROM actividades
        WHERE estado='programada' AND fecha >= ?
        ORDER BY fecha ASC,
                 CASE WHEN hora_inicio='' THEN '99:99' ELSE hora_inicio END ASC, id ASC
        LIMIT 5
    """, (datetime.date.today().isoformat(),)).fetchall()

    return render_template("index.html", evento=evento, resumen=resumen, gastos_total=gastos_total,
                           caja_disponible=caja_disponible, ultimos_eventos=ultimos_eventos,
                           proximas_actividades=proximas_actividades,
                           mes_actual=datetime.datetime.now().strftime("%Y-%m"))


@app.route("/modo-evento")
@app.route("/modo-evento/<int:evento_id>")
def modo_evento(evento_id=None):
    db = get_conn()
    if evento_id:
        evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    else:
        evento = db.execute("SELECT * FROM eventos WHERE estado='abierto' ORDER BY fecha DESC,id DESC LIMIT 1").fetchone()
    # Con un evento vigente, la entrada es directo el punto de venta.
    if evento and evento["estado"] == "abierto":
        return redirect(url_for("nueva_venta", evento_id=evento["id"]))
    responsables = []
    if evento:
        responsables = db.execute("SELECT * FROM evento_responsables WHERE evento_id=? ORDER BY CASE rol WHEN 'Caja' THEN 1 WHEN 'Cocina' THEN 2 ELSE 3 END,hora_inicio", (evento["id"],)).fetchall()
    agenda_proxima = db.execute("SELECT * FROM actividades WHERE fecha>=date('now','localtime') ORDER BY fecha,hora_inicio LIMIT 8").fetchall()
    return render_template("modo_evento.html", evento=evento, responsables=responsables, agenda=agenda_proxima)


@app.route("/productos")
def productos():
    db = get_conn()
    productos = db.execute("SELECT * FROM productos WHERE activo=1 ORDER BY nombre").fetchall()
    recetas = {p["id"]: detalle_receta(db, p) for p in productos if p["modo_stock"] == "receta"}
    return render_template("productos.html", productos=productos, recetas=recetas)


def leer_producto_form(db, editando=None):
    """Valida el formulario de producto (alta o edición). Devuelve (datos, None) o (None, mensaje)."""
    nombre = request.form.get("nombre", "").strip()
    categoria = request.form.get("categoria", "")
    config = producto_config_form()
    if not nombre or config is None:
        return None, "Revisá los datos: el nombre y los campos numéricos son obligatorios."
    modo, unidad_stock, unidad_venta, rendimiento = config
    convierte = False   # edición que cambia el tipo de control de stock (producto ↔ insumo ↔ receta)
    if editando:
        antes = editando["modo_stock"]
        convierte = (antes in ("volumen", "receta") or modo in ("volumen", "receta")) and antes != modo
        if convierte and antes == "volumen":
            usado = db.execute("""SELECT r.nombre FROM receta_items ri JOIN productos r ON r.id=ri.producto_id
                                  WHERE ri.insumo_id=? AND r.activo=1 LIMIT 3""", (editando["id"],)).fetchall()
            if usado:
                return None, ("Este insumo se usa en recetas (" + ", ".join(u["nombre"] for u in usado)
                              + "). Sacalo de las recetas antes de cambiarle el tipo.")
    vendible = 0 if modo == "volumen" else (1 if modo == "receta" else (0 if request.form.get("no_se_vende") == "1" else 1))
    imprime = 0 if (modo != "volumen" and request.form.get("no_imprime") == "1") else 1
    precio = form_float("precio", 0)
    stock_minimo = form_float("stock_minimo", 0)
    costo, stock, receta = form_float("costo"), form_float("stock", 0), None
    botella_ml = 0
    if modo == "volumen":
        precio = 0
        if stock_minimo is not None:
            # El mínimo se carga en botellas si el insumo ya tiene tamaño de botella; si no, en litros.
            previo = editando["botella_ml"] if editando and not convierte and editando["modo_stock"] == "volumen" else 0
            stock_minimo *= previo if previo and previo > 0 else 1000
        if editando and not convierte:
            litro = form_float("costo_litro")
            costo, stock = (litro / 1000 if litro is not None else None), None
            botella_ml = form_float("botella_ml", 0)
            if botella_ml is None or botella_ml < 0:
                return None, "El tamaño de la botella tiene que ser un número positivo (en ml)."
        else:
            botellas, tam, cb = form_float("vol_botellas", 0), form_float("vol_tamano", 0), form_float("vol_costo_botella", 0)
            if None in (botellas, tam, cb) or botellas < 0 or tam < 0 or cb < 0 or (botellas > 0 and tam <= 0):
                return None, "Indicá cuántas botellas, de cuántos ml cada una, y su costo."
            stock = botellas * tam
            costo = cb / tam if tam > 0 else 0
            botella_ml = tam
    elif modo == "receta":
        params, items = leer_receta_form(db, editando["id"] if editando else None)
        if params is None:
            return None, items
        receta, costo, stock, stock_minimo = (params, items), 0, 0, 0
    elif modo == "libre":
        stock, stock_minimo = 0, 0
    if modo == "exacto":
        rendimiento = 1
    campos = [precio, stock_minimo, costo] + ([] if editando and not convierte else [stock])
    if None in campos or any(c < 0 for c in campos):
        return None, "Revisá los datos: los campos numéricos son obligatorios y no pueden ser negativos."
    return {"nombre": nombre, "categoria": categoria, "costo": costo, "precio": precio, "stock": stock,
            "stock_minimo": stock_minimo, "modo": modo, "unidad_stock": unidad_stock,
            "unidad_venta": unidad_venta, "rendimiento": rendimiento, "receta": receta, "vendible": vendible, "imprime": imprime,
            "stock_nuevo": stock if convierte else None, "convierte": convierte, "botella_ml": botella_ml}, None


@app.route("/productos/nuevo", methods=["GET", "POST"])
def nuevo_producto():
    db = get_conn()
    if request.method == "POST":
        datos, error = leer_producto_form(db)
        imagen = ""
        if not error:
            try:
                imagen = guardar_imagen_producto(request.files.get("imagen"))
            except ValueError as exc:
                error = str(exc)
        if error:
            flash(error, "danger")
            return render_template("producto_form.html", producto=None, **datos_form_producto(db))
        cur = db.execute("""INSERT INTO productos
            (nombre,categoria,costo,precio,stock,stock_minimo,unidad,modo_stock,unidad_stock,unidad_venta,rendimiento,imagen,vendible,botella_ml,imprime)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (datos["nombre"], datos["categoria"], datos["costo"], datos["precio"], datos["stock"],
             datos["stock_minimo"], datos["unidad_venta"], datos["modo"], datos["unidad_stock"],
             datos["unidad_venta"], datos["rendimiento"], imagen, datos["vendible"], datos["botella_ml"], datos["imprime"]))
        if datos["receta"]:
            guardar_receta(db, cur.lastrowid, *datos["receta"])
        if datos["stock"] > 0:
            db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,costo_unitario)
                          VALUES (?,'entrada',?,'Stock inicial',?)""", (cur.lastrowid, datos["stock"], datos["costo"]))
        db.commit()
        flash("Producto creado correctamente.", "success")
        return redirect(url_for("productos"))
    return render_template("producto_form.html", producto=None, **datos_form_producto(db))


@app.route("/productos/<int:producto_id>/editar", methods=["GET", "POST"])
def editar_producto(producto_id):
    db = get_conn()
    producto = db.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
    if not producto:
        flash("Producto inexistente.", "danger")
        return redirect(url_for("productos"))

    if request.method == "POST":
        datos, error = leer_producto_form(db, producto)
        imagen = producto["imagen"] or ""
        if not error:
            try:
                imagen = guardar_imagen_producto(request.files.get("imagen"), imagen)
            except ValueError as exc:
                error = str(exc)
        if error:
            flash(error, "danger")
            return render_template("producto_form.html", producto=producto, **datos_form_producto(db, producto))
        if request.form.get("quitar_imagen") == "1" and imagen == (producto["imagen"] or ""):
            imagen = ""

        if datos["convierte"]:
            # Cambio de tipo: el stock se vuelve a cargar en la unidad del tipo nuevo y queda registrado.
            db.execute("UPDATE productos SET stock=? WHERE id=?", (datos["stock_nuevo"], producto_id))
            db.execute("DELETE FROM receta_items WHERE producto_id=?", (producto_id,))
            db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,costo_unitario)
                          VALUES (?,'ajuste',?,?,?)""",
                       (producto_id, datos["stock_nuevo"], f"Cambio de tipo: {producto['modo_stock']} → {datos['modo']}", datos["costo"]))
        db.execute("""UPDATE productos
                      SET nombre=?, categoria=?, costo=?, precio=?, stock_minimo=?, unidad=?,
                          modo_stock=?, unidad_stock=?, unidad_venta=?, rendimiento=?, imagen=?, vendible=?, botella_ml=?, imprime=?
                      WHERE id=?""",
                   (datos["nombre"], datos["categoria"], datos["costo"], datos["precio"], datos["stock_minimo"],
                    datos["unidad_venta"], datos["modo"], datos["unidad_stock"], datos["unidad_venta"],
                    datos["rendimiento"], imagen, datos["vendible"], datos["botella_ml"], datos["imprime"], producto_id))
        if datos["receta"]:
            guardar_receta(db, producto_id, *datos["receta"])
        db.commit()
        if (producto["imagen"] or "") != imagen:
            borrar_imagen_producto(producto["imagen"])
        flash("Producto actualizado correctamente.", "success")
        return redirect(url_for("productos"))

    return render_template("producto_form.html", producto=producto, **datos_form_producto(db, producto))


@app.route("/productos/<int:producto_id>/eliminar", methods=["POST"])
def eliminar_producto(producto_id):
    db = get_conn()
    producto = db.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
    if not producto:
        flash("Producto inexistente.", "danger")
        return redirect(url_for("productos"))

    # Baja lógica (activo=0), no DELETE: movimientos, venta_items e historial de
    # eventos ya cargados hacen referencia a este producto_id. Borrarlo de la
    # tabla rompería esos reportes o violaría la foreign key.
    db.execute("UPDATE productos SET activo=0 WHERE id=?", (producto_id,))
    db.commit()
    flash(f'"{producto["nombre"]}" se eliminó del stock activo.', "warning")
    return redirect(url_for("productos"))


@app.route("/productos/eliminados")
def productos_eliminados():
    db = get_conn()
    productos = db.execute("SELECT * FROM productos WHERE activo=0 ORDER BY nombre").fetchall()
    return render_template("productos_eliminados.html", productos=productos)


@app.route("/productos/<int:producto_id>/reactivar", methods=["POST"])
def reactivar_producto(producto_id):
    db = get_conn()
    producto = db.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
    if not producto:
        flash("Producto inexistente.", "danger")
        return redirect(url_for("productos_eliminados"))

    db.execute("UPDATE productos SET activo=1 WHERE id=?", (producto_id,))
    db.commit()
    flash(f'"{producto["nombre"]}" se restauró al stock activo.', "success")
    return redirect(url_for("productos_eliminados"))


@app.route("/productos/<int:producto_id>/stock", methods=["POST"])
def modificar_stock(producto_id):
    tipo = request.form.get("tipo", "")
    motivo = request.form.get("motivo", "")
    db = get_conn()
    p = db.execute("SELECT * FROM productos WHERE id=?", (producto_id,)).fetchone()
    if not p:
        flash("Producto inexistente.", "danger")
        return redirect(url_for("productos"))
    if p["modo_stock"] in ("libre", "receta"):
        flash("Este producto no lleva stock propio: no requiere ajuste.", "warning")
        return redirect(url_for("productos"))

    volumen = p["modo_stock"] == "volumen"
    if volumen and tipo == "compra":
        # Compra de insumo: botellas × tamaño; el costo por ml se promedia con lo que había.
        botellas, tam, costo_botella = form_float("botellas"), form_float("tamano_ml"), form_float("costo_botella")
        if not botellas or not tam or botellas <= 0 or tam <= 0 or (costo_botella is not None and costo_botella < 0):
            flash("Indicá cuántas botellas y de cuántos ml es cada una.", "danger")
            return redirect(url_for("productos"))
        ml = botellas * tam
        costo_ml = p["costo"] if costo_botella is None else costo_botella / tam
        if costo_botella is not None:
            total = p["stock"] + ml
            costo_ml = (p["stock"] * p["costo"] + ml * costo_ml) / total if total > 0 else costo_ml
        db.execute("UPDATE productos SET stock=stock+?, costo=?, botella_ml=? WHERE id=?", (ml, costo_ml, tam, producto_id))
        db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,costo_unitario)
                      VALUES (?,'entrada',?,?,?)""",
                   (producto_id, ml, motivo or f"Compra: {botellas:g} × {tam:g} ml", costo_ml))
        db.commit()
        flash("Compra registrada. El costo por litro se recalculó con el promedio.", "success")
        return redirect(url_for("productos"))

    cantidad = form_float("cantidad")
    if cantidad is None or cantidad < 0:
        flash("Cantidad inválida.", "danger")
        return redirect(url_for("productos"))
    if volumen:
        # Los insumos se cargan en botellas (si ya se conoce el tamaño) o en litros y se guardan en ml.
        cantidad *= p["botella_ml"] if p["botella_ml"] and p["botella_ml"] > 0 else 1000

    if tipo == "entrada":
        nuevo = p["stock"] + cantidad
    elif tipo in ("salida", "perdida"):
        nuevo = p["stock"] - cantidad
        if nuevo < -1e-9:
            flash("No hay suficiente stock.", "danger")
            return redirect(url_for("productos"))
    else:
        nuevo = cantidad
        tipo = "ajuste"

    db.execute("UPDATE productos SET stock=? WHERE id=?", (max(0, nuevo), producto_id))
    cant_mov, costo_mov = cantidad, (p["costo"] if tipo == "perdida" else None)
    if tipo == "perdida" and p["modo_stock"] == "rendimiento":
        # Las pérdidas se muestran en unidad de venta (ej.: vasos), igual que las del evento.
        rend = p["rendimiento"] if p["rendimiento"] and p["rendimiento"] > 0 else 1
        cant_mov, costo_mov = cantidad * rend, p["costo"] / rend
    db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,costo_unitario)
                  VALUES (?,?,?,?,?)""", (producto_id, tipo, cant_mov, motivo, costo_mov))
    db.commit()

    msg = "Pérdida registrada correctamente." if tipo == "perdida" else "Stock actualizado."
    flash(msg, "warning" if tipo == "perdida" else "success")
    return redirect(url_for("productos"))


@app.route("/movimientos")
def movimientos():
    db = get_conn()
    mes = request.args.get("mes", datetime.datetime.now().strftime("%Y-%m"))
    inicio, fin = rango_mes(mes)
    movs = db.execute("""
        SELECT m.*, p.nombre as producto_nombre,
               CASE WHEN m.tipo IN ('venta','perdida') THEN p.unidad_venta ELSE p.unidad_stock END AS unidad,
               e.nombre as evento_nombre
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
        LEFT JOIN eventos e ON e.id = m.evento_id
        WHERE m.fecha_hora BETWEEN ? AND ?
        ORDER BY m.fecha_hora DESC, m.id DESC
    """, (inicio, fin)).fetchall()
    return render_template("movimientos.html", movimientos=movs, mes=mes)


@app.route("/caja")
def caja():
    db = get_conn()
    gastos = db.execute("""
        SELECT g.*, e.nombre AS evento_nombre
        FROM gastos g
        LEFT JOIN eventos e ON e.id=g.evento_id
        ORDER BY g.fecha_hora DESC, g.id DESC
    """).fetchall()
    t = totales_caja(db)
    ajustes = db.execute("SELECT * FROM ajustes_caja ORDER BY fecha_hora DESC, id DESC").fetchall()
    eventos_lista = db.execute("SELECT * FROM eventos ORDER BY fecha DESC, id DESC").fetchall()
    return render_template("caja.html", gastos=gastos, total_recaudado=t["recaudado"],
                           total_bonos=t["bonos"], total_gastos=t["gastos"], total_ajustes=t["ajustes"],
                           disponible=t["disponible"], ajustes=ajustes, eventos=eventos_lista)


def totales_caja(db):
    """Cuentas de la caja (las usan el inicio, la caja y el Excel): ventas + bonos − gastos ± ajustes manuales."""
    t = {
        "recaudado": db.execute("SELECT COALESCE(SUM(total),0) FROM ventas").fetchone()[0],
        "bonos": db.execute("SELECT COALESCE(SUM(bono_rebelion),0) FROM eventos").fetchone()[0],
        "gastos": db.execute("SELECT COALESCE(SUM(monto),0) FROM gastos").fetchone()[0],
        "ajustes": db.execute("SELECT COALESCE(SUM(monto),0) FROM ajustes_caja").fetchone()[0],
    }
    t["disponible"] = t["recaudado"] + t["bonos"] - t["gastos"] + t["ajustes"]
    return t


ETIQUETAS_AJUSTE = {"ingreso": "Ingreso", "egreso": "Egreso", "arqueo": "Arqueo"}


@app.route("/caja/ajuste", methods=["POST"])
def nuevo_ajuste_caja():
    """Ingreso o egreso suelto (plata que entró o salió sin pasar por una venta ni un gasto de evento)."""
    tipo = request.form.get("tipo", "")
    monto = form_float("monto")
    motivo = request.form.get("motivo", "").strip()[:120]
    if tipo not in ("ingreso", "egreso") or monto is None or monto <= 0 or not motivo:
        flash("Elegí ingreso o egreso, un monto mayor a 0 y escribí el motivo.", "danger")
        return redirect(url_for("caja") + "#ajustes")
    db = get_conn()
    db.execute("INSERT INTO ajustes_caja(tipo,monto,motivo,usuario) VALUES(?,?,?,?)",
               (tipo, monto if tipo == "ingreso" else -monto, motivo, session.get("nombre", "")))
    db.commit()
    flash(f"{ETIQUETAS_AJUSTE[tipo]} de la caja registrado.", "success")
    return redirect(url_for("caja") + "#ajustes")


@app.route("/caja/arqueo", methods=["POST"])
def arqueo_caja():
    """Arqueo: se cuenta lo que hay de verdad y la diferencia con lo que dice el sistema queda como ajuste.
    La diferencia se calcula acá con la caja del momento, no con lo que muestra la pantalla."""
    contado = form_float("contado")
    nota = request.form.get("motivo", "").strip()[:120]
    if contado is None or contado < 0:
        flash("Escribí cuánto hay realmente en la caja (0 o más).", "danger")
        return redirect(url_for("caja") + "#arqueo")
    db = get_conn()
    esperado = round(totales_caja(db)["disponible"], 2)
    diferencia = round(contado - esperado, 2)
    db.execute("INSERT INTO ajustes_caja(tipo,monto,motivo,usuario,esperado,contado) VALUES('arqueo',?,?,?,?,?)",
               (diferencia, nota, session.get("nombre", ""), esperado, contado))
    db.commit()
    if abs(diferencia) < 0.005:
        flash("Arqueo registrado: la caja coincide, no hubo diferencia.", "success")
    else:
        flash(f"Arqueo registrado: {'sobraban' if diferencia > 0 else 'faltaban'} {abs(diferencia):,.2f} y la caja quedó en {contado:,.2f}.".replace(",", "X").replace(".", ",").replace("X", "."), "success")
    return redirect(url_for("caja") + "#ajustes")


@app.route("/caja/ajuste/<int:ajuste_id>/eliminar", methods=["POST"])
def eliminar_ajuste_caja(ajuste_id):
    db = get_conn()
    db.execute("DELETE FROM ajustes_caja WHERE id=?", (ajuste_id,))
    db.commit()
    flash("Ajuste eliminado: la caja vuelve a calcularse sin él.", "success")
    return redirect(url_for("caja") + "#ajustes")


@app.route("/caja/gasto", methods=["POST"])
def nuevo_gasto():
    concepto = request.form.get("concepto", "").strip()
    categoria = request.form.get("categoria", "Otro").strip() or "Otro"
    monto = form_float("monto")
    evento_id = form_int("evento_id")
    notas = request.form.get("notas", "").strip()
    if not concepto or monto is None or monto <= 0:
        flash("Concepto y un monto mayor a 0 son obligatorios.", "danger")
        return redirect(url_for("caja"))
    db = get_conn()
    if evento_id:
        ev = db.execute("SELECT id FROM eventos WHERE id=?", (evento_id,)).fetchone()
        if not ev:
            evento_id = None
    db.execute("INSERT INTO gastos(concepto,categoria,monto,evento_id,notas) VALUES(?,?,?,?,?)",
               (concepto, categoria, monto, evento_id, notas))
    db.commit()
    flash("Gasto registrado correctamente.", "success")
    return redirect(url_for("caja"))


@app.route("/eventos/<int:evento_id>/gasto", methods=["POST"])
def nuevo_gasto_evento(evento_id):
    concepto = request.form.get("concepto", "").strip()
    categoria = request.form.get("categoria", "Otro").strip() or "Otro"
    monto = form_float("monto")
    notas = request.form.get("notas", "").strip()
    db = get_conn()
    evento = db.execute("SELECT id, estado FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    if not concepto or monto is None or monto <= 0:
        flash("Concepto y un monto mayor a 0 son obligatorios.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))
    db.execute("INSERT INTO gastos(concepto,categoria,monto,evento_id,notas) VALUES(?,?,?,?,?)",
               (concepto, categoria, monto, evento_id, notas))
    db.commit()
    flash("Gasto asociado al evento.", "success")
    return redirect(url_for("evento", evento_id=evento_id))


@app.route("/caja/gasto/<int:gasto_id>/editar", methods=["GET", "POST"])
def editar_gasto(gasto_id):
    db = get_conn()
    gasto = db.execute("SELECT * FROM gastos WHERE id=?", (gasto_id,)).fetchone()
    if not gasto:
        flash("Gasto no encontrado.", "danger")
        return redirect(url_for("caja"))
    volver = request.values.get("volver", "")
    if request.method == "POST":
        concepto = request.form.get("concepto", "").strip()
        categoria = request.form.get("categoria", "Otro").strip() or "Otro"
        monto = form_float("monto")
        evento_id = form_int("evento_id")
        notas = request.form.get("notas", "").strip()
        if not concepto or monto is None or monto <= 0:
            flash("Concepto y un monto mayor a 0 son obligatorios.", "danger")
        else:
            if evento_id and not db.execute("SELECT 1 FROM eventos WHERE id=?", (evento_id,)).fetchone():
                evento_id = None
            db.execute("UPDATE gastos SET concepto=?, categoria=?, monto=?, evento_id=?, notas=? WHERE id=?",
                       (concepto, categoria, monto, evento_id, notas, gasto_id))
            db.commit()
            flash("Gasto actualizado.", "success")
            if volver == "evento" and evento_id:
                return redirect(url_for("evento", evento_id=evento_id) + "#gastos")
            return redirect(url_for("caja"))
    eventos_lista = db.execute("SELECT * FROM eventos ORDER BY fecha DESC, id DESC").fetchall()
    return render_template("gasto_editar.html", gasto=gasto, eventos=eventos_lista, volver=volver)


@app.route("/caja/gasto/<int:gasto_id>/eliminar", methods=["POST"])
def eliminar_gasto(gasto_id):
    db = get_conn()
    gasto = db.execute("SELECT evento_id FROM gastos WHERE id=?", (gasto_id,)).fetchone()
    if not gasto:
        flash("Gasto no encontrado.", "danger")
        return redirect(url_for("caja"))
    db.execute("DELETE FROM gastos WHERE id=?", (gasto_id,))
    db.commit()
    flash("Gasto eliminado.", "success")
    if request.form.get("volver") == "evento" and gasto["evento_id"]:
        return redirect(url_for("evento", evento_id=gasto["evento_id"]) + "#gastos")
    return redirect(url_for("caja"))


@app.route("/eventos")
def eventos():
    db = get_conn()
    vigente = db.execute("""
        SELECT e.*, COALESCE(SUM(v.total),0) recaudacion
        FROM eventos e
        LEFT JOIN ventas v ON v.evento_id=e.id
        WHERE e.estado='abierto'
        GROUP BY e.id
        ORDER BY e.fecha DESC,e.id DESC
        LIMIT 1
    """).fetchone()
    historial = db.execute("""
        SELECT e.*,COALESCE(SUM(v.total),0) recaudacion
        FROM eventos e LEFT JOIN ventas v ON v.evento_id=e.id
        WHERE e.estado='cerrado'
        GROUP BY e.id ORDER BY e.fecha DESC,e.id DESC
    """).fetchall()
    return render_template("eventos.html", evento=vigente, eventos=historial, hoy=datetime.datetime.now().strftime("%Y-%m-%d"))


def eliminar_evento_db(db, evento_id, devolver_stock):
    """Borra un evento con todo lo suyo (ventas, gastos, responsables, movimientos). Con `devolver_stock`
    el stock vuelve a donde estaba antes de las ventas y pérdidas del evento. Sirve para eventos de prueba."""
    ventas = [r["id"] for r in db.execute("SELECT id FROM ventas WHERE evento_id=?", (evento_id,)).fetchall()]
    if devolver_stock:
        for vid in ventas:
            anular_venta_db(db, vid, "Evento eliminado", forzar=True)
        for m in db.execute("SELECT * FROM movimientos WHERE evento_id=? AND venta_id IS NULL", (evento_id,)).fetchall():
            p = db.execute("SELECT * FROM productos WHERE id=?", (m["producto_id"],)).fetchone()
            if not p:
                continue
            if m["tipo"] == "salida" and (m["motivo"] or "").startswith("Pérdida de receta"):
                db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (m["cantidad"], p["id"]))   # insumo en ml
            elif m["tipo"] == "perdida":
                if p["modo_stock"] == "exacto":
                    db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (m["cantidad"], p["id"]))
                elif p["modo_stock"] == "rendimiento":
                    rend = p["rendimiento"] if p["rendimiento"] and p["rendimiento"] > 0 else 1
                    db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (m["cantidad"] / rend, p["id"]))
    else:
        db.execute("DELETE FROM venta_items WHERE venta_id IN (SELECT id FROM ventas WHERE evento_id=?)", (evento_id,))
        db.execute("DELETE FROM ventas WHERE evento_id=?", (evento_id,))
    db.execute("DELETE FROM venta_items_anulados WHERE venta_id IN (SELECT id FROM ventas_anuladas WHERE evento_id=?)", (evento_id,))
    db.execute("DELETE FROM ventas_anuladas WHERE evento_id=?", (evento_id,))
    db.execute("DELETE FROM movimientos WHERE evento_id=?", (evento_id,))
    db.execute("DELETE FROM gastos WHERE evento_id=?", (evento_id,))
    db.execute("DELETE FROM evento_responsables WHERE evento_id=?", (evento_id,))
    db.execute("DELETE FROM eventos WHERE id=?", (evento_id,))


@app.route("/eventos/<int:evento_id>/eliminar", methods=["GET", "POST"])
def eliminar_evento(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        flash("Evento no encontrado.", "danger")
        return redirect(url_for("eventos"))
    if request.method == "POST":
        try:
            backups.hacer("antes-de-eliminar-evento")   # copia de seguridad por si fue un error
        except Exception:
            pass
        nombre = evento["nombre"]
        eliminar_evento_db(db, evento_id, request.form.get("devolver_stock") == "1")
        db.commit()
        flash(f"Evento «{nombre}» eliminado: ya no suma en la caja ni en los reportes.", "success")
        return redirect(url_for("eventos"))
    resumen = {
        "ventas": db.execute("SELECT COUNT(*), COALESCE(SUM(total),0) FROM ventas WHERE evento_id=?", (evento_id,)).fetchone(),
        "anuladas": db.execute("SELECT COUNT(*) FROM ventas_anuladas WHERE evento_id=?", (evento_id,)).fetchone()[0],
        "gastos": db.execute("SELECT COUNT(*), COALESCE(SUM(monto),0) FROM gastos WHERE evento_id=?", (evento_id,)).fetchone(),
        "perdidas": db.execute("SELECT COUNT(*) FROM movimientos WHERE evento_id=? AND tipo='perdida'", (evento_id,)).fetchone()[0],
    }
    return render_template("evento_eliminar.html", evento=evento, r=resumen)


@app.route("/eventos/nuevo", methods=["POST"])
def nuevo_evento():
    nombre = request.form.get("nombre", "").strip()
    fecha = request.form.get("fecha", "").strip()
    notas = request.form.get("notas", "").strip()
    nombres = request.form.getlist("responsable_nombre")
    roles = request.form.getlist("responsable_rol")
    inicios = request.form.getlist("responsable_inicio")
    fines = request.form.getlist("responsable_fin")
    notas_resp = request.form.getlist("responsable_notas")

    if not nombre or not fecha:
        flash("Nombre y fecha son obligatorios.", "danger")
        return redirect(url_for("eventos"))

    filas_resp = []
    for i, raw_nombre in enumerate(nombres):
        n = raw_nombre.strip()
        if not n:
            continue
        rol = roles[i].strip() if i < len(roles) and roles[i].strip() else "General"
        if rol not in ("General", "Caja", "Cocina"):
            rol = "General"
        inicio = inicios[i].strip() if i < len(inicios) else ""
        fin = fines[i].strip() if i < len(fines) else ""
        nota = notas_resp[i].strip() if i < len(notas_resp) else ""
        if bool(inicio) != bool(fin):
            flash(f"Completá inicio y fin del turno de {n} o dejalos ambos vacíos.", "danger")
            return redirect(url_for("eventos"))
        filas_resp.append((n, rol, inicio, fin, nota))

    if not filas_resp:
        flash("Cada evento debe tener al menos un responsable.", "danger")
        return redirect(url_for("eventos"))

    db = get_conn()
    vigente = db.execute("SELECT id FROM eventos WHERE estado='abierto' LIMIT 1").fetchone()
    if vigente:
        flash("Ya hay un evento vigente. Cerralo antes de crear otro.", "danger")
        return redirect(url_for("eventos"))
    cur = db.execute("INSERT INTO eventos(nombre,fecha,notas,bono_rebelion) VALUES(?,?,?,0)",
                     (nombre, fecha, notas))
    evento_id = cur.lastrowid
    db.executemany("""INSERT INTO evento_responsables(evento_id,nombre,rol,hora_inicio,hora_fin,notas)
                      VALUES(?,?,?,?,?,?)""",
                   [(evento_id, n, r, hi, hf, no) for n, r, hi, hf, no in filas_resp])
    db.commit()
    flash("Evento creado con sus responsables. El bono se carga al cerrar el evento.", "success")
    return redirect(url_for("evento", evento_id=evento_id))


@app.route("/eventos/<int:evento_id>")
def evento(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404

    if not session.get("es_admin", False):
        return evento_invitado(db, evento)

    ventas = db.execute("SELECT * FROM ventas WHERE evento_id=? ORDER BY id DESC", (evento_id,)).fetchall()

    pv = db.execute("""SELECT p.nombre,p.unidad,SUM(vi.cantidad) cantidad,
                     SUM(vi.cantidad*vi.precio_unitario) total,
                     SUM(vi.cantidad*(vi.precio_unitario-vi.costo_unitario)) margen
                     FROM venta_items vi JOIN ventas v ON v.id=vi.venta_id
                     JOIN productos p ON p.id=vi.producto_id
                     WHERE v.evento_id=? GROUP BY p.id ORDER BY total DESC""", (evento_id,)).fetchall()

    recaudacion = sum(v["total"] for v in ventas)
    margen_ventas = sum(p["margen"] for p in pv)

    efectivo = sum(v["total"] for v in ventas if v["medio_pago"] == "efectivo")
    transferencia = sum(v["total"] for v in ventas if v["medio_pago"] == "transferencia")

    perdidas_evento = db.execute("""
        SELECT m.*, p.nombre as producto_nombre, p.unidad,
               (m.cantidad * COALESCE(m.costo_unitario, p.costo)) as costo_total
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
        WHERE m.evento_id = ? AND m.tipo = 'perdida'
        ORDER BY m.id DESC
    """, (evento_id,)).fetchall()

    valor_total_perdidas = sum(p["costo_total"] for p in perdidas_evento)
    gastos_evento = db.execute("""
        SELECT * FROM gastos WHERE evento_id=? ORDER BY fecha_hora DESC, id DESC
    """, (evento_id,)).fetchall()
    total_gastos_evento = sum(g["monto"] for g in gastos_evento)
    margen = margen_ventas - valor_total_perdidas
    resultado_evento = margen + (evento["bono_rebelion"] or 0) - total_gastos_evento
    caja_evento = recaudacion + (evento["bono_rebelion"] or 0) - total_gastos_evento
    responsables = db.execute("""
        SELECT * FROM evento_responsables
        WHERE evento_id=?
        ORDER BY CASE rol WHEN 'Caja' THEN 1 WHEN 'Cocina' THEN 2 ELSE 3 END, hora_inicio, id
    """, (evento_id,)).fetchall()

    sc = db.execute("""SELECT COUNT(DISTINCT v.id) n, COALESCE(SUM(vi.cantidad*vi.costo_unitario),0) costo
                       FROM ventas v LEFT JOIN venta_items vi ON vi.venta_id=v.id
                       WHERE v.evento_id=? AND v.medio_pago='sin_cargo'""", (evento_id,)).fetchone()
    return render_template("evento.html", evento=evento, ventas=ventas, sin_cargo=sc,
                           productos_vendidos=pv, recaudacion=recaudacion, margen=margen,
                           efectivo=efectivo, transferencia=transferencia,
                           perdidas_evento=perdidas_evento, valor_total_perdidas=valor_total_perdidas,
                           gastos_evento=gastos_evento, total_gastos_evento=total_gastos_evento,
                           caja_evento=caja_evento, resultado_evento=resultado_evento,
                           responsables=responsables)


def evento_invitado(db, evento):
    """Vista del evento para invitados: responsables y unidades vendidas, sin importes."""
    pv = db.execute("""SELECT p.nombre, p.unidad_venta AS unidad, SUM(vi.cantidad) cantidad
                     FROM venta_items vi JOIN ventas v ON v.id=vi.venta_id
                     JOIN productos p ON p.id=vi.producto_id
                     WHERE v.evento_id=? GROUP BY p.id ORDER BY cantidad DESC""", (evento["id"],)).fetchall()
    responsables = db.execute("""
        SELECT * FROM evento_responsables WHERE evento_id=?
        ORDER BY CASE rol WHEN 'Caja' THEN 1 WHEN 'Cocina' THEN 2 ELSE 3 END, hora_inicio, id
    """, (evento["id"],)).fetchall()
    return render_template("evento_invitado.html", evento=evento, productos_vendidos=pv,
                           responsables=responsables)


@app.route("/eventos/<int:evento_id>/ticket")
def ticket_evento(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    ventas = db.execute("SELECT * FROM ventas WHERE evento_id=? ORDER BY id ASC", (evento_id,)).fetchall()
    items = db.execute("""SELECT p.nombre, p.unidad_venta unidad, SUM(vi.cantidad) cantidad,
                         SUM(vi.cantidad*vi.precio_unitario) total
                         FROM venta_items vi JOIN ventas v ON v.id=vi.venta_id
                         JOIN productos p ON p.id=vi.producto_id
                         WHERE v.evento_id=? GROUP BY p.id ORDER BY total DESC""", (evento_id,)).fetchall()
    gastos = db.execute("SELECT * FROM gastos WHERE evento_id=? ORDER BY fecha_hora ASC, id ASC", (evento_id,)).fetchall()
    perdidas = db.execute("""SELECT COALESCE(SUM(m.cantidad*COALESCE(m.costo_unitario,p.costo)),0)
                            FROM movimientos m JOIN productos p ON p.id=m.producto_id
                            WHERE m.evento_id=? AND m.tipo='perdida'""", (evento_id,)).fetchone()[0]
    recaudacion = sum(v["total"] for v in ventas)
    total_gastos = sum(g["monto"] for g in gastos)
    bono = evento["bono_rebelion"] or 0
    resultado = recaudacion - perdidas - total_gastos + bono
    efectivo = sum(v["total"] for v in ventas if v["medio_pago"] == "efectivo")
    transferencia = sum(v["total"] for v in ventas if v["medio_pago"] == "transferencia")
    sc = db.execute("""SELECT COUNT(DISTINCT v.id) n, COALESCE(SUM(vi.cantidad*vi.costo_unitario),0) costo
                       FROM ventas v LEFT JOIN venta_items vi ON vi.venta_id=v.id
                       WHERE v.evento_id=? AND v.medio_pago='sin_cargo'""", (evento_id,)).fetchone()
    return render_template("ticket_evento.html", textos=textos_ticket(), evento=evento, items=items, gastos=gastos, sin_cargo=sc,
                           recaudacion=recaudacion, total_gastos=total_gastos, perdidas=perdidas,
                           bono=bono, resultado=resultado, efectivo=efectivo, transferencia=transferencia,
                           ventas=ventas)


@app.route("/eventos/<int:evento_id>/responsables", methods=["POST"])
def agregar_responsable(evento_id):
    nombre = request.form.get("nombre", "").strip()
    rol = request.form.get("rol", "General").strip()
    hora_inicio = request.form.get("hora_inicio", "").strip()
    hora_fin = request.form.get("hora_fin", "").strip()
    notas = request.form.get("notas", "").strip()
    if rol not in ("General", "Caja", "Cocina"):
        rol = "General"
    if not nombre:
        flash("El nombre del responsable es obligatorio.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))
    if bool(hora_inicio) != bool(hora_fin):
        flash("Completá inicio y fin del turno o dejalos ambos vacíos.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))
    db = get_conn()
    evento = db.execute("SELECT id FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    db.execute("""INSERT INTO evento_responsables(evento_id,nombre,rol,hora_inicio,hora_fin,notas)
                  VALUES(?,?,?,?,?,?)""", (evento_id,nombre,rol,hora_inicio,hora_fin,notas))
    db.commit()
    flash("Responsable agregado al evento.", "success")
    return redirect(url_for("evento", evento_id=evento_id))


@app.route("/eventos/<int:evento_id>/responsables/<int:responsable_id>/eliminar", methods=["POST"])
def eliminar_responsable(evento_id, responsable_id):
    db = get_conn()
    db.execute("DELETE FROM evento_responsables WHERE id=? AND evento_id=?", (responsable_id, evento_id))
    db.commit()
    flash("Responsable eliminado.", "success")
    return redirect(url_for("evento", evento_id=evento_id))


@app.route("/eventos/<int:evento_id>/bono", methods=["POST"])
def actualizar_bono(evento_id):
    bono = form_float("bono_rebelion")
    if bono is None or bono < 0:
        flash("El bono debe ser un valor igual o mayor a 0.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))
    db = get_conn()
    evento = db.execute("SELECT id, estado FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    if evento["estado"] != "cerrado":
        flash("El bono se registra únicamente al cerrar el evento.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))
    db.execute("UPDATE eventos SET bono_rebelion=? WHERE id=?", (bono, evento_id))
    db.commit()
    flash("Bono Rebelión de cierre actualizado.", "success")
    return redirect(url_for("evento", evento_id=evento_id))


@app.route("/eventos/<int:evento_id>/venta", methods=["GET", "POST"])
def nueva_venta(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    if evento["estado"] != "abierto":
        flash("El evento está cerrado y ya no admite nuevas ventas.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))

    if request.method == "POST":
        producto_ids = request.form.getlist("producto_id")
        cantidades = request.form.getlist("cantidad")
        medio = request.form.get("medio_pago", "transferencia")
        if medio not in ("efectivo", "transferencia", "sin_cargo"):
            medio = "transferencia"
        sin_cargo = medio == "sin_cargo"
        # Una venta sin cargo solo se registra si se confirmó en pantalla (para que no pase sin querer).
        if sin_cargo and request.form.get("confirmo_sin_cargo") != "1":
            flash("La venta sin cargo no se registró: faltó confirmarla.", "danger")
            return redirect(request.url)

        cantidades_por_producto = {}
        for raw_id, raw_cantidad in zip(producto_ids, cantidades):
            try:
                producto_id = int(raw_id)
                cantidad = int(float(raw_cantidad))
            except (TypeError, ValueError):
                flash("Hay un producto o cantidad inválida.", "danger")
                return redirect(request.url)
            if cantidad <= 0:
                continue
            cantidades_por_producto[producto_id] = cantidades_por_producto.get(producto_id, 0) + cantidad

        if not cantidades_por_producto:
            flash("Agregá al menos un producto a la venta.", "danger")
            return redirect(request.url)

        productos_seleccionados = []
        for producto_id, cantidad in cantidades_por_producto.items():
            p = db.execute("SELECT * FROM productos WHERE id=? AND activo=1", (producto_id,)).fetchone()
            if not p or p["modo_stock"] == "volumen" or not p["vendible"]:
                flash("Producto inexistente.", "danger")
                return redirect(request.url)

            rendimiento = p["rendimiento"] if p["rendimiento"] and p["rendimiento"] > 0 else 1
            detalle = None
            if p["modo_stock"] == "libre":
                stock_consumido, costo_venta = 0, p["costo"]
            elif p["modo_stock"] == "receta":
                detalle = detalle_receta(db, p)
                if not detalle["items"] or cantidad > detalle["disponible"]:
                    flash(f"Disponibilidad insuficiente para {p['nombre']}: alcanza para {detalle['disponible']} vasos.", "danger")
                    return redirect(request.url)
                stock_consumido, costo_venta = 0, detalle["costo_vaso"]
            elif p["modo_stock"] == "rendimiento":
                disponible_venta = p["stock"] * rendimiento
                if cantidad > disponible_venta + 1e-9:
                    flash(f"Disponibilidad insuficiente para {p['nombre']}: quedan aproximadamente {disponible_venta:.0f} {p['unidad_venta']}.", "danger")
                    return redirect(request.url)
                stock_consumido = cantidad / rendimiento
                costo_venta = p["costo"] / rendimiento
            else:
                if p["stock"] < cantidad:
                    flash(f"Stock insuficiente para {p['nombre']}.", "danger")
                    return redirect(request.url)
                stock_consumido, costo_venta = cantidad, p["costo"]

            productos_seleccionados.append((p, cantidad, stock_consumido, costo_venta, detalle))

        # Dos recetas pueden usar el mismo insumo: se verifica el consumo conjunto.
        gasto_insumo = {}
        for p, cantidad, _, _, detalle in productos_seleccionados:
            for it in (detalle["items"] if detalle else []):
                gasto_insumo[it["insumo_id"]] = gasto_insumo.get(it["insumo_id"], 0) + it["ml"] * cantidad
                if gasto_insumo[it["insumo_id"]] > it["stock"] + 1e-6:
                    flash(f"No alcanza {it['nombre']} para todo lo pedido.", "danger")
                    return redirect(request.url)

        total = 0 if sin_cargo else sum(cantidad * p["precio"] for p, cantidad, _, _, _ in productos_seleccionados)
        cur = db.execute("INSERT INTO ventas(evento_id,medio_pago,total,usuario) VALUES(?,?,?,?)",
                         (evento_id, medio, total, session.get("nombre", "")))
        venta_id = cur.lastrowid

        for p, cantidad, stock_consumido, costo_venta, detalle in productos_seleccionados:
            # El costo queda congelado por unidad de venta (vaso, unidad…), así los
            # balances viejos no cambian cuando después cambia el costo del producto.
            db.execute("""INSERT INTO venta_items
                (venta_id,producto_id,cantidad,costo_unitario,precio_unitario)
                VALUES(?,?,?,?,?)""", (venta_id, p["id"], cantidad, costo_venta, 0 if sin_cargo else p["precio"]))
            if p["modo_stock"] in ("exacto", "rendimiento"):
                db.execute("UPDATE productos SET stock=stock-? WHERE id=?", (stock_consumido, p["id"]))
            if detalle:
                consumir_receta(db, p, cantidad, detalle, "Receta", evento_id, venta_id)
            db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,evento_id,costo_unitario,venta_id)
                         VALUES (?,'venta',?,'Venta en evento',?,?,?)""",
                       (p["id"], cantidad, evento_id, costo_venta, venta_id))
        db.commit()
        flash("Venta registrada correctamente.", "success")
        # Se vuelve a la pantalla de venta (operaciones en cadena) y esa pantalla imprime
        # sola, sin abrir la pestaña del ticket.
        return redirect(url_for("nueva_venta", evento_id=evento_id, imprimir=venta_id))

    productos = []
    # Más vendidos (últimos 60 días) primero; los que no tuvieron ventas, por nombre.
    for p in db.execute("""SELECT p.*, COALESCE((SELECT SUM(vi.cantidad) FROM venta_items vi
                              JOIN ventas v ON v.id=vi.venta_id
                              WHERE vi.producto_id=p.id AND v.fecha_hora >= datetime('now','-60 days')),0) AS usos
                           FROM productos p WHERE p.activo=1 AND p.modo_stock!='volumen' AND p.vendible=1
                           ORDER BY usos DESC, p.nombre COLLATE NOCASE""").fetchall():
        if p["modo_stock"] == "libre":
            disponible = None
        elif p["modo_stock"] == "receta":
            disponible = detalle_receta(db, p)["disponible"]
        else:
            disponible = int(((p["stock"] or 0) * (p["rendimiento"] or 1)) + 1e-9)
        productos.append({"p": p, "disponible": disponible})
    return render_template("venta.html", evento=evento, productos=productos)


def _centrar(texto, ancho):
    return [linea.center(ancho).rstrip() for t in str(texto).split("\n") if t.strip()
            for linea in textwrap.wrap(t.strip(), ancho)]


def _fila(izq, der, ancho):
    """Texto a la izquierda y valor pegado a la derecha, en un renglón de `ancho` caracteres."""
    lugar = max(ancho - len(der) - 1, 8)
    partes = textwrap.wrap(izq, lugar) or [""]
    lineas = partes[:-1]
    lineas.append(partes[-1].ljust(ancho - len(der)) + der)
    return lineas


def ticket_venta_texto(textos, venta, items, ancho):
    """Comprobante armado como texto monoespaciado: se imprime bien aunque el servicio de
    impresión ignore los estilos (quedaría todo pegado)."""
    raya = "-" * ancho
    L = _centrar(textos["venta_titulo"], ancho)
    if textos.get("venta_extra_inicio"):
        L += _centrar(textos["venta_extra_inicio"], ancho)
    L += _centrar(f"{venta['evento_nombre']}\n{venta['fecha_hora']}\nTicket #{venta['id']}", ancho)
    L.append(raya)
    for i in items:
        L += _fila(f"{int_fmt(i['cantidad'])} {i['unidad']} {i['nombre']}", money(i["total"]), ancho)
    L.append(raya)
    L += _fila("TOTAL", money(venta["total"]), ancho)
    L += _fila("Pago", etiqueta_pago(venta["medio_pago"]), ancho)
    L.append(raya)
    L += _centrar(textos["venta_pie"], ancho)
    if textos.get("venta_extra_pie"):
        L += _centrar(textos["venta_extra_pie"], ancho)
    if textos["contacto"]:
        L += _centrar(textos["contacto"], ancho)
    return "\n".join(L)


def anular_venta_db(db, venta_id, motivo="", forzar=False):
    """Devuelve el stock de una venta y la pasa a 'ventas_anuladas' (queda el registro, pero ya no
    suma en balances ni en reportes). Devuelve (ok, mensaje)."""
    venta = db.execute("SELECT * FROM ventas WHERE id=?", (venta_id,)).fetchone()
    if not venta:
        return False, "La venta no existe o ya estaba anulada."
    evento = db.execute("SELECT estado FROM eventos WHERE id=?", (venta["evento_id"],)).fetchone()
    if not forzar and (not evento or evento["estado"] != "abierto"):
        return False, "El evento ya está cerrado: no se pueden anular sus ventas."
    items = db.execute("SELECT * FROM venta_items WHERE venta_id=?", (venta_id,)).fetchall()
    ligados = db.execute("SELECT * FROM movimientos WHERE venta_id=?", (venta_id,)).fetchall()
    consumos = [m for m in ligados if m["tipo"] == "salida"]
    for it in items:
        p = db.execute("SELECT * FROM productos WHERE id=?", (it["producto_id"],)).fetchone()
        if not p:
            continue
        if p["modo_stock"] == "exacto":
            db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (it["cantidad"], p["id"]))
        elif p["modo_stock"] == "rendimiento":
            rend = p["rendimiento"] if p["rendimiento"] and p["rendimiento"] > 0 else 1
            db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (it["cantidad"] / rend, p["id"]))
        elif p["modo_stock"] == "receta" and not consumos:
            # Venta anterior a que los movimientos quedaran ligados: se recalcula con la receta actual.
            for ing in detalle_receta(db, p)["items"]:
                db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (ing["ml"] * it["cantidad"], ing["insumo_id"]))
    for m in consumos:
        db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (m["cantidad"], m["producto_id"]))
    if ligados:
        db.execute("DELETE FROM movimientos WHERE venta_id=?", (venta_id,))
    else:
        for it in items:
            db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,evento_id)
                          VALUES (?,'entrada',?,?,?)""", (it["producto_id"], it["cantidad"], f"Venta #{venta_id} anulada", venta["evento_id"]))
    db.execute("""INSERT INTO ventas_anuladas(id,evento_id,fecha_hora,medio_pago,total,motivo,usuario)
                  VALUES (?,?,?,?,?,?,?)""", (venta["id"], venta["evento_id"], venta["fecha_hora"], venta["medio_pago"],
                                              venta["total"], motivo, session.get("nombre", "")))
    db.execute("""INSERT INTO venta_items_anulados(venta_id,producto_id,cantidad,costo_unitario,precio_unitario)
                  SELECT venta_id,producto_id,cantidad,costo_unitario,precio_unitario FROM venta_items WHERE venta_id=?""", (venta_id,))
    db.execute("DELETE FROM venta_items WHERE venta_id=?", (venta_id,))
    db.execute("DELETE FROM ventas WHERE id=?", (venta_id,))
    return True, f"Venta #{venta_id} anulada: el stock volvió a su lugar."


@app.route("/ventas/<int:venta_id>/anular", methods=["POST"])
def anular_venta(venta_id):
    db = get_conn()
    venta = db.execute("SELECT * FROM ventas WHERE id=?", (venta_id,)).fetchone()
    evento_id = venta["evento_id"] if venta else None
    # Quien no es administrador solo puede anular ventas recientes (un error de carga).
    if venta and not session.get("es_admin", False):
        reciente = db.execute("SELECT 1 FROM ventas WHERE id=? AND fecha_hora >= datetime('now','-30 minutes')", (venta_id,)).fetchone()
        if not reciente:
            msg = "Pasaron más de 30 minutos: pedile a un administrador que la anule."
            if request.headers.get("X-Requested-With") == "fetch":
                return {"ok": False, "mensaje": msg}, 403
            flash(msg, "danger")
            return redirect(url_for("ventas_evento", evento_id=evento_id))
    ok, mensaje = anular_venta_db(db, venta_id, request.form.get("motivo", "").strip()[:120])
    if ok:
        db.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return {"ok": ok, "mensaje": mensaje}, (200 if ok else 400)
    flash(mensaje, "success" if ok else "danger")
    if evento_id:
        return redirect(url_for("ventas_evento", evento_id=evento_id))
    return redirect(url_for("index"))


@app.route("/eventos/<int:evento_id>/ventas")
def ventas_evento(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    ventas = db.execute("SELECT * FROM ventas WHERE evento_id=? ORDER BY id DESC LIMIT 100", (evento_id,)).fetchall()
    detalle = {}
    for v in ventas:
        detalle[v["id"]] = db.execute("""SELECT p.nombre,vi.cantidad FROM venta_items vi
                                         JOIN productos p ON p.id=vi.producto_id WHERE vi.venta_id=? ORDER BY vi.id""", (v["id"],)).fetchall()
    anuladas = db.execute("SELECT * FROM ventas_anuladas WHERE evento_id=? ORDER BY id DESC LIMIT 50", (evento_id,)).fetchall()
    return render_template("ventas_evento.html", evento=evento, ventas=ventas, detalle=detalle, anuladas=anuladas)


def _datos_venta(venta_id):
    db = get_conn()
    venta = db.execute("SELECT v.*,e.nombre evento_nombre,e.fecha evento_fecha FROM ventas v JOIN eventos e ON e.id=v.evento_id WHERE v.id=?", (venta_id,)).fetchone()
    if not venta:
        return None, None, None, None, 32
    items = db.execute("SELECT p.nombre,p.unidad_venta unidad,p.imprime,vi.cantidad,vi.precio_unitario,vi.cantidad*vi.precio_unitario total FROM venta_items vi JOIN productos p ON p.id=vi.producto_id WHERE vi.venta_id=? ORDER BY vi.id", (venta_id,)).fetchall()
    textos = textos_ticket()
    try:
        ancho = max(20, min(64, int(textos["ticket_cols"])))
    except ValueError:
        ancho = 32
    return venta, items, textos, ticket_venta_texto(textos, venta, items, ancho), ancho


def config_vale(textos):
    """Opciones del vale listas para el JavaScript (vale.js)."""
    def num(clave, minimo, maximo):
        try:
            return max(minimo, min(maximo, int(textos[clave])))
        except (ValueError, TypeError):
            return int(TICKET_DEFAULTS[clave])
    return {
        "fuente": VALE_FUENTES.get(textos["vale_fuente"], VALE_FUENTES["sans"])[1],
        "tamano": num("vale_tamano", 20, 140),
        "tamano_evento": num("vale_tamano_evento", 12, 80),
        "tamano_lista": num("vale_tamano_lista", 16, 70),
        "formato": "unidad" if textos["vale_formato"] == "unidad" else "unico",
        "negrita": textos["vale_negrita"] == "1",
        "mayusculas": textos["vale_mayusculas"] == "1",
        "evento": textos["vale_evento"] == "1",
        "pie": textos["vale_pie"],
        "logo": textos["ticket_logo"] == "1",
        "logo_mm": num("ticket_logo_width", 15, 48),
        "fondo": textos["ticket_fondo"] == "1",
        "fondo_contraste": num("ticket_fondo_contraste", 50, 300),
        "fondo_claridad": num("ticket_fondo_claridad", 0, 95),
    }


def lista_vales(textos, venta, items):
    """Vales de una venta. Por defecto UNO solo con la lista de productos (2 × Fernet, 1 × Pizza), que gasta
    menos papel; con el formato "unidad", un vale por cada unidad (3 cervezas = 3 vales).
    Los productos marcados "No se imprime" no entran."""
    imprimibles = [i for i in items if i["imprime"]]
    if not imprimibles:
        return []
    if textos["vale_formato"] == "unidad":
        vales = []
        for i in imprimibles:
            for _ in range(min(max(1, int(round(i["cantidad"]))), 60)):
                vales.append({"evento": venta["evento_nombre"], "item": i["nombre"]})
        return vales[:150]
    return [{"evento": venta["evento_nombre"],
             "items": [{"n": int_fmt(i["cantidad"]), "nombre": i["nombre"]} for i in imprimibles]}]


@app.route("/ventas/<int:venta_id>/ticket")
def ticket_venta(venta_id):
    venta, items, textos, texto, ancho = _datos_venta(venta_id)
    if not venta:
        return "Venta no encontrada", 404
    return render_template("ticket_venta.html", textos=textos, venta=venta, items=items, ancho=ancho, texto=texto,
                           vale=config_vale(textos), vales=lista_vales(textos, venta, items))


@app.route("/ventas/<int:venta_id>/imprimir.json")
def venta_impresion(venta_id):
    """Datos para imprimir una venta sin abrir la pestaña del ticket."""
    venta, items, textos, texto, ancho = _datos_venta(venta_id)
    if not venta:
        return {"error": "Venta no encontrada"}, 404
    return {"modo": textos["ticket_modo"], "texto": texto, "fs": round(175 / (0.6 * ancho), 1),
            "vale": config_vale(textos), "vales": lista_vales(textos, venta, items),
            "imprimir": any(i["imprime"] for i in items),
            "logo_url": ticket_logo_url(), "cols": ancho}


@app.route("/eventos/<int:evento_id>/perdida", methods=["GET", "POST"])
def nueva_perdida(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    if evento["estado"] != "abierto":
        flash("El evento está cerrado y ya no admite nuevas pérdidas.", "danger")
        return redirect(url_for("evento", evento_id=evento_id))

    if request.method == "POST":
        producto_id = form_int("producto_id")
        cantidad = form_int("cantidad")
        motivo = request.form.get("motivo", "").strip()
        if producto_id is None or cantidad is None or cantidad <= 0 or not motivo:
            flash("Producto, cantidad y motivo son obligatorios.", "danger")
            return redirect(request.url)

        p = db.execute("SELECT * FROM productos WHERE id=? AND activo=1", (producto_id,)).fetchone()
        if not p:
            flash("Producto inexistente.", "danger")
            return redirect(request.url)

        if p["modo_stock"] == "libre":
            flash("Los productos de disponibilidad libre no requieren registrar pérdidas de stock.", "warning")
            return redirect(request.url)

        if p["modo_stock"] == "receta":
            detalle = detalle_receta(db, p)
            if not detalle["items"] or cantidad > detalle["disponible"]:
                flash(f"No hay suficiente disponibilidad de {p['nombre']} (alcanza para {detalle['disponible']}).", "danger")
                return redirect(request.url)
            consumir_receta(db, p, cantidad, detalle, "Pérdida de receta", evento_id)
            costo_venta = detalle["costo_vaso"]
        else:
            rendimiento = p["rendimiento"] if p["rendimiento"] and p["rendimiento"] > 0 else 1
            es_rendimiento = p["modo_stock"] == "rendimiento"
            stock_consumido = cantidad / rendimiento if es_rendimiento else cantidad
            costo_venta = (p["costo"] / rendimiento) if es_rendimiento else p["costo"]
            if p["stock"] < stock_consumido - 1e-9:
                flash(f"No hay suficiente disponibilidad de {p['nombre']}.", "danger")
                return redirect(request.url)
            db.execute("UPDATE productos SET stock=stock-? WHERE id=?", (stock_consumido, producto_id))
        # Se guarda la cantidad en unidad de venta (ej.: vasos) y el costo por esa unidad:
        # el total en pesos de la pérdida es cantidad × costo.
        db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,evento_id,costo_unitario)
                      VALUES (?,'perdida',?,?,?,?)""",
                   (producto_id, cantidad, motivo, evento_id, costo_venta))
        db.commit()
        flash("Pérdida registrada. Su costo se descuenta del resultado del evento.", "warning")
        return redirect(url_for("evento", evento_id=evento_id))

    productos = []
    for p in db.execute("SELECT * FROM productos WHERE activo=1 AND modo_stock!='libre' ORDER BY nombre").fetchall():
        if p["modo_stock"] == "receta":
            quedan = detalle_receta(db, p)["disponible"]
        elif p["modo_stock"] == "volumen":
            quedan = p["stock"]
        else:
            quedan = p["stock"] * p["rendimiento"]
        productos.append({"p": p, "quedan": quedan})
    return render_template("perdida_form.html", evento=evento, productos=productos)


@app.route("/eventos/<int:evento_id>/cerrar", methods=["POST"])
def cerrar_evento(evento_id):
    db = get_conn()
    evento = db.execute("SELECT id, estado FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404
    if evento["estado"] == "cerrado":
        flash("El evento ya estaba cerrado.", "warning")
    else:
        bono = form_float("bono_rebelion", 0)
        if bono is None or bono < 0:
            flash("El Bono Rebelión debe ser un valor igual o mayor a cero.", "danger")
            return redirect(url_for("evento", evento_id=evento_id))
        db.execute("UPDATE eventos SET estado='cerrado', bono_rebelion=? WHERE id=?", (bono, evento_id))
        db.commit()
        try:
            backups.hacer("evento")
        except Exception:
            pass
        flash("Evento cerrado. Se prepara el balance consolidado para imprimir.", "success")
        return redirect(url_for("ticket_evento", evento_id=evento_id) + "?auto=1")
    return redirect(url_for("evento", evento_id=evento_id))


# ================= AJUSTES Y VERSIONES =================

TIPOS_OPCION = {
    "categoria": ("Categorías", "categoria"),
    "unidad_stock": ("Unidades de stock", "unidad_stock"),
    "unidad_venta": ("Unidades de venta", "unidad_venta"),
}


def _muestra_comprobante(textos):
    try:
        ancho = max(20, min(64, int(textos["ticket_cols"])))
    except ValueError:
        ancho = 32
    venta = {"evento_nombre": "Evento de ejemplo", "fecha_hora": "01/01/2027 21:30", "id": 123,
             "total": 9000, "medio_pago": "efectivo"}
    items = [{"cantidad": 2, "unidad": "unidad", "nombre": "Cerveza rubia", "total": 6000},
             {"cantidad": 1, "unidad": "unidad", "nombre": "Pizza", "total": 3000}]
    return ticket_venta_texto(textos, venta, items, ancho), round(175 / (0.6 * ancho), 1)


@app.route("/ajustes", methods=["GET", "POST"])
def ajustes():
    db = get_conn()
    if request.method == "POST":
        if request.form.get("accion") == "restablecer":
            db.execute("DELETE FROM config")
            db.commit()
            flash("Textos de los tickets restablecidos.", "success")
            return redirect(url_for("ajustes"))
        for clave, defecto in TICKET_DEFAULTS.items():
            valor = request.form.get(clave, "").strip()[:160]
            if clave == "ticket_cols":
                valor = valor if valor.isdigit() and 20 <= int(valor) <= 64 else defecto
            elif clave == "ticket_logo_width":
                valor = valor if valor.isdigit() and 15 <= int(valor) <= 55 else defecto
            elif clave in ("ticket_fondo_contraste", "ticket_fondo_claridad"):
                tope = (50, 300) if clave == "ticket_fondo_contraste" else (0, 95)
                valor = valor if valor.isdigit() and tope[0] <= int(valor) <= tope[1] else defecto
            elif clave in VALE_CHECKS:
                valor = "1" if request.form.get(clave) == "1" else "0"
            elif clave == "ticket_modo":
                valor = valor if valor in ("comprobante", "vale") else defecto
            elif clave == "vale_fuente":
                valor = valor if valor in VALE_FUENTES else defecto
            elif clave == "vale_formato":
                valor = valor if valor in ("unico", "unidad") else defecto
            elif clave in ("vale_tamano", "vale_tamano_evento", "vale_tamano_lista"):
                tope = {"vale_tamano": (20, 140), "vale_tamano_evento": (12, 80), "vale_tamano_lista": (16, 70)}[clave]
                valor = valor if valor.isdigit() and tope[0] <= int(valor) <= tope[1] else defecto
            es_texto = clave not in ("ticket_cols", "ticket_logo_width", "ticket_modo", "vale_fuente", "vale_formato",
                                     "ticket_fondo_contraste", "ticket_fondo_claridad",
                                     "vale_tamano", "vale_tamano_evento", "vale_tamano_lista") and clave not in VALE_CHECKS
            if es_texto and valor == "" and defecto != "":
                # Dejar un texto en blanco es una decisión: se guarda vacío (y no vuelve al texto original).
                db.execute("INSERT OR REPLACE INTO config(clave,valor) VALUES(?,?)", (clave, ""))
            elif valor and valor != defecto:
                db.execute("INSERT OR REPLACE INTO config(clave,valor) VALUES(?,?)", (clave, valor))
            else:
                db.execute("DELETE FROM config WHERE clave=?", (clave,))
        db.commit()
        flash("Textos de los tickets guardados.", "success")
        return redirect(url_for("ajustes"))

    listas = []
    for tipo, (titulo, columna) in TIPOS_OPCION.items():
        filas = db.execute("SELECT id, valor FROM opciones WHERE tipo=? ORDER BY id", (tipo,)).fetchall()
        usos = {r["v"]: r["n"] for r in db.execute(
            f"SELECT {columna} v, COUNT(*) n FROM productos WHERE activo=1 GROUP BY {columna}")}
        listas.append({"tipo": tipo, "titulo": titulo,
                       "items": [{"id": f["id"], "valor": f["valor"], "usos": usos.get(f["valor"], 0)} for f in filas]})
    textos = textos_ticket()
    return render_template("ajustes.html", textos=textos, listas=listas, fuentes=VALE_FUENTES,
                           vale=config_vale(textos),
                           muestra_comprobante=_muestra_comprobante(textos), imagen_propia=TICKET_IMAGEN.exists(),
                           backups=backups.listar(), max_backups=backups.MAX_BACKUPS,
                           carpeta_datos=str(DATA_DIR))


# ---- Imagen de los tickets (logo y fondo): una imagen propia en lugar del logo de Rebelión ----
TICKET_IMAGEN = DATA_DIR / "ticket_imagen.png"
TICKET_IMAGEN_MAX = 3_000_000


def ticket_logo_url():
    """Dirección de la imagen de los tickets: la subida en Ajustes o, si no hay, el logo de Rebelión."""
    if TICKET_IMAGEN.exists():
        return url_for("ticket_imagen", v=int(TICKET_IMAGEN.stat().st_mtime))
    return url_for("static", filename="logo_ticket.png")


app.jinja_env.globals["ticket_logo_url"] = ticket_logo_url


@app.route("/ticket-imagen")
def ticket_imagen():
    if not TICKET_IMAGEN.exists():
        return redirect(url_for("static", filename="logo_ticket.png"))
    return send_from_directory(DATA_DIR, TICKET_IMAGEN.name, max_age=3600)


@app.route("/ajustes/ticket-imagen", methods=["POST"])
def ticket_imagen_subir():
    """Recibe la imagen ya achicada y convertida a PNG por el navegador (así no hace falta ninguna librería extra)."""
    archivo = request.files.get("imagen")
    datos = archivo.read(TICKET_IMAGEN_MAX + 1) if archivo else b""
    if not datos.startswith(b"\x89PNG\r\n\x1a\n") or len(datos) > TICKET_IMAGEN_MAX:
        return {"ok": False, "mensaje": "No se pudo usar esa imagen. Probá con un JPG o PNG de menos de 3 MB."}, 400
    TICKET_IMAGEN.write_bytes(datos)
    flash("Imagen guardada. Elegí abajo si va como logo, como fondo o las dos cosas.", "success")
    return {"ok": True}


@app.route("/ajustes/ticket-imagen/quitar", methods=["POST"])
def ticket_imagen_quitar():
    try:
        TICKET_IMAGEN.unlink(missing_ok=True)
    except OSError:
        pass
    flash("Volvió el logo de Rebelión.", "success")
    return redirect(url_for("ajustes"))


@app.route("/ajustes/opciones/agregar", methods=["POST"])
def opcion_agregar():
    tipo = request.form.get("tipo", "")
    valor = request.form.get("valor", "").strip()[:40]
    if tipo not in TIPOS_OPCION or not valor:
        flash("Escribí el nombre que querés agregar.", "danger")
    elif valor.lower() == "ml" and tipo != "categoria":
        flash('"ml" lo usan los insumos líquidos y no se puede agregar.', "danger")
    else:
        db = get_conn()
        existe = db.execute("SELECT 1 FROM opciones WHERE tipo=? AND lower(valor)=lower(?)", (tipo, valor)).fetchone()
        if existe:
            flash(f'"{valor}" ya está en la lista.', "warning")
        else:
            db.execute("INSERT INTO opciones(tipo,valor) VALUES(?,?)", (tipo, valor))
            db.commit()
            flash(f'"{valor}" agregado a {TIPOS_OPCION[tipo][0].lower()}.', "success")
    return redirect(url_for("ajustes") + "#listas")


@app.route("/ajustes/opciones/<int:opcion_id>/renombrar", methods=["POST"])
def opcion_renombrar(opcion_id):
    db = get_conn()
    op = db.execute("SELECT * FROM opciones WHERE id=?", (opcion_id,)).fetchone()
    nuevo = request.form.get("valor", "").strip()[:40]
    if not op or not nuevo:
        flash("Escribí el nuevo nombre.", "danger")
    elif nuevo == op["valor"]:
        pass
    elif nuevo.lower() == "ml" and op["tipo"] != "categoria":
        flash('"ml" lo usan los insumos líquidos y no se puede usar.', "danger")
    elif db.execute("SELECT 1 FROM opciones WHERE tipo=? AND lower(valor)=lower(?) AND id!=?",
                    (op["tipo"], nuevo, opcion_id)).fetchone():
        flash(f'"{nuevo}" ya existe en la lista.', "danger")
    else:
        columna = TIPOS_OPCION[op["tipo"]][1]
        db.execute("UPDATE opciones SET valor=? WHERE id=?", (nuevo, opcion_id))
        # Los productos que usaban la leyenda anterior pasan a la nueva.
        db.execute(f"UPDATE productos SET {columna}=? WHERE {columna}=?", (nuevo, op["valor"]))
        if op["tipo"] == "unidad_venta":
            db.execute("UPDATE productos SET unidad=? WHERE unidad=?", (nuevo, op["valor"]))
        db.commit()
        flash(f'"{op["valor"]}" ahora se llama "{nuevo}" (también en los productos que lo usan).', "success")
    return redirect(url_for("ajustes") + "#listas")


@app.route("/ajustes/opciones/<int:opcion_id>/eliminar", methods=["POST"])
def opcion_eliminar(opcion_id):
    db = get_conn()
    op = db.execute("SELECT * FROM opciones WHERE id=?", (opcion_id,)).fetchone()
    if not op:
        flash("Opción inexistente.", "danger")
    elif db.execute("SELECT COUNT(*) FROM opciones WHERE tipo=?", (op["tipo"],)).fetchone()[0] <= 1:
        flash("La lista no puede quedar vacía.", "danger")
    else:
        db.execute("DELETE FROM opciones WHERE id=?", (opcion_id,))
        db.commit()
        flash(f'"{op["valor"]}" se quitó de la lista. Los productos que ya lo usan lo conservan.', "success")
    return redirect(url_for("ajustes") + "#listas")


@app.route("/ajustes/backup", methods=["POST"])
def backup_manual():
    try:
        nombre = backups.hacer("manual")
        flash(f"Backup creado ({nombre}).", "success")
    except Exception as exc:
        flash(f"No se pudo crear el backup: {exc}", "danger")
    return redirect(url_for("ajustes") + "#backups")


@app.route("/ajustes/backup/completo")
def backup_completo():
    memoria = backups.copia_completa()
    nombre = "rebelion_copia_" + datetime.datetime.now().strftime("%Y%m%d_%H%M") + ".zip"
    return send_file(memoria, as_attachment=True, download_name=nombre, mimetype="application/zip")


@app.route("/ajustes/backup/<nombre>")
def backup_descargar(nombre):
    archivo = backups.ruta(nombre)
    if not archivo:
        abort(404)
    return send_file(archivo, as_attachment=True, download_name=nombre)


# ================= IMPORTAR STOCK (lista pegada) =================

def _clave_nombre(texto):
    """Nombre sin tildes ni mayúsculas, para reconocer productos ya cargados."""
    base = unicodedata.normalize("NFD", texto.lower())
    return " ".join("".join(c for c in base if unicodedata.category(c) != "Mn").split())


def _categoria_sugerida(nombre):
    comida = ("pizza", "sanguche", "sandwich", "empanada", "hamburguesa", "pancho", "papas", "tarta", "torta", "pastel")
    return "Comida" if any(w in _clave_nombre(nombre) for w in comida) else "Bebida"


def leer_lista_stock(texto):
    """Cada línea: '35 Andes Ipa' (cantidad entera positiva y nombre). Opcional: '35 Andes Ipa ; costo ; precio'."""
    filas, errores = [], []
    for linea in texto.splitlines():
        if not linea.strip():
            continue
        partes = [x.strip() for x in linea.split(";")]
        m = re.match(r"^(\d+)\s*(?:x|×|u\.?|unidades)?\s+(.+)$", partes[0], re.I)
        if not m:
            errores.append(linea.strip())
            continue
        def numero(i):
            try:
                return float(partes[i].replace(",", ".")) if len(partes) > i and partes[i] else None
            except ValueError:
                return None
        if int(m.group(1)) <= 0:
            errores.append(linea.strip())
            continue
        filas.append({"cantidad": int(m.group(1)), "nombre": " ".join(m.group(2).split()),
                      "costo": numero(1), "precio": numero(2)})
    return filas, errores


@app.route("/productos/importar", methods=["GET", "POST"])
def importar_stock():
    db = get_conn()
    if request.method == "POST" and request.form.get("accion") == "confirmar":
        nombres = request.form.getlist("nombre")
        creados = sumados = 0
        try:
            backups.hacer("importacion")
        except Exception:
            pass
        for i, nombre in enumerate(nombres):
            def campo(n, default=""):
                valores = request.form.getlist(n)
                return valores[i] if i < len(valores) else default
            try:
                cantidad = float(campo("cantidad") or 0)
                if cantidad != int(cantidad):
                    continue          # solo enteros
                cantidad = int(cantidad)
                costo = float(campo("costo") or 0)
                precio = float(campo("precio") or 0)
            except ValueError:
                continue
            if cantidad <= 0 or costo < 0 or precio < 0 or not nombre.strip():
                continue
            existente = db.execute("SELECT id, costo, precio FROM productos WHERE id=? AND activo=1",
                                   (campo("existente_id") or 0,)).fetchone()
            if existente:
                db.execute("UPDATE productos SET stock=stock+? WHERE id=?", (cantidad, existente["id"]))
                if costo > 0 or precio > 0:
                    db.execute("UPDATE productos SET costo=CASE WHEN ?>0 THEN ? ELSE costo END, precio=CASE WHEN ?>0 THEN ? ELSE precio END WHERE id=?",
                               (costo, costo, precio, precio, existente["id"]))
                producto_id, sumados = existente["id"], sumados + 1
            else:
                cur = db.execute("""INSERT INTO productos
                    (nombre,categoria,costo,precio,stock,stock_minimo,unidad,modo_stock,unidad_stock,unidad_venta,rendimiento)
                    VALUES (?,?,?,?,?,?,?,?,?,?,1)""",
                    (nombre.strip(), campo("categoria", "Bebida"), costo, precio, cantidad, 0,
                     "unidad", "exacto", "unidad", "unidad"))
                producto_id, creados = cur.lastrowid, creados + 1
            if cantidad > 0:
                db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo,costo_unitario)
                              VALUES (?,'entrada',?,'Importación de stock',?)""", (producto_id, cantidad, costo or None))
        db.commit()
        flash(f"Stock importado: {creados} producto(s) nuevos y {sumados} existentes actualizados. Completá los precios que falten desde Editar.", "success")
        return redirect(url_for("productos"))

    filas, errores, texto = None, [], request.form.get("lista", "")
    if request.method == "POST":
        filas, errores = leer_lista_stock(texto)
        conocidos = {_clave_nombre(p["nombre"]): p for p in
                     db.execute("SELECT id,nombre,stock,costo,precio FROM productos WHERE activo=1")}
        juntos = {}
        for f in filas:      # si un producto aparece dos veces en la lista, se suman
            k = _clave_nombre(f["nombre"])
            if k in juntos:
                juntos[k]["cantidad"] += f["cantidad"]
            else:
                juntos[k] = f
        filas = list(juntos.values())
        for f in filas:
            ex = conocidos.get(_clave_nombre(f["nombre"]))
            f["existente"] = ex
            f["categoria"] = ex["categoria"] if ex and "categoria" in ex.keys() else _categoria_sugerida(f["nombre"])
    return render_template("importar.html", filas=filas, errores=errores, texto=texto)


# ================= RECUENTO DE STOCK =================

def _num_form(valor):
    valor = (valor or "").strip().replace(",", ".")
    if valor == "":
        return None
    try:
        return float(valor)
    except ValueError:
        return False


def filas_recuento(db, recuento):
    """Renglones del recuento con valores en la unidad que ve el usuario (los insumos, en litros)."""
    filas = []
    for r in db.execute("""SELECT ri.*, p.nombre, p.modo_stock, p.unidad_stock, p.stock actual
                           FROM recuento_items ri JOIN productos p ON p.id=ri.producto_id
                           WHERE ri.recuento_id=? ORDER BY p.nombre""", (recuento["id"],)):
        factor = 1000.0 if r["modo_stock"] == "volumen" else 1.0
        contado = r["contado"]
        dif = None if contado is None else contado - r["esperado"]
        if recuento["estado"] == "abierto":
            cambio = abs(r["actual"] - r["esperado_inicio"]) > 1e-6
        else:
            cambio = abs(r["esperado"] - r["esperado_inicio"]) > 1e-6
        filas.append({
            "id": r["id"], "nombre": r["nombre"], "unidad": "L" if factor == 1000 else r["unidad_stock"],
            "factor": factor, "esperado": r["esperado"] / factor, "contado": None if contado is None else contado / factor,
            "dif": None if dif is None else dif / factor, "dif_valor": None if dif is None else dif * r["costo"],
            "cambio": cambio, "dif_crudo": dif, "producto_id": r["producto_id"], "actual": r["actual"],
            "esperado_crudo": r["esperado"]})
    return filas


def resumen_recuento(filas):
    contadas = [f for f in filas if f["contado"] is not None]
    faltante = sum(f["dif_valor"] for f in contadas if f["dif_valor"] < -1e-9)
    sobrante = sum(f["dif_valor"] for f in contadas if f["dif_valor"] > 1e-9)
    return {"contadas": len(contadas), "total": len(filas), "faltante": faltante,
            "sobrante": sobrante, "neto": faltante + sobrante,
            "con_diferencia": sum(1 for f in contadas if abs(f["dif_crudo"]) > 1e-9)}


@app.route("/recuentos")
def recuentos():
    db = get_conn()
    lista = db.execute("""SELECT r.*,
        (SELECT COUNT(*) FROM recuento_items WHERE recuento_id=r.id) total,
        (SELECT COUNT(*) FROM recuento_items WHERE recuento_id=r.id AND contado IS NOT NULL) contados,
        (SELECT COALESCE(SUM((contado-esperado)*costo),0) FROM recuento_items WHERE recuento_id=r.id AND contado IS NOT NULL) neto
        FROM recuentos r ORDER BY r.id DESC""").fetchall()
    return render_template("recuentos.html", lista=lista)


@app.route("/recuentos/nuevo", methods=["POST"])
def recuento_nuevo():
    db = get_conn()
    abierto = db.execute("SELECT id FROM recuentos WHERE estado='abierto' ORDER BY id DESC LIMIT 1").fetchone()
    if abierto:
        flash("Ya hay un recuento en curso: seguí con ese.", "warning")
        return redirect(url_for("recuento", recuento_id=abierto["id"]))
    cur = db.execute("INSERT INTO recuentos(usuario) VALUES(?)", (session.get("nombre", ""),))
    db.execute("""INSERT INTO recuento_items(recuento_id,producto_id,esperado_inicio,esperado,costo)
                  SELECT ?, id, stock, stock, costo FROM productos
                  WHERE activo=1 AND modo_stock IN ('exacto','rendimiento','volumen')""", (cur.lastrowid,))
    db.commit()
    return redirect(url_for("recuento", recuento_id=cur.lastrowid))


@app.route("/recuentos/<int:recuento_id>", methods=["GET", "POST"])
def recuento(recuento_id):
    db = get_conn()
    rec = db.execute("SELECT * FROM recuentos WHERE id=?", (recuento_id,)).fetchone()
    if not rec:
        flash("Recuento inexistente.", "danger")
        return redirect(url_for("recuentos"))

    if request.method == "POST" and rec["estado"] == "abierto":
        filas = filas_recuento(db, rec)
        for f in filas:
            valor = _num_form(request.form.get(f"contado_{f['id']}"))
            if valor is False or (valor is not None and valor < 0):
                flash(f"Cantidad inválida en {f['nombre']}.", "danger")
                return redirect(url_for("recuento", recuento_id=recuento_id))
            if valor is None:
                continue        # campo vacío: no hace nada (conserva lo que ya estaba cargado)
            db.execute("UPDATE recuento_items SET contado=? WHERE id=?", (valor * f["factor"], f["id"]))
        if request.form.get("accion") == "cerrar":
            if not db.execute("SELECT 1 FROM recuento_items WHERE recuento_id=? AND contado IS NOT NULL", (recuento_id,)).fetchone():
                db.rollback()
                flash("Cargá al menos un producto contado para cerrar el recuento.", "danger")
                return redirect(url_for("recuento", recuento_id=recuento_id))
            # Al cerrar se congela lo que el sistema tenía en ese momento y su costo.
            db.execute("""UPDATE recuento_items SET
                esperado=(SELECT stock FROM productos WHERE id=producto_id),
                costo=(SELECT costo FROM productos WHERE id=producto_id) WHERE recuento_id=?""", (recuento_id,))
            db.execute("UPDATE recuentos SET estado='cerrado', fecha_cierre=CURRENT_TIMESTAMP WHERE id=?", (recuento_id,))
            db.commit()
            flash("Recuento cerrado. Revisá el balance y, si está bien, aplicá los ajustes.", "success")
        else:
            db.commit()
            flash("Avance guardado.", "success")
        return redirect(url_for("recuento", recuento_id=recuento_id))

    filas = filas_recuento(db, rec)
    return render_template("recuento.html", rec=rec, filas=filas, resumen=resumen_recuento(filas))


@app.route("/recuentos/<int:recuento_id>/aplicar", methods=["POST"])
def recuento_aplicar(recuento_id):
    db = get_conn()
    rec = db.execute("SELECT * FROM recuentos WHERE id=?", (recuento_id,)).fetchone()
    if not rec or rec["estado"] != "cerrado" or rec["aplicado"]:
        flash("Este recuento no se puede aplicar (ya se aplicó o sigue abierto).", "warning")
        return redirect(url_for("recuentos"))
    try:
        backups.hacer("recuento")
    except Exception:
        pass
    cambios = 0
    for f in filas_recuento(db, rec):
        if f["dif_crudo"] is None or abs(f["dif_crudo"]) < 1e-9:
            continue
        # Se aplica la diferencia sobre el stock de hoy: si hubo ventas después de cerrar, no se pisan.
        nuevo = max(0.0, f["actual"] + f["dif_crudo"])
        db.execute("UPDATE productos SET stock=? WHERE id=?", (nuevo, f["producto_id"]))
        db.execute("""INSERT INTO movimientos(producto_id,tipo,cantidad,motivo)
                      VALUES (?,'ajuste',?,?)""", (f["producto_id"], nuevo, f"Recuento #{recuento_id}"))
        cambios += 1
    db.execute("UPDATE recuentos SET aplicado=1 WHERE id=?", (recuento_id,))
    db.commit()
    flash(f"Ajustes aplicados: {cambios} producto(s) corregidos. Se hizo un backup antes.", "success")
    return redirect(url_for("recuento", recuento_id=recuento_id))


@app.route("/recuentos/<int:recuento_id>/descartar", methods=["POST"])
def recuento_descartar(recuento_id):
    db = get_conn()
    rec = db.execute("SELECT estado FROM recuentos WHERE id=?", (recuento_id,)).fetchone()
    if rec and rec["estado"] == "abierto":
        db.execute("DELETE FROM recuento_items WHERE recuento_id=?", (recuento_id,))
        db.execute("DELETE FROM recuentos WHERE id=?", (recuento_id,))
        db.commit()
        flash("Recuento descartado.", "warning")
    return redirect(url_for("recuentos"))


@app.route("/versiones")
def versiones():
    return render_template("versiones.html", cambios=CAMBIOS)


# ================= AGENDA / CALENDARIO =================

@app.route("/agenda", methods=["GET", "POST"])
def agenda():
    db = get_conn()
    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        fecha = request.form.get("fecha", "").strip()
        hora_inicio = request.form.get("hora_inicio", "").strip()
        hora_fin = request.form.get("hora_fin", "").strip()
        tipo = request.form.get("tipo", "Actividad").strip() or "Actividad"
        notas = request.form.get("notas", "").strip()
        if tipo not in ("Actividad", "Reserva", "Reunión", "Otro"):
            tipo = "Actividad"
        if not titulo or not fecha:
            flash("Título y fecha son obligatorios.", "danger")
            return redirect(url_for("agenda"))
        if bool(hora_inicio) != bool(hora_fin):
            flash("Completá inicio y fin o dejalos ambos vacíos.", "danger")
            return redirect(url_for("agenda", mes=fecha[:7]))
        # Una hora de fin menor que la de inicio es válida: la actividad termina después de medianoche
        # (ej.: 17:00 a 00:00). Solo se rechaza si son idénticas.
        if hora_inicio and hora_fin and hora_fin == hora_inicio:
            flash("La hora de fin no puede ser igual a la de inicio.", "danger")
            return redirect(url_for("agenda", mes=fecha[:7]))
        db.execute("""INSERT INTO actividades(titulo,fecha,hora_inicio,hora_fin,tipo,notas)
                      VALUES(?,?,?,?,?,?)""", (titulo,fecha,hora_inicio,hora_fin,tipo,notas))
        db.commit()
        flash("Actividad agregada a la agenda.", "success")
        return redirect(url_for("agenda", mes=fecha[:7]))

    mes = request.args.get("mes", datetime.date.today().strftime("%Y-%m"))
    try:
        inicio_mes = datetime.datetime.strptime(mes + "-01", "%Y-%m-%d").date()
    except ValueError:
        inicio_mes = datetime.date.today().replace(day=1)
        mes = inicio_mes.strftime("%Y-%m")
    cal = calendar.Calendar(firstweekday=0)
    semanas = cal.monthdatescalendar(inicio_mes.year, inicio_mes.month)
    fin_mes = (inicio_mes.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
    actividades = db.execute("""SELECT * FROM actividades
                               WHERE fecha BETWEEN ? AND ?
                               ORDER BY fecha, CASE WHEN hora_inicio='' THEN '99:99' ELSE hora_inicio END, id""",
                             (inicio_mes.isoformat(), fin_mes.isoformat())).fetchall()
    por_fecha = {}
    for a in actividades:
        por_fecha.setdefault(a["fecha"], []).append(a)
    calendario = []
    for semana in semanas:
        fila = []
        for dia in semana:
            fila.append({"fecha": dia, "en_mes": dia.month == inicio_mes.month, "actividades": por_fecha.get(dia.isoformat(), [])})
        calendario.append(fila)
    prev_month = (inicio_mes - datetime.timedelta(days=1)).replace(day=1).strftime("%Y-%m")
    next_month = (fin_mes + datetime.timedelta(days=1)).replace(day=1).strftime("%Y-%m")
    proximas = db.execute("""SELECT * FROM actividades
                            WHERE estado='programada' AND fecha >= ?
                            ORDER BY fecha, CASE WHEN hora_inicio='' THEN '99:99' ELSE hora_inicio END, id
                            LIMIT 20""", (datetime.date.today().isoformat(),)).fetchall()
    meses_es = ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]
    mes_nombre = f"{meses_es[inicio_mes.month-1]} {inicio_mes.year}"
    return render_template("agenda.html", calendario=calendario, mes=mes, inicio_mes=inicio_mes,
                           mes_nombre=mes_nombre, prev_month=prev_month, next_month=next_month, proximas=proximas,
                           hoy=datetime.date.today().isoformat())


@app.route("/agenda/<int:actividad_id>/eliminar", methods=["POST"])
def eliminar_actividad(actividad_id):
    db = get_conn()
    actividad = db.execute("SELECT fecha FROM actividades WHERE id=?", (actividad_id,)).fetchone()
    if actividad:
        db.execute("DELETE FROM actividades WHERE id=?", (actividad_id,))
        db.commit()
        flash("Actividad eliminada de la agenda.", "success")
        return redirect(url_for("agenda", mes=actividad["fecha"][:7]))
    flash("Actividad no encontrada.", "danger")
    return redirect(url_for("agenda"))


# ================= EXPORTACIONES A EXCEL =================

def _estilar_excel(ws, titulo):
    header_fill = PatternFill(start_color="111111", end_color="111111", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Arial", size=14, bold=True, color="E21B23")
    border_light = Border(
        left=Side(style='thin', color='DDDDDD'),
        right=Side(style='thin', color='DDDDDD'),
        top=Side(style='thin', color='DDDDDD'),
        bottom=Side(style='thin', color='DDDDDD')
    )

    ws.insert_rows(1, 2)
    ws.cell(row=1, column=1, value=f"REBELIÓN - CASA SOCIALISTA: {titulo}").font = title_font

    for col in range(1, ws.max_column + 1):
        cell = ws.cell(row=3, column=col)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in range(4, ws.max_row + 1):
        for col in range(1, ws.max_column + 1):
            ws.cell(row=row, column=col).border = border_light

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row < 3:
                continue
            val_str = str(cell.value or '')
            if len(val_str) > max_len:
                max_len = len(val_str)
        ws.column_dimensions[col_letter].width = max(max_len + 5, 12)


def _responder_excel(wb, filename):
    """Serializa el workbook y arma la respuesta de descarga. Antes esta lógica
    (BytesIO + save + seek + send_file) estaba duplicada en cada ruta de export."""
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return send_file(output, download_name=filename, as_attachment=True,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/exportar/caja")
def exportar_caja():
    db = get_conn()
    gastos = db.execute("""
        SELECT g.id, g.fecha_hora, g.concepto, g.categoria, g.monto, e.nombre AS evento, g.notas
        FROM gastos g LEFT JOIN eventos e ON e.id=g.evento_id
        ORDER BY g.fecha_hora ASC, g.id ASC
    """).fetchall()
    t = totales_caja(db)
    total_recaudado, total_bonos, total_gastos = t["recaudado"], t["bonos"], t["gastos"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Caja"
    ws.append(["ID", "Fecha / Hora", "Concepto", "Categoría", "Evento", "Monto ($)", "Notas"])
    for g in gastos:
        ws.append([g["id"], g["fecha_hora"], g["concepto"], g["categoria"], g["evento"] or "General", g["monto"], g["notas"] or ""])
    ws.append([])
    ws.append(["RESUMEN"])
    ws.append(["Recaudación ($)", total_recaudado])
    ws.append(["Bonos ($)", total_bonos])
    ws.append(["Gastos ($)", total_gastos])
    ws.append(["Ajustes de caja ($)", t["ajustes"]])
    ws.append(["Caja disponible ($)", t["disponible"]])
    _estilar_excel(ws, "CAJA Y GASTOS")
    ws2 = wb.create_sheet("Ajustes")
    ws2.append(["ID", "Fecha / Hora", "Tipo", "Motivo", "Cargado por", "Esperado ($)", "Contado ($)", "Monto ($)"])
    for a in db.execute("SELECT * FROM ajustes_caja ORDER BY fecha_hora ASC, id ASC").fetchall():
        ws2.append([a["id"], a["fecha_hora"], ETIQUETAS_AJUSTE.get(a["tipo"], a["tipo"]), a["motivo"] or "",
                    a["usuario"] or "", a["esperado"], a["contado"], a["monto"]])
    _estilar_excel(ws2, "AJUSTES DE CAJA")
    return _responder_excel(wb, "caja_rebelion.xlsx")


@app.route("/exportar/movimientos")
def exportar_movimientos():
    mes = request.args.get("mes", datetime.datetime.now().strftime("%Y-%m"))
    inicio, fin = rango_mes(mes)
    db = get_conn()
    movs = db.execute("""
        SELECT m.id, m.fecha_hora, p.nombre as producto, m.tipo, m.cantidad,
               CASE WHEN m.tipo IN ('venta','perdida') THEN p.unidad_venta ELSE p.unidad_stock END AS unidad,
               m.motivo, e.nombre as evento
        FROM movimientos m
        JOIN productos p ON p.id = m.producto_id
        LEFT JOIN eventos e ON e.id = m.evento_id
        WHERE m.fecha_hora BETWEEN ? AND ?
        ORDER BY m.fecha_hora ASC
    """, (inicio, fin)).fetchall()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Movimientos {mes}"

    ws.append(["ID", "Fecha / Hora", "Producto", "Tipo", "Cantidad", "Unidad", "Motivo", "Evento"])
    for m in movs:
        ws.append([
            m["id"], m["fecha_hora"], m["producto"], m["tipo"].capitalize(),
            round(m["cantidad"], 2), m["unidad"], m["motivo"] or "", m["evento"] or "-"
        ])

    _estilar_excel(ws, f"MOVIMIENTOS DEL MES ({mes})")
    return _responder_excel(wb, f"movimientos_{mes}.xlsx")


@app.route("/exportar/evento/<int:evento_id>")
def exportar_evento(evento_id):
    db = get_conn()
    evento = db.execute("SELECT * FROM eventos WHERE id=?", (evento_id,)).fetchone()
    if not evento:
        return "Evento no encontrado", 404

    ventas = db.execute("""
        SELECT v.id, v.fecha_hora, v.medio_pago, v.total
        FROM ventas v WHERE v.evento_id=? ORDER BY v.id ASC
    """, (evento_id,)).fetchall()

    pv = db.execute("""
        SELECT p.nombre, p.categoria, p.unidad,
               SUM(vi.cantidad) as cantidad,
               SUM(vi.cantidad * vi.precio_unitario) as total,
               SUM(vi.cantidad * (vi.precio_unitario - vi.costo_unitario)) as margen
        FROM venta_items vi
        JOIN ventas v ON v.id = vi.venta_id
        JOIN productos p ON p.id = vi.producto_id
        WHERE v.evento_id=?
        GROUP BY p.id
        ORDER BY total DESC
    """, (evento_id,)).fetchall()

    perdidas = db.execute("""
        SELECT p.nombre, p.unidad_venta AS unidad, m.cantidad,
               (m.cantidad * COALESCE(m.costo_unitario,p.costo)) costo_total,
               m.motivo, m.fecha_hora
        FROM movimientos m JOIN productos p ON p.id=m.producto_id
        WHERE m.evento_id=? AND m.tipo='perdida'
        ORDER BY m.id ASC
    """, (evento_id,)).fetchall()

    efectivo = sum(v["total"] for v in ventas if v["medio_pago"] == "efectivo")
    transferencia = sum(v["total"] for v in ventas if v["medio_pago"] == "transferencia")
    total_recaudado = sum(v["total"] for v in ventas)
    total_perdidas = sum(p["costo_total"] for p in perdidas)
    margen_ventas = sum(p["margen"] for p in pv)
    gastos_evento_export = db.execute(
        "SELECT COALESCE(SUM(monto),0) FROM gastos WHERE evento_id=?", (evento_id,)
    ).fetchone()[0]
    resultado = margen_ventas - total_perdidas - gastos_evento_export + (evento["bono_rebelion"] or 0)

    wb = openpyxl.Workbook()
    ws_prod = wb.active
    ws_prod.title = "Resumen por Producto"
    ws_prod.append(["Producto", "Categoría", "Cantidad Vendida", "Unidad", "Total Recaudado ($)", "Margen de Ganancia ($)"])
    for p in pv:
        ws_prod.append([p["nombre"], p["categoria"], int(round(p["cantidad"])), p["unidad"], p["total"], p["margen"]])
    _estilar_excel(ws_prod, f"RESUMEN EVENTO - {evento['nombre']} ({evento['fecha']})")

    ws_ventas = wb.create_sheet(title="Detalle de Ventas")
    ws_ventas.append(["ID Venta", "Fecha / Hora", "Medio de Pago", "Total ($)"])
    for v in ventas:
        medio = etiqueta_pago(v["medio_pago"])
        ws_ventas.append([v["id"], v["fecha_hora"], medio, v["total"]])
    ws_ventas.append([])
    ws_ventas.append(["DESGLOSE"]) 
    ws_ventas.append(["Efectivo ($)", efectivo])
    ws_ventas.append(["Transferencia ($)", transferencia])
    ws_ventas.append(["TOTAL RECAUDADO ($)", total_recaudado])
    ws_ventas.append(["BONO REBELIÓN ($)", evento["bono_rebelion"] or 0])
    ws_ventas.append(["COSTO DE PÉRDIDAS ($)", total_perdidas])
    ws_ventas.append(["GASTOS ($)", gastos_evento_export])
    ws_ventas.append(["RESULTADO DEL EVENTO ($)", resultado])
    _estilar_excel(ws_ventas, f"DETALLE DE VENTAS - {evento['nombre']}")

    ws_perd = wb.create_sheet(title="Pérdidas")
    ws_perd.append(["Producto", "Cantidad", "Unidad", "Costo Total ($)", "Motivo", "Fecha / Hora"])
    for p in perdidas:
        ws_perd.append([p["nombre"], p["cantidad"], p["unidad"], p["costo_total"], p["motivo"], p["fecha_hora"]])
    _estilar_excel(ws_perd, f"PÉRDIDAS - {evento['nombre']}")

    gastos_evento = db.execute("SELECT fecha_hora, concepto, categoria, monto, notas FROM gastos WHERE evento_id=? ORDER BY id ASC", (evento_id,)).fetchall()
    ws_gastos = wb.create_sheet(title="Gastos")
    ws_gastos.append(["Fecha / Hora", "Concepto", "Categoría", "Monto ($)", "Notas"])
    for g in gastos_evento:
        ws_gastos.append([g["fecha_hora"], g["concepto"], g["categoria"], g["monto"], g["notas"] or ""])
    _estilar_excel(ws_gastos, f"GASTOS - {evento['nombre']}")

    nombre_limpio = "".join(c if c.isalnum() else "_" for c in evento["nombre"])
    return _responder_excel(wb, f"evento_{evento_id}_{nombre_limpio}.xlsx")



@app.route("/exportar/recuento/<int:recuento_id>")
def exportar_recuento(recuento_id):
    db = get_conn()
    rec = db.execute("SELECT * FROM recuentos WHERE id=?", (recuento_id,)).fetchone()
    if not rec:
        return "Recuento no encontrado", 404
    filas = filas_recuento(db, rec)
    resumen = resumen_recuento(filas)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Recuento"
    ws.append(["Producto", "Unidad", "Sistema", "Contado", "Diferencia", "Diferencia ($ a costo)", "Cambió durante el conteo"])
    for f in filas:
        ws.append([f["nombre"], f["unidad"], f["esperado"], f["contado"], f["dif"], f["dif_valor"],
                   "Sí" if f["cambio"] else ""])
    ws.append([])
    ws.append(["Faltantes ($)", "", "", "", "", resumen["faltante"]])
    ws.append(["Sobrantes ($)", "", "", "", "", resumen["sobrante"]])
    ws.append(["Balance neto ($)", "", "", "", "", resumen["neto"]])
    _estilar_excel(ws, f"Recuento #{recuento_id} · {rec['fecha_inicio'][:16]}")
    return _responder_excel(wb, f"recuento_{recuento_id}.xlsx")


if __name__ == "__main__":
    try:
        hostname = socket.gethostname()
        local_ips = sorted({
            info[4][0] for info in socket.getaddrinfo(hostname, None, socket.AF_INET)
            if info[4][0] and not info[4][0].startswith("127.")
        })
    except Exception:
        local_ips = []

    print(f"\nRebelión Stock v{VERSION} iniciado.")
    print("PC:       http://127.0.0.1:5000")
    for ip in local_ips:
        print(f"Red local: http://{ip}:5000")
    print("\nLas personas conectadas a la misma red pueden abrir la dirección 'Red local'.")
    print("Para detener el servidor: Ctrl+C\n")
    serve(app, host="0.0.0.0", port=5000, threads=8)
