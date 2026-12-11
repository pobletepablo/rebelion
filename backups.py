"""Copias de seguridad de la base y las fotos. Usan la API de backup de SQLite, que es
segura aunque la app esté en uso (no se copia el archivo "a lo bruto")."""
import io
import os
import re
import sqlite3
import zipfile
import datetime
from pathlib import Path

from database import DATA_DIR, DB_PATH, PRODUCT_IMAGE_DIR

MAX_BACKUPS = 14
PATRON = re.compile(r"^rebelion_(\d{8})_(\d{6})_([a-z]+)\.db$")


def carpeta_backups():
    carpeta = Path(os.environ.get("REBELION_BACKUP_DIR") or (DATA_DIR / "backups"))
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def _copiar_base(destino):
    origen = sqlite3.connect(DB_PATH)
    salida = sqlite3.connect(destino)
    try:
        with salida:
            origen.backup(salida)
    finally:
        salida.close()
        origen.close()


def listar():
    """Backups existentes, del más nuevo al más viejo."""
    items = []
    for archivo in carpeta_backups().iterdir():
        m = PATRON.match(archivo.name)
        if not m:
            continue
        fecha = datetime.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
        items.append({"nombre": archivo.name, "fecha": fecha, "motivo": m.group(3),
                      "kb": max(1, archivo.stat().st_size // 1024)})
    items.sort(key=lambda i: i["nombre"], reverse=True)
    return items


def hacer(motivo="manual"):
    """Crea un backup y deja solo los últimos MAX_BACKUPS. Devuelve el nombre del archivo."""
    ahora = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre = f"rebelion_{ahora}_{motivo}.db"
    destino = carpeta_backups() / nombre
    _copiar_base(destino)
    for viejo in listar()[MAX_BACKUPS:]:
        try:
            (carpeta_backups() / viejo["nombre"]).unlink()
        except OSError:
            pass
    return nombre


_ultimo_chequeo = {"dia": None}


def diario_si_falta():
    """Hace el backup automático del día si todavía no existe (se llama en cada request,
    pero solo toca el disco una vez por día)."""
    hoy = datetime.date.today().isoformat()
    if _ultimo_chequeo["dia"] == hoy:
        return
    _ultimo_chequeo["dia"] = hoy
    prefijo = "rebelion_" + hoy.replace("-", "")
    if not any(i["nombre"].startswith(prefijo) for i in listar()):
        try:
            hacer("auto")
        except Exception:
            _ultimo_chequeo["dia"] = None  # reintenta en el próximo request


def ruta(nombre):
    """Ruta de un backup por nombre, o None si el nombre no es válido."""
    if not PATRON.match(nombre or ""):
        return None
    archivo = carpeta_backups() / nombre
    return archivo if archivo.is_file() else None


def copia_completa():
    """Zip en memoria con una copia consistente de la base y todas las fotos."""
    temporal = carpeta_backups() / "_tmp_descarga.db"
    _copiar_base(temporal)
    memoria = io.BytesIO()
    try:
        with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(temporal, "datos/rebelion.db")
            for foto in PRODUCT_IMAGE_DIR.iterdir():
                if foto.is_file():
                    z.write(foto, f"datos/productos/{foto.name}")
            imagen_ticket = DATA_DIR / "ticket_imagen.png"
            if imagen_ticket.is_file():
                z.write(imagen_ticket, "datos/ticket_imagen.png")
    finally:
        temporal.unlink(missing_ok=True)
    memoria.seek(0)
    return memoria
