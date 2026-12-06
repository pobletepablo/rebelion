# Rebelión Stock

App Flask + SQLite para stock y ventas en eventos. Más detalles de uso en `LEEME.txt`.

## Correr en PC
`iniciar_rebelion.bat` (Windows) o `pip install -r requirements.txt && python app.py` → http://127.0.0.1:5000

## Datos
La base, las fotos y los backups van en la carpeta `datos` (al lado de la app) o donde diga `REBELION_DATA_DIR`. **Nunca se suben a git.**

## Render (para probar)
Usa `render.yaml`. Definí `REBELION_ADMIN_PASSWORD`. El disco gratis se borra en cada deploy: solo para pruebas.

## NanoPi
```
sudo bash nanopi/instalar_git.sh https://github.com/USUARIO/REPO.git     # una vez
sudo rebelion-actualizar                                                  # cada actualización (git pull)
```
Flujo: cambio → push a GitHub → prueba en Render → `rebelion-actualizar` en la NanoPi.

## Aplicación Android e impresión Bluetooth POS-58
El proyecto Android está en `android/`. Abrilo con Android Studio y seguí `android/README.md` para compilar la APK, configurar la URL del servidor y seleccionar la impresora emparejada `BlueTooth Printer`.
