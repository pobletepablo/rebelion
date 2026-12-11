import os
import shutil
import sqlite3
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent


def _carpeta_datos():
    """Carpeta de datos (base, fotos, backups): REBELION_DATA_DIR o 'datos' junto a la carpeta
    de la app. Es independiente del código, así que actualizar la app no la toca."""
    elegida = os.environ.get("REBELION_DATA_DIR")
    candidatas = [Path(elegida)] if elegida else [APP_DIR.parent / "datos", APP_DIR / "datos"]
    for carpeta in candidatas:
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
            if os.access(carpeta, os.W_OK):
                return carpeta
        except OSError:
            continue
    raise RuntimeError("No se pudo crear la carpeta de datos. Definí REBELION_DATA_DIR.")


DATA_DIR = _carpeta_datos()
DB_PATH = DATA_DIR / "rebelion.db"
PRODUCT_IMAGE_DIR = DATA_DIR / "productos"
PRODUCT_IMAGE_DIR.mkdir(parents=True, exist_ok=True)

OPCIONES_BASE = {
    "categoria": ["Bebida", "Comida", "Otro"],
    "unidad_stock": ["unidad", "botella", "lata", "kg", "litro", "porción"],
    "unidad_venta": ["unidad", "vaso", "botella", "lata", "sanguches", "porción"],
}


def migrar_datos_antiguos():
    """Versiones anteriores guardaban la base y las fotos dentro de la carpeta de la app.
    Si la carpeta de datos todavía no tiene base, se copian de ahí (la vieja queda como respaldo)."""
    vieja = APP_DIR / "rebelion.db"
    if not DB_PATH.exists() and vieja.exists():
        origen = sqlite3.connect(vieja)
        destino = sqlite3.connect(DB_PATH)
        with destino:
            origen.backup(destino)
        origen.close()
        destino.close()
        for sufijo in ("", "-wal", "-shm"):
            archivo = Path(str(vieja) + sufijo)
            if archivo.exists():
                archivo.rename(str(vieja) + sufijo + ".anterior")
    fotos_viejas = APP_DIR / "static" / "productos"
    if fotos_viejas.is_dir() and not any(PRODUCT_IMAGE_DIR.iterdir()):
        for foto in fotos_viejas.iterdir():
            if foto.is_file():
                shutil.copy2(foto, PRODUCT_IMAGE_DIR / foto.name)
    aviso = DATA_DIR / "LEEME.txt"
    if not aviso.exists():
        aviso.write_text(
            "Esta carpeta guarda los datos de Rebelión Stock: la base (rebelion.db), las fotos y los backups.\n"
            "No la borres. Al actualizar la app, dejá esta carpeta como está.\n", encoding="utf-8")


