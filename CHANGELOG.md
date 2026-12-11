# Historial de versiones — Rebelión Stock

## 3.13.0 — 2026-12-11 · Arqueo y ajustes de caja
- Arqueo de caja con diferencia en vivo, ingresos/egresos sueltos con motivo, historial y hoja "Ajustes" en el Excel.

## 3.12.0 — 2026-12-10 · Tickets temáticos: imagen propia, tamaño y fondo
- Imagen propia en lugar del logo, con tamaño regulable.
- La imagen como fondo de vale y comprobante, con contraste y claridad.

## 3.11.0 — 2026-12-10 · Vale único por venta y ventas sin cargo
- Un solo vale por venta con la lista de productos (menos papel); tamaño de la lista y formato configurables.
- Medio de pago "Sin cargo": descuenta stock, no suma a la caja, con confirmación y registro.

## 3.10.9 — 2026-12-10 · Eliminar eventos, editar gastos y productos sin vale
- Eliminar evento (con opción de devolver el stock) y editar gastos de la caja.
- Opción "No se imprime" por producto: sin vale.

## 3.10.8 — 2026-12-09 · Venta en horizontal más parecida a la PC
- En horizontal se ve la barra superior compacta; productos a la izquierda, carrito y total a la derecha, pago en una barra abajo.

## 3.10.7 — 2026-12-09 · APK: si no conecta, pregunta qué IP usar
- APK 1.2.5: sin conexión aparece un cuadro que pide la IP de la Raspberry (Conectar / Reintentar / Más opciones).

## 3.10.6 — 2026-12-09 · APK: cambiar la dirección del servidor siempre se puede
- APK 1.2.4: mantener apretada 2 s la esquina superior izquierda (o la tecla Menú) abre las direcciones del servidor, aunque la página no cargue.
- La pantalla "No se pudo conectar" explica que en tablets y Androids viejos hay que usar la IP en vez de rebelion.local.

## 3.10.5 — 2026-12-09 · Compatibilidad con tablets viejas (Fire HD 8, Android 5)
- APK 1.2.3 instalable desde Android 5.1 (minSdk 22).
- Página /diagnostico y aviso para navegadores demasiado viejos.
- Menos dependencia de JavaScript/CSS muy nuevos.

## 3.10.4 — 2026-12-09 · Agenda: horarios que pasan la medianoche
- Se pueden cargar actividades de 17:00 a 00:00 (el fin menor que el inicio vale como "al día siguiente").

## 3.10.3 — 2026-12-09 · Ícono en la pestaña del navegador
- Favicon con la "Я" del logo (pestaña, favoritos y pantalla de inicio del celular).

## 3.10.2 — 2026-12-09 · Venta con el celular acostado
- Venta en horizontal: productos a la izquierda, cobro a la derecha, sin menú superior.

## 3.10.1 — 2026-12-08 · Textos en blanco, prueba de impresión y rotación en la APK
- Textos del ticket que se pueden dejar en blanco (contacto, pies, títulos).
- "Imprimir prueba" imprime vale o comprobante según el tipo elegido.
- Atajo "Venta" primero en el menú del administrador (con evento abierto).
- APK 1.2.2: rotar el celular ya no vuelve al inicio.

## 3.10.0 — 2026-12-08 · Anular ventas, venta a pantalla completa, insumos en botellas
- Anular venta (barra posterior a la venta y lista Ventas por evento); devuelve el stock y deja el registro en anuladas.
- Pantalla de venta a pantalla completa, sin scroll de página.
- Insumos: tamaño de botella editable; stock, mínimo y ajustes en botellas.
- Mantener conectado en el ingreso. APK 1.2.1 (cookies persistentes).

## 3.9.5 — 2026-12-08 · APK: dos direcciones de servidor
- Direcciones local y remota (Tailscale) guardadas; modo Automático, Local o Remota.
- Automático prueba primero la local y, si no responde, la remota.

