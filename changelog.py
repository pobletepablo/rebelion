"""Historial de versiones. Fuente única: se muestra en /versiones.
Agregar cada versión nueva ARRIBA de la lista. CHANGELOG.md es una copia legible."""

VERSION = "3.13.0"

CAMBIOS = [
    {
        "version": "3.13.0", "fecha": "2026-12-11", "titulo": "Arqueo y ajustes de caja",
        "cambios": [
            "Arqueo de caja: se escribe lo que hay realmente y el sistema muestra al instante la diferencia con lo que dice la caja (sobran / faltan). Al confirmar, la diferencia queda guardada como ajuste y la caja coincide con lo contado.",
            "Ingreso o egreso suelto: plata que entró o salió sin pasar por una venta ni por un gasto de evento, siempre con motivo obligatorio.",
            "Historial de ajustes con quién lo cargó, lo que decía el sistema y lo contado; los ajustes se pueden eliminar. Solo el administrador los ve y los carga.",
            "La caja disponible del inicio, de Caja y del Excel suma los ajustes; el Excel trae una hoja nueva \"Ajustes\".",
        ],
    },
    {
        "version": "3.12.0", "fecha": "2026-12-10", "titulo": "Tickets temáticos: imagen propia, tamaño y fondo",
        "cambios": [
            "En Ajustes se puede subir cualquier imagen (foto o dibujo) para reemplazar el logo de Rebelión en los tickets. Se achica sola; hay un botón para volver al logo original.",
            "El tamaño del logo ahora es un deslizador (15 a 48 mm) con vista previa.",
            "La misma imagen puede ir de fondo del vale y del comprobante, con deslizadores de contraste y de claridad. La imagen se pasa a puntos (la impresora es de un solo color) y el texto lleva un borde blanco para leerse bien.",
            "Con fondo, el comprobante se imprime como imagen. El balance del evento no lleva fondo.",
        ],
    },
    {
        "version": "3.11.0", "fecha": "2026-12-10", "titulo": "Vale único por venta y ventas sin cargo",
        "cambios": [
            "Vale único: cada venta imprime UN solo vale con la lista de productos (2 x Fernet con coca, 1 x Pizza) en letra más chica, en vez de un vale por unidad. Gasta mucho menos papel. En Ajustes se puede elegir el tamaño de la lista o volver a un vale por unidad.",
            "Venta sin cargo: nuevo botón \"Sin cargo\" junto a Efectivo y Transferencia. Descuenta del stock pero no suma a la caja. Pide confirmación (\"Esta venta será SIN CARGO… ¿Confirmar?\"), el botón cambia a \"Registrar SIN CARGO\".",
            "Las ventas sin cargo quedan registradas con quién las cargó: se ven en la lista de ventas, en el evento (cantidad y costo) y en el balance impreso. El ticket es igual al resto, con Pago: Sin cargo y total $0.",
        ],
    },
    {
        "version": "3.10.9", "fecha": "2026-12-10", "titulo": "Eliminar eventos, editar gastos y productos sin vale",
        "cambios": [
            "Eliminar un evento completo (con sus ventas, gastos y movimientos), con opción de devolver el stock. Deja de sumar en la caja y los reportes; hace una copia de seguridad antes. Pensado para eventos de prueba.",
            "Los gastos de la caja y del evento se pueden editar (concepto, categoría, monto, evento y notas).",
            "Nueva opción en cada producto: \"No se imprime\". Se vende y descuenta stock, pero no genera vale; si una venta tiene solo productos así, no se imprime nada.",
        ],
    },
    {
        "version": "3.10.8", "fecha": "2026-12-09", "titulo": "Venta en horizontal más parecida a la PC",
        "cambios": [
            "Con el celular o la tablet acostados la barra de arriba (logo, menú, usuario) vuelve a verse, en versión compacta.",
            "Los productos quedan a la izquierda y el carrito con el total a la derecha, dentro del mismo cuadro; el pago queda en una barra abajo, como en la PC.",
            "El título y el nombre del evento van en una sola línea para ganar altura. Solo hay que subir el código: no cambia la APK.",
        ],
    },
    {
        "version": "3.10.7", "fecha": "2026-12-09", "titulo": "APK: si no conecta, pregunta qué IP usar",
        "cambios": [
            "APK 1.2.5: si no se puede llegar al servidor, aparece un cuadro que pide la IP de la Raspberry (con la última escrita) y tiene los botones Conectar, Reintentar y Más opciones.",
            "El cuadro aparece solo al abrir la app y también si la página falla al cargar; ya no hace falta tocar nada antes.",
        ],
    },
    {
        "version": "3.10.6", "fecha": "2026-12-09", "titulo": "APK: cambiar la dirección del servidor siempre se puede",
        "cambios": [
            "APK 1.2.4: mantené apretada 2 segundos la esquina superior izquierda de la pantalla (o la tecla Menú) para abrir las direcciones del servidor, aunque la página no cargue.",
            "La pantalla \"No se pudo conectar\" explica que en tablets y Androids viejos hay que usar la IP en vez de rebelion.local.",
            "Los campos de dirección usan teclado de URL.",
        ],
    },
    {
        "version": "3.10.5", "fecha": "2026-12-09", "titulo": "Compatibilidad con tablets viejas (Fire HD 8, Android 5)",
        "cambios": [
            "APK 1.2.3: se puede instalar desde Android 5.1 (Fire OS 5, p. ej. Fire HD 8 de 7.ª generación); antes pedía Android 6.",
            "Nueva página /diagnostico: dice si el navegador o WebView de un dispositivo viejo puede usar la app. Funciona sin iniciar sesión.",
            "Aviso en pantalla cuando el navegador es demasiado viejo para la app.",
            "Se evitaron funciones de JavaScript y CSS muy nuevas (hay alternativas para navegadores viejos).",
        ],
    },
    {
        "version": "3.10.4", "fecha": "2026-12-09", "titulo": "Agenda: horarios que pasan la medianoche",
        "cambios": [
            "La agenda acepta actividades que terminan después de medianoche (ej.: de 17:00 a 00:00).",
        ],
    },
    {
        "version": "3.10.3", "fecha": "2026-12-09", "titulo": "Ícono en la pestaña del navegador",
        "cambios": [
            "Favicon con la \"Я\" del logo de Rebelión en la pestaña del navegador y como ícono al agregar la página a la pantalla de inicio del celular.",
        ],
    },
    {
        "version": "3.10.2", "fecha": "2026-12-09", "titulo": "Venta con el celular acostado",
        "cambios": [
            "Pantalla de venta en horizontal: productos a la izquierda y el cobro a la derecha; se oculta el menú superior para aprovechar la altura.",
        ],
    },
    {
        "version": "3.10.1", "fecha": "2026-12-08", "titulo": "Textos en blanco, prueba de impresión y rotación en la APK",
        "cambios": [
            "Los textos del ticket (contacto, pies, títulos) se pueden dejar en blanco: ya no vuelven solos al texto original. \"Restablecer originales\" los devuelve.",
            "\"Imprimir prueba\" imprime un vale o un comprobante de ejemplo, según el tipo elegido.",
            "Atajo \"Venta\" al principio del menú del administrador cuando hay un evento abierto.",
            "APK 1.2.2: al rotar el celular se queda en la misma pantalla (antes volvía al inicio).",
        ],
    },
    {
        "version": "3.10.0", "fecha": "2026-12-08", "titulo": "Anular ventas, venta a pantalla completa, insumos en botellas",
        "cambios": [
            "Anular venta: botón en la barra que aparece tras cada venta y lista \"Ventas\" por evento. Devuelve el stock (incluidos los insumos de las recetas) y deja la venta en \"anuladas\", fuera de balances y reportes. Solo con el evento abierto; sin ser administrador, hasta 30 minutos después.",
            "Pantalla de venta a pantalla completa: los botones de productos se ajustan al espacio y el cobro queda siempre visible, sin scrollear la página.",
            "Insumos líquidos: el tamaño de la botella se puede editar; el stock, el mínimo y los ajustes se muestran y cargan en botellas (con los litros como detalle).",
            "Mantener conectado: casilla en el ingreso para que el dispositivo conserve la sesión (un año).",
            "APK 1.2.1: guarda las cookies al salir de la app para conservar la sesión.",
        ],
    },
    {
        "version": "3.9.5", "fecha": "2026-12-08", "titulo": "APK: dos direcciones de servidor (local y remota)",
        "cambios": [
            "La APK guarda dos direcciones, local (rebelion.local) y remota (Tailscale), y se elige entre Automático, Local o Remota sin volver a escribirlas.",
            "En modo Automático prueba primero la local y, si no responde, usa la remota.",
            "Se cambian desde Ajustes → Dirección del servidor, o desde la pantalla de reconexión.",
        ],
    },
    {
        "version": "3.9.4", "fecha": "2026-12-08", "titulo": "Cambiar el tipo de un producto al editarlo",
        "cambios": [
            "Al editar, ahora se puede pasar un producto a insumo líquido o receta (y al revés), por ejemplo para convertir un \"Fernet\" cargado como producto común en insumo.",
            "El cambio de tipo vuelve a cargar el stock con lo que indiques y lo deja registrado como ajuste en Movimientos.",
            "Un insumo que se usa en recetas no se puede convertir hasta sacarlo de ellas.",
        ],
    },
    {
        "version": "3.9.3", "fecha": "2026-12-07", "titulo": "Productos que están en stock pero no se venden",
        "cambios": [
            "Nueva casilla \"No se vende\" en el producto: marcada, el producto (botellas, packs, gaseosas) figura en Stock pero no aparece en Venta ni puede venderse.",
            "Los insumos líquidos (fernet, coca) siguen sin aparecer en Venta; las recetas descuentan de cada insumo según su porcentaje (ej.: vaso de fernet = 70 % coca + 30 % fernet).",
            "Stock: los productos que no se venden muestran \"No se vende\" y sin margen.",
        ],
    },
    {
        "version": "3.9.2", "fecha": "2026-12-07", "titulo": "Corrección de impresión de vales e imágenes en la APK",
        "cambios": [
            "Las imágenes (vales y logo) ahora se envían con ESC * (modo compatible) por defecto y con pausas entre bloques, para que la POS-58 no las imprima como caracteres sueltos.",
            "Nuevo selector en Ajustes → Impresora Bluetooth: Imagen compatible, Imagen estándar (GS v 0) o Solo texto grande (sin imágenes).",
            "Modo de texto grande: el vale se imprime con caracteres ampliados, sin imágenes, en cualquier impresora.",
        ],
    },
    {
        "version": "3.9.1", "fecha": "2026-12-06", "titulo": "Vales de letra grande e impresión directa",
        "cambios": [
            "Nuevo tipo de ticket \"Vale\": solo evento e ítem, con letra grande; un vale por unidad vendida (3 cervezas = 3 vales). Se elige entre Vale y Comprobante en Ajustes.",
            "Tipografía (6 estilos), tamaño del ítem y del evento, negrita, mayúsculas, línea extra y logo opcional editables, con vista previa en vivo y botón de vale de prueba.",
            "Al registrar una venta se imprime directo y se vuelve a la pantalla de venta, sin abrir la pestaña del ticket (en la APK por Bluetooth; en PC por impresión directa del navegador).",
            "La APK suma printImages: los vales se envían como imagen en una sola conexión Bluetooth, con corte entre vale y vale; las imágenes altas se envían por bloques.",
            "APK 1.1.0: ícono con el logo de Rebelión, dirección del servidor editable desde Ajustes (se prueba antes de guardar) y pantalla de reconexión si el servidor no responde.",
            "Venta: los productos se ordenan por uso (más vendidos en los últimos 60 días primero).",
        ],
    },
    {
        "version": "3.8.8", "fecha": "2026-12-06", "titulo": "Corrección del selector Bluetooth Android",
        "cambios": [
            "El permiso de dispositivos cercanos se solicita al tocar Elegir impresora y, al autorizarlo, se abre automáticamente la lista de dispositivos emparejados.",
            "Si Bluetooth está apagado, la app ofrece activarlo; si no hay dispositivos emparejados, ofrece abrir los ajustes Bluetooth de Android.",
            "Se muestran avisos claros ante permisos denegados y se conserva la selección de impresora en el celular.",
        ],
    },
    {
        "version": "3.8.6", "fecha": "2026-12-06", "titulo": "Aplicación Android e impresión Bluetooth POS-58",
        "cambios": [
            "Se incorpora proyecto Android nativo con WebView para conectarse al servidor Rebelión Stock.",
            "Selección de impresora Bluetooth emparejada y envío ESC/POS por Bluetooth clásico SPP.",
            "Los tickets de venta y balance pueden imprimirse desde la app, incluyendo el logo rasterizado; la impresión automática de venta respeta el interruptor del sistema.",
        ],
    },
    {
        "version": "3.8.5", "fecha": "2026-12-04", "titulo": "Tickets en formato 57 mm",
        "cambios": [
            "Los tickets (venta y cierre de evento) pasan a rollo de 57 mm, con la letra y el logo ajustados a la zona imprimible.",
        ],
    },
    {
        "version": "3.8.4", "fecha": "2026-12-04", "titulo": "Comprobante que imprime bien en cualquier impresora",
        "cambios": [
            "El comprobante de venta se arma como texto monoespaciado alineado (nombre a la izquierda, precio a la derecha), así no sale todo pegado cuando la impresora ignora los estilos.",
            "Nuevo ajuste «Ancho del comprobante» en Ajustes (32 caracteres para 58 mm, 42 para 80 mm).",
        ],
    },
    {
        "version": "3.8.3", "fecha": "2026-12-04", "titulo": "Diagnóstico de errores",
        "cambios": [
            "Con la variable REBELION_DEBUG=1 (solo pruebas) la pantalla de error muestra el detalle técnico.",
            "Pantalla de venta tolera productos con rendimiento o stock vacío.",
        ],
    },
    {
        "version": "3.8.2", "fecha": "2026-12-04", "titulo": "Importar en enteros y recuento más simple",
        "cambios": [
            "Importar stock: las cantidades son números enteros positivos (las líneas con decimales o cero se salteán y se avisan).",
            "Recuento: un campo vacío no hace nada; conserva lo ya cargado en vez de borrarlo.",
        ],
    },
    {
        "version": "3.8.1", "fecha": "2026-12-04", "titulo": "Listo para GitHub y Render",
        "cambios": [
            "Se agrega gunicorn (para Render) y los archivos de despliegue; en la PC y la NanoPi se sigue usando Waitress.",
        ],
    },
    {
        "version": "3.8.0", "fecha": "2026-12-03", "titulo": "Importar stock",
        "cambios": [
            "Stock → Importar: pegás una lista («35 Andes Ipa», una por línea, con costo y precio opcionales), ves la vista previa y confirmás. Los productos que ya existen suman al stock en vez de duplicarse; se hace un backup antes.",
        ],
    },
    {
        "version": "3.7.0", "fecha": "2026-12-02", "titulo": "Datos aparte, backups, recetas y recuento",
        "cambios": [
            "Los datos (base, fotos, clave de sesión y backups) viven en la carpeta «datos», al lado de la carpeta de la app. Actualizar la app ya no toca tu stock. La base de versiones anteriores se mueve sola la primera vez.",
            "Ajustes: las listas desplegables de los productos (categorías, unidades de stock y de venta) se pueden agregar, quitar y cambiar de leyenda; al renombrar, también se actualizan los productos que la usan.",
            "Backups: uno automático por día, otro al cerrar cada evento y antes de aplicar un recuento; botón «Hacer backup ahora», descarga de cada backup y de una copia completa (base + fotos). Se guardan los últimos 14.",
            "Recuento de stock: se carga lo contado, se cierra y calcula faltantes, sobrantes y balance neto a costo; avisa si el stock cambió durante el conteo; se aplica con un botón (movimiento «Recuento #n»), queda historial y se exporta a Excel.",
            "Insumos líquidos (en ml) y recetas: el fernet con coca se arma por porcentaje de cada insumo, con vaso de 500 ml, hielo (40 % por defecto) y merma opcional. Cada venta descuenta los insumos en proporción y congela el costo del vaso.",
            "Compras de insumos por botellas × tamaño en ml (el tamaño puede cambiar en cada compra); el costo por litro se recalcula con el promedio.",
            "Stock muestra litros y costo por litro de los insumos, y vasos disponibles y costo por vaso de las recetas.",
            "Código de venta simplificado (comentarios viejos eliminados).",
        ],
    },
    {
        "version": "3.6.0", "fecha": "2026-11-28", "titulo": "Permisos de invitado y nuevo Dashboard",
        "cambios": [
            "El invitado solo accede a Venta, Evento y Agenda; el resto de las pantallas y funciones son del administrador.",
            "El invitado ve el evento sin importes (sin caja, recaudación, gastos, bono ni resultado): solo responsables y unidades vendidas.",
            "Menú del invitado reducido a Venta, Evento y Agenda.",
            "Dashboard: el panel del evento vigente muestra recaudación, efectivo, transferencia, cantidad de ventas, últimas ventas y responsables, con acceso directo a Registrar venta.",
            "Dashboard sin evento vigente: botón para crear un evento.",
        ],
    },
    {
        "version": "3.5.0", "fecha": "2026-11-24", "titulo": "Pulido, móvil y tickets editables",
        "cambios": [
            "Nueva pantalla Versiones con el historial completo.",
            "Nueva pantalla Ajustes (admin): se editan los textos de los tickets y se restablecen a los originales.",
            "Tickets con el logo negro «Rebelión · Casa Socialista» (antes se veía blanco sobre blanco) y hoja de impresión de 80 mm.",
            "Móvil: las tablas pasan a tarjetas, así Editar y Eliminar en Stock ya no quedan cortados.",
            "Móvil: campos de fecha, hora y selectores con el mismo alto y sin desbordes; calendario con puntos.",
            "Móvil: fotos de hasta 10 MB, con aviso claro si se pasan.",
            "Evento: se corrigió la estructura rota de la página (sección de gastos duplicada y sin cerrar).",
            "Evento: los gastos se pueden eliminar desde el propio evento (admin).",
            "Venta: productos sin stock deshabilitados, no se envía una venta vacía y el botón no se puede tocar dos veces.",
            "Venta: nombres con comillas o símbolos ya no rompen la pantalla.",
            "Ticket de venta: botón para volver directo a Registrar venta.",
            "Pérdidas manuales de productos con rendimiento: ahora se muestran en la unidad de venta, igual que las del evento.",
            "Excel del evento: unidad correcta en pérdidas y gastos incluidos en el desglose.",
            "Contraseña de administrador incorrecta: ahora avisa en vez de entrar como invitado.",
            "La sesión sobrevive a reinicios del servidor; el tipo de letra se incluye en la app (funciona sin internet).",
            "Textos simplificados en todas las pantallas y estilos unificados (CSS ordenado, modo claro por variables).",
        ],
    },
    {
        "version": "3.4.4", "fecha": "", "titulo": "Cabecera compacta e impresión",
        "cambios": [
            "Cabecera compacta en el celular.",
            "Botón de impresión automática con estado visible (verde/rojo).",
        ],
    },
    {
        "version": "3.4.3", "fecha": "", "titulo": "Modo claro",
        "cambios": ["Modo claro con contraste real en tarjetas, formularios, botones y alertas."],
    },
    {
        "version": "3.4.2", "fecha": "", "titulo": "Adaptación móvil",
        "cambios": [
            "Venta táctil: catálogo de dos columnas, controles amplios y barra de pago fija abajo.",
            "Navegación y cabecera adaptadas a pantallas chicas.",
        ],
    },
    {
        "version": "3.4.0", "fecha": "", "titulo": "Modo Evento y tickets",
        "cambios": [
            "Los invitados entran directo a la venta cuando hay un evento vigente; el administrador conserva el Dashboard.",
            "Tema claro/oscuro con preferencia guardada en el navegador.",
            "Opción persistente para imprimir automáticamente el comprobante de cada venta.",
            "Cierre de evento con Bono Rebelión en el mismo paso y balance consolidado listo para imprimir.",
            "Tickets con el logo de Rebelión; el balance agrupa las ventas por producto.",
        ],
    },
    {
        "version": "3.3.1", "fecha": "", "titulo": "Fotos de productos",
        "cambios": [
            "Foto JPG, PNG o WEBP al crear o editar un producto; se muestra en las tarjetas de venta.",
            "Migración automática de la base para el campo de imagen.",
        ],
    },
    {
        "version": "3.3.0", "fecha": "", "titulo": "Ajustes de operación",
        "cambios": [
            "Balance de actividad imprimible en formato ticket de 80 mm.",
            "Gastos dentro de cada evento; Caja sale del menú.",
            "Venta rápida con botones de producto en lugar de lista desplegable.",
            "Acceso simple: cualquier nombre entra como invitado; la contraseña de administrador da acceso completo.",
        ],
    },
    {
        "version": "3.1.1", "fecha": "", "titulo": "Estética de marca",
        "cambios": [
            "Paleta, logo y tipografía de la marca real.",
            "Corregido el cálculo de ganancias del local, que no restaba gastos.",
            "Las ventas de disponibilidad libre ahora generan movimiento y aparecen en la exportación.",
            "Ventas y pérdidas con rendimiento se registran en la unidad de venta (ej.: 3 vasos y no 0,15 botella).",
            "El Excel del evento ahora resta los gastos, igual que la pantalla.",
        ],
    },
    {
        "version": "3.1.0", "fecha": "2026-09-27", "titulo": "Dashboard, ventas, responsables y agenda",
        "cambios": [
            "Dashboard simplificado: Caja disponible, Gastos y actividad de eventos.",
            "Después de una venta se vuelve a Registrar venta para cargar en cadena.",
            "Cada evento requiere al menos un responsable (General, Caja o Cocina) con turnos.",
            "Nueva Agenda con calendario mensual y próximas actividades.",
        ],
    },
    {
        "version": "3.0.1", "fecha": "", "titulo": "Corrección de disponibilidad libre",
        "cambios": ["Los productos de disponibilidad libre ya no aparecen con stock bajo."],
    },
    {
        "version": "3.0.0", "fecha": "2026-09-27", "titulo": "Rendimiento y disponibilidad libre",
        "cambios": [
            "El Bono Rebelión se carga únicamente al cerrar el evento.",
            "Unidad de stock y de venta con rendimiento (1 botella de fernet = 20 vasos).",
            "Disponibilidad libre para productos sin cantidad exacta (ej.: sanguches de bondiola).",
            "Ganancia neta = margen − pérdidas − gastos + bono. Caja = ventas + bonos − gastos.",
            "Las bases de V2 se migran solas al iniciar.",
        ],
    },
    {
        "version": "2.x", "fecha": "", "titulo": "Base del sistema",
        "cambios": [
            "Stock, eventos, ventas, pérdidas, caja y gastos, Bono Rebelión.",
            "Exportaciones a Excel y servidor Waitress.",
        ],
    },
]


def a_markdown():
    out = ["# Historial de versiones — Rebelión Stock\n"]
    for c in CAMBIOS:
        fecha = f" — {c['fecha']}" if c["fecha"] else ""
        out.append(f"## {c['version']}{fecha} · {c['titulo']}")
        out.extend(f"- {x}" for x in c["cambios"])
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    print(a_markdown())