def get_db():
    """Abre una conexión nueva a la base. Flask la cierra al terminar cada request."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def _ensure_column(db, table, column, definition):
    """Agrega una columna a instalaciones existentes sin romper bases previas."""
    cols = {row[1] for row in db.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db():
    migrar_datos_antiguos()
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS productos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        categoria TEXT NOT NULL,
        costo REAL NOT NULL DEFAULT 0,
        precio REAL NOT NULL DEFAULT 0,
        stock REAL NOT NULL DEFAULT 0,
        stock_minimo REAL NOT NULL DEFAULT 0,
        unidad TEXT NOT NULL DEFAULT 'unidad',
        activo INTEGER NOT NULL DEFAULT 1,
        modo_stock TEXT NOT NULL DEFAULT 'exacto',
        unidad_stock TEXT NOT NULL DEFAULT 'unidad',
        unidad_venta TEXT NOT NULL DEFAULT 'unidad',
        rendimiento REAL NOT NULL DEFAULT 1,
        imagen TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS eventos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre TEXT NOT NULL,
        fecha TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'abierto',
        notas TEXT DEFAULT '',
        bono_rebelion REAL NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS ventas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        evento_id INTEGER NOT NULL,
        fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        medio_pago TEXT NOT NULL DEFAULT 'transferencia',
        total REAL NOT NULL DEFAULT 0,
        FOREIGN KEY(evento_id) REFERENCES eventos(id)
    );
    CREATE TABLE IF NOT EXISTS venta_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        venta_id INTEGER NOT NULL,
        producto_id INTEGER NOT NULL,
        cantidad REAL NOT NULL,
        costo_unitario REAL NOT NULL,
        precio_unitario REAL NOT NULL,
        FOREIGN KEY(venta_id) REFERENCES ventas(id),
        FOREIGN KEY(producto_id) REFERENCES productos(id)
    );
    CREATE TABLE IF NOT EXISTS gastos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        concepto TEXT NOT NULL,
        categoria TEXT NOT NULL DEFAULT 'Otro',
        monto REAL NOT NULL,
        evento_id INTEGER,
        notas TEXT DEFAULT '',
        FOREIGN KEY(evento_id) REFERENCES eventos(id)
    );
    CREATE TABLE IF NOT EXISTS movimientos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        producto_id INTEGER NOT NULL,
        tipo TEXT NOT NULL,
        cantidad REAL NOT NULL,
        motivo TEXT DEFAULT '',
        evento_id INTEGER,
        fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        costo_unitario REAL,
        FOREIGN KEY(producto_id) REFERENCES productos(id),
        FOREIGN KEY(evento_id) REFERENCES eventos(id)
    );
    CREATE TABLE IF NOT EXISTS evento_responsables (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        evento_id INTEGER NOT NULL,
        nombre TEXT NOT NULL,
        rol TEXT NOT NULL DEFAULT 'General',
        hora_inicio TEXT DEFAULT '',
        hora_fin TEXT DEFAULT '',
        notas TEXT DEFAULT '',
        FOREIGN KEY(evento_id) REFERENCES eventos(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS actividades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titulo TEXT NOT NULL,
        fecha TEXT NOT NULL,
        hora_inicio TEXT DEFAULT '',
        hora_fin TEXT DEFAULT '',
        tipo TEXT NOT NULL DEFAULT 'Actividad',
        notas TEXT DEFAULT '',
        estado TEXT NOT NULL DEFAULT 'programada'
    );

    CREATE TABLE IF NOT EXISTS config (
        clave TEXT PRIMARY KEY,
        valor TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS opciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipo TEXT NOT NULL,
        valor TEXT NOT NULL,
        UNIQUE(tipo, valor)
    );

    CREATE TABLE IF NOT EXISTS receta_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        producto_id INTEGER NOT NULL,
        insumo_id INTEGER NOT NULL,
        porcentaje REAL NOT NULL,
        FOREIGN KEY(producto_id) REFERENCES productos(id),
        FOREIGN KEY(insumo_id) REFERENCES productos(id)
    );

    CREATE TABLE IF NOT EXISTS recuentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fecha_inicio TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        fecha_cierre TEXT,
        estado TEXT NOT NULL DEFAULT 'abierto',
        aplicado INTEGER NOT NULL DEFAULT 0,
        usuario TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS recuento_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        recuento_id INTEGER NOT NULL,
        producto_id INTEGER NOT NULL,
        esperado_inicio REAL NOT NULL,
        esperado REAL NOT NULL,
        contado REAL,
        costo REAL NOT NULL DEFAULT 0,
        FOREIGN KEY(recuento_id) REFERENCES recuentos(id) ON DELETE CASCADE,
        FOREIGN KEY(producto_id) REFERENCES productos(id)
    );

    CREATE INDEX IF NOT EXISTS idx_receta_producto ON receta_items(producto_id);
    CREATE INDEX IF NOT EXISTS idx_recuento_items ON recuento_items(recuento_id);
    CREATE INDEX IF NOT EXISTS idx_productos_activo ON productos(activo);
    CREATE INDEX IF NOT EXISTS idx_eventos_estado_fecha ON eventos(estado, fecha DESC);
    CREATE INDEX IF NOT EXISTS idx_ventas_evento ON ventas(evento_id);
    CREATE INDEX IF NOT EXISTS idx_ventas_evento_medio ON ventas(evento_id, medio_pago);
    CREATE INDEX IF NOT EXISTS idx_venta_items_venta ON venta_items(venta_id);
    CREATE INDEX IF NOT EXISTS idx_venta_items_producto ON venta_items(producto_id);
    CREATE INDEX IF NOT EXISTS idx_gastos_fecha ON gastos(fecha_hora);
    CREATE INDEX IF NOT EXISTS idx_gastos_evento ON gastos(evento_id);
    CREATE INDEX IF NOT EXISTS idx_movimientos_producto ON movimientos(producto_id);
    CREATE INDEX IF NOT EXISTS idx_movimientos_evento ON movimientos(evento_id);
    CREATE INDEX IF NOT EXISTS idx_movimientos_tipo_fecha ON movimientos(tipo, fecha_hora);
    CREATE INDEX IF NOT EXISTS idx_responsables_evento ON evento_responsables(evento_id);
    CREATE INDEX IF NOT EXISTS idx_actividades_fecha ON actividades(fecha, hora_inicio);
    """)

    # Migraciones para instalaciones creadas con versiones anteriores.
    _ensure_column(db, "eventos", "bono_rebelion", "REAL NOT NULL DEFAULT 0")
    _ensure_column(db, "movimientos", "costo_unitario", "REAL")
    _ensure_column(db, "productos", "modo_stock", "TEXT NOT NULL DEFAULT 'exacto'")
    _ensure_column(db, "productos", "unidad_stock", "TEXT NOT NULL DEFAULT 'unidad'")
    _ensure_column(db, "productos", "unidad_venta", "TEXT NOT NULL DEFAULT 'unidad'")
    _ensure_column(db, "productos", "rendimiento", "REAL NOT NULL DEFAULT 1")
    _ensure_column(db, "productos", "imagen", "TEXT DEFAULT ''")
    _ensure_column(db, "productos", "vaso_ml", "REAL NOT NULL DEFAULT 500")
    _ensure_column(db, "productos", "hielo_pct", "REAL NOT NULL DEFAULT 40")
    _ensure_column(db, "productos", "merma_pct", "REAL NOT NULL DEFAULT 0")
    # 0 = se guarda en stock pero no aparece en Venta (botellas, packs, insumos que no se venden sueltos)
    _ensure_column(db, "productos", "vendible", "INTEGER NOT NULL DEFAULT 1")
    # 0 = se vende y descuenta stock, pero no genera vale ni ticket (agua, snacks, etc.)
    _ensure_column(db, "productos", "imprime", "INTEGER NOT NULL DEFAULT 1")
    # tamaño (ml) de la última botella cargada de un insumo: sirve para mostrar el stock en botellas
    _ensure_column(db, "productos", "botella_ml", "REAL NOT NULL DEFAULT 0")
    # los movimientos de una venta quedan ligados a ella para poder anularla
    _ensure_column(db, "movimientos", "venta_id", "INTEGER")
    # ventas "sin cargo": se descuentan del stock pero no suman a la caja; el motivo y quién las hizo quedan anotados
    _ensure_column(db, "ventas", "motivo", "TEXT DEFAULT ''")
    _ensure_column(db, "ventas", "usuario", "TEXT DEFAULT ''")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS ventas_anuladas (
        id INTEGER PRIMARY KEY, evento_id INTEGER NOT NULL, fecha_hora TEXT NOT NULL,
        medio_pago TEXT NOT NULL, total REAL NOT NULL,
        anulada_en TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, motivo TEXT DEFAULT '', usuario TEXT DEFAULT ''
    );
    -- Ajustes manuales de la caja: monto con signo (+ suma, − resta). tipo: ingreso | egreso | arqueo.
    -- En un arqueo se guarda también lo que decía el sistema y lo que se contó.
    CREATE TABLE IF NOT EXISTS ajustes_caja (
        id INTEGER PRIMARY KEY AUTOINCREMENT, fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        tipo TEXT NOT NULL, monto REAL NOT NULL, motivo TEXT NOT NULL DEFAULT '', usuario TEXT DEFAULT '',
        esperado REAL, contado REAL
    );
    CREATE TABLE IF NOT EXISTS venta_items_anulados (
        id INTEGER PRIMARY KEY AUTOINCREMENT, venta_id INTEGER NOT NULL, producto_id INTEGER NOT NULL,
        cantidad REAL NOT NULL, costo_unitario REAL NOT NULL, precio_unitario REAL NOT NULL
    );
    """)
    # Compatibilidad: los productos creados en V2 usan la misma unidad para stock y venta.
    db.execute("""UPDATE productos
                  SET unidad_stock=unidad
                  WHERE unidad_stock='unidad' AND unidad<>'unidad'""")
    db.execute("""UPDATE productos
                  SET unidad_venta=unidad
                  WHERE unidad_venta='unidad' AND unidad<>'unidad'""")
    db.execute("""UPDATE productos SET rendimiento=1
                  WHERE rendimiento IS NULL OR rendimiento<=0""")

    # Mercado Pago queda absorbido por Transferencia en la nueva interfaz.
    # Se conserva el histórico como dato financiero, pero con una única categoría.
    db.execute("UPDATE ventas SET medio_pago='transferencia' WHERE medio_pago='mercado_pago'")

    # Listas desplegables editables: la primera vez se cargan los valores base más los ya usados.
    if not db.execute("SELECT 1 FROM opciones LIMIT 1").fetchone():
        usados = {
            "categoria": [r[0] for r in db.execute("SELECT DISTINCT categoria FROM productos")],
            "unidad_stock": [r[0] for r in db.execute("SELECT DISTINCT unidad_stock FROM productos")],
            "unidad_venta": [r[0] for r in db.execute("SELECT DISTINCT unidad_venta FROM productos")],
        }
        for tipo, base in OPCIONES_BASE.items():
            for valor in base + [v for v in usados[tipo] if v and v not in base and v != "ml"]:
                db.execute("INSERT OR IGNORE INTO opciones(tipo,valor) VALUES(?,?)", (tipo, valor))

    db.commit()
    db.close()