## 3.9.4 — 2026-12-08 · Cambiar el tipo de un producto al editarlo
- Al editar se puede pasar un producto a insumo líquido o receta (y al revés); el stock se recarga y queda como ajuste.
- Un insumo usado en recetas no se puede convertir hasta sacarlo de ellas.

## 3.9.3 — 2026-12-07 · Productos que están en stock pero no se venden
- Casilla "No se vende" en el producto: marcada, figura en Stock pero no en Venta.
- Recetas e insumos líquidos: sin cambios (el vaso descuenta de cada insumo por porcentaje).

## 3.9.2 — 2026-12-07 · Corrección de impresión de vales e imágenes en la APK
- Imágenes (vales y logo) por ESC * (compatible) con pausas entre bloques, para evitar caracteres sueltos en la POS-58.
- Selector en Ajustes → Impresora Bluetooth: imagen compatible, imagen estándar o solo texto grande.
- Modo de texto grande: vale sin imágenes, en cualquier impresora.

## 3.9.1 — 2026-12-06 · Vales de letra grande e impresión directa
- Nuevo tipo de ticket "Vale": solo evento e ítem, con letra grande; un vale por unidad vendida. Se elige Vale o Comprobante en Ajustes.
- Tipografía (6 estilos), tamaño del ítem y del evento, negrita, mayúsculas, línea extra y logo opcional editables, con vista previa en vivo y vale de prueba.
- Al registrar una venta se imprime directo y se vuelve a Venta, sin abrir la pestaña del ticket.
- La APK suma printImages (vales como imagen, una sola conexión, corte entre vales).
- APK 1.1.0: ícono con el logo, dirección del servidor editable desde Ajustes (con prueba) y pantalla de reconexión.
- Venta: productos ordenados por uso (últimos 60 días).

## 3.8.8 — 2026-12-06 · Corrección del selector Bluetooth Android
- El permiso de dispositivos cercanos se solicita al tocar Elegir impresora y, al autorizarlo, se abre automáticamente la lista de dispositivos emparejados.
- Si Bluetooth está apagado, la app ofrece activarlo; si no hay dispositivos emparejados, ofrece abrir los ajustes Bluetooth de Android.
- Se muestran avisos claros ante permisos denegados y se conserva la selección de impresora en el celular.

## 3.8.6 — 2026-12-06 · Aplicación Android e impresión Bluetooth POS-58
- Se incorpora proyecto Android nativo con WebView para conectarse al servidor Rebelión Stock.
- Selección de impresora Bluetooth emparejada y envío ESC/POS por Bluetooth clásico SPP.
- Los tickets de venta y balance pueden imprimirse desde la app, incluyendo el logo rasterizado; la impresión automática de venta respeta el interruptor del sistema.

## 3.8.5 — 2026-12-04 · Tickets en formato 57 mm
- Los tickets (venta y cierre de evento) pasan a rollo de 57 mm, con la letra y el logo ajustados a la zona imprimible.

## 3.8.4 — 2026-12-04 · Comprobante que imprime bien en cualquier impresora
- El comprobante de venta se arma como texto monoespaciado alineado (nombre a la izquierda, precio a la derecha), así no sale todo pegado cuando la impresora ignora los estilos.
- Nuevo ajuste «Ancho del comprobante» en Ajustes (32 caracteres para 58 mm, 42 para 80 mm).

## 3.8.3 — 2026-12-04 · Diagnóstico de errores
- Con la variable REBELION_DEBUG=1 (solo pruebas) la pantalla de error muestra el detalle técnico.
- Pantalla de venta tolera productos con rendimiento o stock vacío.

## 3.8.2 — 2026-12-04 · Importar en enteros y recuento más simple
- Importar stock: las cantidades son números enteros positivos (las líneas con decimales o cero se salteán y se avisan).
- Recuento: un campo vacío no hace nada; conserva lo ya cargado en vez de borrarlo.

