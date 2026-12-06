# Rebelión Stock para Android – impresión Bluetooth POS-58

Este módulo agrega una aplicación Android nativa (WebView + puente Bluetooth clásico ESC/POS) al proyecto Flask existente.

## Preparación
1. Abrir la carpeta `android/` con Android Studio (JDK 17 recomendado).
2. Dejar que Gradle descargue el plugin Android.
3. Compilar `app` → `Build APK(s)`.
4. Instalar la APK en el teléfono.
5. Iniciar Rebelión Stock en la PC/servidor y conectar el teléfono a la misma red (o usar la URL pública HTTPS).
6. En la app, menú ⋮ → **Configurar servidor**, ingresar `http://IP-DE-LA-PC:5000`.
7. Emparejar `BlueTooth Printer` desde Ajustes Bluetooth de Android. PIN informado: `1234`.
8. En Rebelión Stock, entrar a **Ajustes → Impresora Bluetooth** y tocar **Elegir impresora**. En Android 12 o superior, aceptar el permiso de dispositivos cercanos; luego se abre automáticamente la lista de dispositivos emparejados. Si Bluetooth está apagado, la app ofrece activarlo. Si la lista está vacía, usar **Abrir Bluetooth** para vincular primero la POS-58.
9. Desde ese mismo apartado, tocar **Imprimir prueba**. Luego abrir un ticket y tocar **Imprimir**. Si el interruptor de impresión automática está verde, el ticket individual se envía automáticamente al cargar.

## Detalles técnicos
- Bluetooth clásico RFCOMM / SPP (`00001101-0000-1000-8000-00805F9B34FB`).
- Comandos ESC/POS: inicialización, logo raster monocromo, texto CP850, avance y corte.
- El teléfono debe tener la impresora emparejada previamente en Android.
- La APK conserva la URL del servidor y la impresora seleccionada.
- El permiso `BLUETOOTH_CONNECT` se solicita en Android 12 o superior.

## Corrección del selector (V3.8.8)
- El permiso Bluetooth ya no se solicita al iniciar la app: se solicita cuando el usuario toca **Elegir impresora**.
- Al conceder el permiso, el selector se abre sin exigir un segundo toque.
- Se manejan los casos de Bluetooth apagado y de lista de dispositivos emparejados vacía.

## Limitaciones de esta primera integración
- Está preparada para POS-58 Bluetooth clásico SPP. Si el dispositivo anuncia BLE en vez de SPP, habrá que adaptar el transporte.
- El logo se imprime como imagen raster; el resultado depende de la resolución del logo y del firmware de la impresora.
- No se pudo compilar ni probar físicamente desde este entorno: la compilación final debe hacerse en Android Studio y probarse con la TTPOS58UB real.
- El campo PIN `1234` es para el emparejamiento del sistema Android; la app no almacena ni transmite ese PIN.
