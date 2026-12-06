package ar.rebelion.stock;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothSocket;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.os.Build;
import android.os.Bundle;
import android.view.Menu;
import android.view.MenuItem;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.OutputStream;
import java.nio.charset.Charset;
import java.util.ArrayList;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends Activity {
    private static final int REQ_BT = 41;
    private static final int REQ_ENABLE_BT = 42;
    private boolean openPrinterAfterPermission = false;
    private static final UUID SPP = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB");
    private WebView web;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private SharedPreferences prefs;
    private int hiddenConfigTaps = 0;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("rebelion", MODE_PRIVATE);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient());
        web.addJavascriptInterface(new PrinterBridge(), "AndroidPrinter");
        setContentView(web);
        String url = prefs.getString("server_url", "http://rebelion.local:5000/");
        web.loadUrl(url);
    }

    private void requestBtPermission() {
        if (Build.VERSION.SDK_INT >= 31 && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
            openPrinterAfterPermission = true;
            requestPermissions(new String[]{Manifest.permission.BLUETOOTH_CONNECT}, REQ_BT);
        } else {
            choosePrinter();
        }
    }

    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_BT) {
            boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
            if (granted && openPrinterAfterPermission) {
                openPrinterAfterPermission = false;
                choosePrinter();
            } else {
                openPrinterAfterPermission = false;
                Toast.makeText(this, "Sin permiso de dispositivos cercanos no se puede elegir la impresora. Habilitalo en permisos de la app.", Toast.LENGTH_LONG).show();
            }
        }
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, android.content.Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_ENABLE_BT) {
            if (resultCode == RESULT_OK) showBondedPrinters();
            else Toast.makeText(this, "Bluetooth sigue apagado. Activá Bluetooth para elegir la POS-58.", Toast.LENGTH_LONG).show();
        }
    }

    @Override public boolean onCreateOptionsMenu(Menu menu) {
        menu.add("Rebelión · v1.0.3").setShowAsAction(MenuItem.SHOW_AS_ACTION_NEVER);
        menu.add("Recargar").setShowAsAction(MenuItem.SHOW_AS_ACTION_NEVER);
        return true;
    }
    @Override public boolean onOptionsItemSelected(MenuItem item) {
        if ("Rebelión · v1.0.3".contentEquals(item.getTitle())) {
            hiddenConfigTaps++;
            if (hiddenConfigTaps >= 7) { hiddenConfigTaps = 0; configureServer(); }
            else Toast.makeText(this, "Rebelión Stock", Toast.LENGTH_SHORT).show();
            return true;
        }
        if ("Recargar".contentEquals(item.getTitle())) { web.reload(); return true; }
        return super.onOptionsItemSelected(item);
    }

    private void configureServer() {
        EditText input = new EditText(this);
        input.setSingleLine(true); input.setHint("http://IP-DE-LA-PC:5000");
        input.setText(prefs.getString("server_url", "http://rebelion.local:5000/"));
        new AlertDialog.Builder(this).setTitle("Dirección de Rebelión Stock")
            .setMessage("Ingresá la dirección donde está funcionando el servidor Flask.")
            .setView(input).setNegativeButton("Cancelar", null).setPositiveButton("Guardar", (d,w) -> {
                String url = input.getText().toString().trim();
                if (!url.startsWith("http://") && !url.startsWith("https://")) url = "http://" + url;
                prefs.edit().putString("server_url", url).apply(); web.loadUrl(url);
            }).show();
    }

    private boolean hasBtPermission() {
        return Build.VERSION.SDK_INT < 31 || checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) == PackageManager.PERMISSION_GRANTED;
    }
    private void choosePrinter() {
        if (!hasBtPermission()) { requestBtPermission(); return; }
        BluetoothAdapter adapter = BluetoothAdapter.getDefaultAdapter();
        if (adapter == null) { Toast.makeText(this, "Este celular no tiene Bluetooth disponible.", Toast.LENGTH_LONG).show(); return; }
        try {
            if (!adapter.isEnabled()) {
                Toast.makeText(this, "Activá Bluetooth para buscar la POS-58.", Toast.LENGTH_SHORT).show();
                startActivityForResult(new android.content.Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE), REQ_ENABLE_BT);
                return;
            }
            showBondedPrinters();
        } catch (SecurityException e) {
            Toast.makeText(this, "Android no autorizó el acceso a dispositivos Bluetooth. Revisá los permisos de Rebelión Stock.", Toast.LENGTH_LONG).show();
        }
    }

    private void showBondedPrinters() {
        if (!hasBtPermission()) { requestBtPermission(); return; }
        BluetoothAdapter adapter = BluetoothAdapter.getDefaultAdapter();
        try {
            Set<BluetoothDevice> bonded = adapter.getBondedDevices();
            ArrayList<BluetoothDevice> devices = new ArrayList<>(); ArrayList<String> labels = new ArrayList<>();
            for (BluetoothDevice d : bonded) { devices.add(d); labels.add(d.getName() + "\n" + d.getAddress()); }
            if (devices.isEmpty()) {
                new AlertDialog.Builder(this).setTitle("No hay dispositivos emparejados")
                    .setMessage("Primero vinculá BlueTooth Printer desde Ajustes de Android → Bluetooth y después volvé a elegirla acá.")
                    .setNegativeButton("Cancelar", null)
                    .setPositiveButton("Abrir Bluetooth", (dialog, which) -> startActivity(new android.content.Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS)))
                    .show();
                return;
            }
            new AlertDialog.Builder(this).setTitle("Seleccionar impresora Bluetooth")
                .setItems(labels.toArray(new String[0]), (dialog, which) -> {
                    prefs.edit().putString("printer_mac", devices.get(which).getAddress()).putString("printer_name", devices.get(which).getName()).apply();
                    Toast.makeText(this,"Impresora seleccionada: " + devices.get(which).getName(),Toast.LENGTH_LONG).show();
                    web.evaluateJavascript("if(window.updateAndroidPrinterStatus){window.updateAndroidPrinterStatus();}", null);
                }).show();
        } catch (SecurityException e) { Toast.makeText(this,"Falta permiso para acceder a dispositivos Bluetooth. Revisá los permisos de la app.",Toast.LENGTH_LONG).show(); }
    }

    public class PrinterBridge {
        @JavascriptInterface public String printerName() { return prefs.getString("printer_name", ""); }
        @JavascriptInterface public void selectPrinter() { runOnUiThread(() -> requestBtPermission()); }
        @JavascriptInterface public void testPrint() { printTicket("REBELIÓN\nPRUEBA DE IMPRESIÓN\nPOS-58 · 58 mm\n\n", null); }
        @JavascriptInterface public void printTicket(String text, String logoDataUrl) {
            io.execute(() -> {
                try {
                    if (text == null || text.trim().isEmpty()) throw new Exception("el ticket llegó vacío desde Rebelión");
                    sendToPrinter(text, logoDataUrl);
                    runOnUiThread(() -> Toast.makeText(MainActivity.this, logoDataUrl == null ? "Ticket enviado (solo texto)" : "Ticket enviado con logo",Toast.LENGTH_SHORT).show());
                } catch (Exception e) {
                    runOnUiThread(() -> Toast.makeText(MainActivity.this,"No se pudo imprimir: " + e.getMessage(),Toast.LENGTH_LONG).show());
                }
            });
        }
        /** Vales: recibe un arreglo JSON de imágenes (data URL PNG de 384 px) y las imprime en una sola conexión. */
        @JavascriptInterface public void printImages(String jsonArray) {
            io.execute(() -> {
                try {
                    org.json.JSONArray arr = new org.json.JSONArray(jsonArray);
                    if (arr.length() == 0) throw new Exception("no hay vales para imprimir");
                    String[] imgs = new String[arr.length()];
                    for (int i = 0; i < imgs.length; i++) imgs[i] = arr.getString(i);
                    sendImages(imgs);
                    final int n = imgs.length;
                    runOnUiThread(() -> Toast.makeText(MainActivity.this, n == 1 ? "Vale enviado" : n + " vales enviados", Toast.LENGTH_SHORT).show());
                } catch (Exception e) {
                    runOnUiThread(() -> Toast.makeText(MainActivity.this, "No se pudo imprimir: " + e.getMessage(), Toast.LENGTH_LONG).show());
                }
            });
        }
    }

    private void sendImages(String[] dataUrls) throws Exception {
        if (!hasBtPermission()) throw new Exception("falta permiso Bluetooth");
        String mac = prefs.getString("printer_mac", "");
        if (mac.isEmpty()) throw new Exception("primero elegí la impresora desde el menú ⋮");
        BluetoothDevice device = BluetoothAdapter.getDefaultAdapter().getRemoteDevice(mac);
        BluetoothSocket socket = device.createRfcommSocketToServiceRecord(SPP);
        try {
            socket.connect();
            OutputStream out = socket.getOutputStream();
            out.write(new byte[]{0x1B,0x40});
            for (String url : dataUrls) {
                int comma = url.indexOf(',');
                if (!url.startsWith("data:image/") || comma < 0) continue;
                byte[] raw = android.util.Base64.decode(url.substring(comma+1), android.util.Base64.DEFAULT);
                Bitmap bmp = BitmapFactory.decodeByteArray(raw,0,raw.length);
                if (bmp == null) continue;
                writeRaster(out, bmp); bmp.recycle();
                out.write(new byte[]{10,10,10,0x1D,0x56,0x00}); // avance y corte entre vales
                out.flush();
                Thread.sleep(250); // la impresora termina cada vale antes de recibir el siguiente
            }
            out.flush();
        } finally { try { socket.close(); } catch (Exception ignored) {} }
    }

    private void sendToPrinter(String text, String logoDataUrl) throws Exception {
        if (!hasBtPermission()) throw new Exception("falta permiso Bluetooth");
        String mac = prefs.getString("printer_mac", "");
        if (mac.isEmpty()) throw new Exception("primero elegí la impresora desde el menú ⋮");
        BluetoothDevice device = BluetoothAdapter.getDefaultAdapter().getRemoteDevice(mac);
        BluetoothSocket socket = device.createRfcommSocketToServiceRecord(SPP);
        try {
            socket.connect();
            OutputStream out = socket.getOutputStream();
            out.write(new byte[]{0x1B,0x40}); // ESC @ inicializar
            if (logoDataUrl != null && logoDataUrl.startsWith("data:image/")) {
                int comma = logoDataUrl.indexOf(',');
                if (comma > 0) {
                    byte[] raw = android.util.Base64.decode(logoDataUrl.substring(comma+1), android.util.Base64.DEFAULT);
                    Bitmap bmp = BitmapFactory.decodeByteArray(raw,0,raw.length);
                    if (bmp != null) { writeRaster(out, bmp); bmp.recycle(); out.write(new byte[]{10,10}); }
                }
            }
            String printable = text.replace("\r\n", "\n").replace("\r", "\n");
            out.write(printable.getBytes(Charset.forName("CP850")));
            out.write(new byte[]{10,10,10,0x1D,0x56,0x00}); // avance y corte
            out.flush();
        } finally { try { socket.close(); } catch (Exception ignored) {} }
    }

    private void writeRaster(OutputStream out, Bitmap source) throws Exception {
        int width = Math.min(384, source.getWidth());
        int height = Math.max(1, source.getHeight() * width / source.getWidth());
        Bitmap b = Bitmap.createScaledBitmap(source,width,height,true);
        int bytesPerRow = (width + 7) / 8;
        final int BLOQUE = 200; // filas por comando: evita que la POS-58 se trabe con imágenes altas
        ByteArrayOutputStream row = new ByteArrayOutputStream(bytesPerRow);
        for (int y0=0; y0<height; y0+=BLOQUE) {
            int h = Math.min(BLOQUE, height - y0);
            out.write(new byte[]{0x1D,0x76,0x30,0x00,(byte)(bytesPerRow & 0xff),(byte)((bytesPerRow >> 8)&0xff),(byte)(h&0xff),(byte)((h>>8)&0xff)});
            for (int y=y0;y<y0+h;y++) {
                row.reset();
                for (int xByte=0;xByte<bytesPerRow;xByte++) {
                    int value=0;
                    for (int bit=0;bit<8;bit++) {
                        int x=xByte*8+bit;
                        if (x<width) {
                            int c=b.getPixel(x,y); int a=android.graphics.Color.alpha(c);
                            int red=(android.graphics.Color.red(c)*a+255*(255-a))/255;
                            int green=(android.graphics.Color.green(c)*a+255*(255-a))/255;
                            int blue=(android.graphics.Color.blue(c)*a+255*(255-a))/255;
                            int gray=(red*299+green*587+blue*114)/1000;
                            if (gray<160) value |= (0x80 >> bit);
                        }
                    }
                    row.write(value);
                }
                out.write(row.toByteArray());
            }
        }
        b.recycle();
    }

    @Override public void onBackPressed() { if (web.canGoBack()) web.goBack(); else super.onBackPressed(); }
    @Override protected void onDestroy() { io.shutdown(); web.destroy(); super.onDestroy(); }
}