## 3.8.1 — 2026-12-04 · Listo para GitHub y Render
- Se agrega gunicorn (para Render) y los archivos de despliegue; en la PC y la NanoPi se sigue usando Waitress.

## 3.8.0 — 2026-12-03 · Importar stock
- Stock → Importar: pegás una lista («35 Andes Ipa», una por línea, con costo y precio opcionales), ves la vista previa y confirmás. Los productos que ya existen suman al stock en vez de duplicarse; se hace un backup antes.

## 3.7.0 — 2026-12-02 · Datos aparte, backups, recetas y recuento
- Los datos (base, fotos, clave de sesión y backups) viven en la carpeta «datos», al lado de la carpeta de la app. Actualizar la app ya no toca tu stock. La base de versiones anteriores se mueve sola la primera vez.
- Ajustes: las listas desplegables de los productos (categorías, unidades de stock y de venta) se pueden agregar, quitar y cambiar de leyenda; al renombrar, también se actualizan los productos que la usan.
- Backups: uno automático por día, otro al cerrar cada evento y antes de aplicar un recuento; botón «Hacer backup ahora», descarga de cada backup y de una copia completa (base + fotos). Se guardan los últimos 14.
- Recuento de stock: se carga lo contado, se cierra y calcula faltantes, sobrantes y balance neto a costo; avisa si el stock cambió durante el conteo; se aplica con un botón (movimiento «Recuento #n»), queda historial y se exporta a Excel.
- Insumos líquidos (en ml) y recetas: el fernet con coca se arma por porcentaje de cada insumo, con vaso de 500 ml, hielo (40 % por defecto) y merma opcional. Cada venta descuenta los insumos en proporción y congela el costo del vaso.
- Compras de insumos por botellas × tamaño en ml (el tamaño puede cambiar en cada compra); el costo por litro se recalcula con el promedio.
- Stock muestra litros y costo por litro de los insumos, y vasos disponibles y costo por vaso de las recetas.
- Código de venta simplificado (comentarios viejos eliminados).

## 3.6.0 — 2026-11-28 · Permisos de invitado y nuevo Dashboard
- El invitado solo accede a Venta, Evento y Agenda; el resto de las pantallas y funciones son del administrador.
- El invitado ve el evento sin importes (sin caja, recaudación, gastos, bono ni resultado): solo responsables y unidades vendidas.
- Menú del invitado reducido a Venta, Evento y Agenda.
- Dashboard: el panel del evento vigente muestra recaudación, efectivo, transferencia, cantidad de ventas, últimas ventas y responsables, con acceso directo a Registrar venta.
- Dashboard sin evento vigente: botón para crear un evento.

## 3.5.0 — 2026-11-24 · Pulido, móvil y tickets editables
- Nueva pantalla Versiones con el historial completo.
- Nueva pantalla Ajustes (admin): se editan los textos de los tickets y se restablecen a los originales.
- Tickets con el logo negro «Rebelión · Casa Socialista» (antes se veía blanco sobre blanco) y hoja de impresión de 80 mm.
- Móvil: las tablas pasan a tarjetas, así Editar y Eliminar en Stock ya no quedan cortados.
- Móvil: campos de fecha, hora y selectores con el mismo alto y sin desbordes; calendario con puntos.
- Móvil: fotos de hasta 10 MB, con aviso claro si se pasan.
- Evento: se corrigió la estructura rota de la página (sección de gastos duplicada y sin cerrar).
- Evento: los gastos se pueden eliminar desde el propio evento (admin).
- Venta: productos sin stock deshabilitados, no se envía una venta vacía y el botón no se puede tocar dos veces.
- Venta: nombres con comillas o símbolos ya no rompen la pantalla.
- Ticket de venta: botón para volver directo a Registrar venta.
- Pérdidas manuales de productos con rendimiento: ahora se muestran en la unidad de venta, igual que las del evento.
- Excel del evento: unidad correcta en pérdidas y gastos incluidos en el desglose.
- Contraseña de administrador incorrecta: ahora avisa en vez de entrar como invitado.
- La sesión sobrevive a reinicios del servidor; el tipo de letra se incluye en la app (funciona sin internet).
- Textos simplificados en todas las pantallas y estilos unificados (CSS ordenado, modo claro por variables).

## 3.4.4 · Cabecera compacta e impresión
- Cabecera compacta en el celular.
- Botón de impresión automática con estado visible (verde/rojo).

## 3.4.3 · Modo claro
- Modo claro con contraste real en tarjetas, formularios, botones y alertas.

## 3.4.2 · Adaptación móvil
- Venta táctil: catálogo de dos columnas, controles amplios y barra de pago fija abajo.
- Navegación y cabecera adaptadas a pantallas chicas.

## 3.4.0 · Modo Evento y tickets
- Los invitados entran directo a la venta cuando hay un evento vigente; el administrador conserva el Dashboard.
- Tema claro/oscuro con preferencia guardada en el navegador.
- Opción persistente para imprimir automáticamente el comprobante de cada venta.
- Cierre de evento con Bono Rebelión en el mismo paso y balance consolidado listo para imprimir.
- Tickets con el logo de Rebelión; el balance agrupa las ventas por producto.

## 3.3.1 · Fotos de productos
- Foto JPG, PNG o WEBP al crear o editar un producto; se muestra en las tarjetas de venta.
- Migración automática de la base para el campo de imagen.

## 3.3.0 · Ajustes de operación
- Balance de actividad imprimible en formato ticket de 80 mm.
- Gastos dentro de cada evento; Caja sale del menú.
- Venta rápida con botones de producto en lugar de lista desplegable.
- Acceso simple: cualquier nombre entra como invitado; la contraseña de administrador da acceso completo.

## 3.1.1 · Estética de marca
- Paleta, logo y tipografía de la marca real.
- Corregido el cálculo de ganancias del local, que no restaba gastos.
- Las ventas de disponibilidad libre ahora generan movimiento y aparecen en la exportación.
- Ventas y pérdidas con rendimiento se registran en la unidad de venta (ej.: 3 vasos y no 0,15 botella).
- El Excel del evento ahora resta los gastos, igual que la pantalla.

## 3.1.0 — 2026-09-27 · Dashboard, ventas, responsables y agenda
- Dashboard simplificado: Caja disponible, Gastos y actividad de eventos.
- Después de una venta se vuelve a Registrar venta para cargar en cadena.
- Cada evento requiere al menos un responsable (General, Caja o Cocina) con turnos.
- Nueva Agenda con calendario mensual y próximas actividades.

## 3.0.1 · Corrección de disponibilidad libre
- Los productos de disponibilidad libre ya no aparecen con stock bajo.

## 3.0.0 — 2026-09-27 · Rendimiento y disponibilidad libre
- El Bono Rebelión se carga únicamente al cerrar el evento.
- Unidad de stock y de venta con rendimiento (1 botella de fernet = 20 vasos).
- Disponibilidad libre para productos sin cantidad exacta (ej.: sanguches de bondiola).
- Ganancia neta = margen − pérdidas − gastos + bono. Caja = ventas + bonos − gastos.
- Las bases de V2 se migran solas al iniciar.

## 2.x · Base del sistema
- Stock, eventos, ventas, pérdidas, caja y gastos, Bono Rebelión.
- Exportaciones a Excel y servidor Waitress.

## V3.9.0 – Tickets configurables y venta visual
- Editor de tickets: activar/desactivar logo, ajustar ancho, editar título, textos adicionales, pie y ancho de papel.
- Logo desactivado por defecto para priorizar impresión de texto estable en POS-58; si se activa, se compone sobre fondo blanco antes de rasterizar.
- APK: URL inicial predeterminada `http://rebelion.local:5000/`.
- Cambio de URL oculto: tocar siete veces la opción de versión en el menú de la APK.
- Venta: productos seleccionados resaltados con borde y círculo de cantidad en la esquina.
