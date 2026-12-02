package com.example.asaiapp;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ProgressBar;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import androidx.activity.EdgeToEdge;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.localbroadcastmanager.content.LocalBroadcastManager;

import org.eclipse.paho.client.mqttv3.IMqttActionListener;
import org.eclipse.paho.client.mqttv3.IMqttDeliveryToken;
import org.eclipse.paho.client.mqttv3.IMqttToken;
import org.eclipse.paho.client.mqttv3.MqttAsyncClient;
import org.eclipse.paho.client.mqttv3.MqttCallbackExtended;
import org.eclipse.paho.client.mqttv3.MqttClient;
import org.eclipse.paho.client.mqttv3.MqttConnectOptions;
import org.eclipse.paho.client.mqttv3.MqttException;
import org.eclipse.paho.client.mqttv3.MqttMessage;
import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class MainActivity extends AppCompatActivity {

    private static final String PREFS_NAME = "ASAI_PREFS";
    private static final String KEY_SERVER_URL = "server_url";
    private static final String DEFAULT_SERVER_URL = "http://192.168.43.1:8000";
    private static final String PERM_LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK";
    private static final int REQ_LOCAL_NETWORK = 101;

    private TextView txtTemperature, txtHumidity, txtExteriorEnv, txtWaterLevel, txtVpd;
    private TextView txtMqttStatus, txtActuatorStatus, txtActiveCrop, txtAiReportResult, txtChatAnswer;
    private ProgressBar progressWaterLevel;
    private Button btnPumpOn, btnPumpOff, btnVentOpen, btnVentClose, btnDoseNutrients;
    private Button btnGenerateReport, btnApplyCrop, btnSendChat, btnSaveServerUrl;
    private Spinner spinnerCrop;
    private EditText edtCustomCrop, edtChatQuestion, edtServerUrl;
    private MqttAsyncClient mqttClient;

    private float currentWaterLevel = 100.0f;
    private String currentExtTemp = "--";
    private String currentExtHum = "--";
    private String currentVpd = "--";
    private String currentPressure = "--";
    private String currentPumpState = "OFF";
    private String lastReportParamsJson = null;

    private final Handler reconnectHandler = new Handler(Looper.getMainLooper());
    private final ExecutorService httpExecutor = Executors.newSingleThreadExecutor();
    private boolean isDestroyedFlag = false;
    private boolean lowWaterAlertShown = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        setContentView(R.layout.activity_main);
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.main), (v, insets) -> {
            Insets systemBars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(systemBars.left, systemBars.top, systemBars.right, systemBars.bottom);
            return insets;
        });

        txtTemperature = findViewById(R.id.txtTemperature);
        txtHumidity = findViewById(R.id.txtHumidity);
        txtExteriorEnv = findViewById(R.id.txtExteriorEnv);
        txtWaterLevel = findViewById(R.id.txtWaterLevel);
        txtVpd = findViewById(R.id.txtVpd);
        txtMqttStatus = findViewById(R.id.txtMqttStatus);
        txtActuatorStatus = findViewById(R.id.txtActuatorStatus);
        txtActiveCrop = findViewById(R.id.txtActiveCrop);
        txtAiReportResult = findViewById(R.id.txtAiReportResult);
        txtChatAnswer = findViewById(R.id.txtChatAnswer);
        progressWaterLevel = findViewById(R.id.progressWaterLevel);

        btnPumpOn = findViewById(R.id.btnPumpOn);
        btnPumpOff = findViewById(R.id.btnPumpOff);
        btnVentOpen = findViewById(R.id.btnVentOpen);
        btnVentClose = findViewById(R.id.btnVentClose);
        btnDoseNutrients = findViewById(R.id.btnDoseNutrients);

        btnGenerateReport = findViewById(R.id.btnGenerateReport);
        btnApplyCrop = findViewById(R.id.btnApplyCrop);
        btnSendChat = findViewById(R.id.btnSendChat);
        btnSaveServerUrl = findViewById(R.id.btnSaveServerUrl);

        spinnerCrop = findViewById(R.id.spinnerCrop);
        edtCustomCrop = findViewById(R.id.edtCustomCrop);
        edtChatQuestion = findViewById(R.id.edtChatQuestion);
        edtServerUrl = findViewById(R.id.edtServerUrl);

        setupCropSpinner();
        setupServerConfig();
        ensureLocalNetworkPermission();
        setupControlButtons();
        setupAiControls();
        connectToMqtt();
        fetchActiveProfileFromServer();

        LocalBroadcastManager.getInstance(this).registerReceiver(
                mqttReceiver,
                new IntentFilter("mqtt_data")
        );
    }

    private void setupCropSpinner() {
        String[] crops = new String[]{
                "Frutilla Hidropónica (Fragaria x ananassa)",
                "Lechuga Hidropónica",
                "Albahaca",
                "Menta",
                "Espinaca",
                "Tomate Cherry",
                "Cilantro",
                "Orquídea Phalaenopsis"
        };
        ArrayAdapter<String> adapter = new ArrayAdapter<>(
                this,
                android.R.layout.simple_spinner_item,
                crops
        );
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        spinnerCrop.setAdapter(adapter);
    }

    private void setupServerConfig() {
        SharedPreferences prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
        String saved = prefs.getString(KEY_SERVER_URL, DEFAULT_SERVER_URL);
        edtServerUrl.setText(saved);

        btnSaveServerUrl.setOnClickListener(v -> {
            String url = cleanServerUrl(edtServerUrl.getText().toString());
            edtServerUrl.setText(url);
            prefs.edit().putString(KEY_SERVER_URL, url).apply();
            Toast.makeText(MainActivity.this, "Servidor guardado: " + url, Toast.LENGTH_SHORT).show();
            fetchActiveProfileFromServer();
        });
    }

    private String getServerUrl() {
        String raw = edtServerUrl != null ? edtServerUrl.getText().toString() : "";
        if (raw.trim().isEmpty()) {
            SharedPreferences prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);
            return cleanServerUrl(prefs.getString(KEY_SERVER_URL, DEFAULT_SERVER_URL));
        }
        return cleanServerUrl(raw);
    }

    private String cleanServerUrl(String raw) {
        String s = raw.trim();
        while (s.endsWith("/")) {
            s = s.substring(0, s.length() - 1);
        }
        if (!s.startsWith("http://") && !s.startsWith("https://")) {
            s = "http://" + s;
        }
        return s;
    }

    // -- Aqui los botones de Android validan nivel (>= 20%) y PUBLICAN ordenes hacia el ESP32 --
    private void setupControlButtons() {
        btnPumpOn.setOnClickListener(v -> {
            if (currentWaterLevel < 20.0f) {
                Toast.makeText(
                        MainActivity.this,
                        "Bloqueado: Nivel de estanque bajo 20% (Anti-Cavitación)",
                        Toast.LENGTH_LONG
                ).show();
                return;
            }
            publishCommand("ASAI/Bomba/cmd", "ON", "Orden enviada: Encender Bomba");
            currentPumpState = "ON";
            updateActuatorLabel();
        });

        btnPumpOff.setOnClickListener(v -> {
            publishCommand("ASAI/Bomba/cmd", "OFF", "Orden enviada: Apagar Bomba");
            currentPumpState = "OFF";
            updateActuatorLabel();
        });
    }

    private void setupAiControls() {
        btnGenerateReport.setOnClickListener(v -> generateCropReport());
        btnApplyCrop.setOnClickListener(v -> applyCropProfile());
        btnSendChat.setOnClickListener(v -> sendChatQuestion());
    }

    private boolean hasLocalNetworkPermission() {
        if (Build.VERSION.SDK_INT < 37) {
            return true;
        }
        return ContextCompat.checkSelfPermission(this, PERM_LOCAL_NETWORK)
                == PackageManager.PERMISSION_GRANTED;
    }

    private void ensureLocalNetworkPermission() {
        if (!hasLocalNetworkPermission()) {
            ActivityCompat.requestPermissions(this, new String[]{PERM_LOCAL_NETWORK}, REQ_LOCAL_NETWORK);
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, @NonNull String[] permissions, @NonNull int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_LOCAL_NETWORK
                && grantResults.length > 0
                && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            Toast.makeText(this, "Permiso de red local concedido", Toast.LENGTH_SHORT).show();
            fetchActiveProfileFromServer();
        }
    }

    private void fetchActiveProfileFromServer() {
        final String baseUrl = getServerUrl();
        httpExecutor.execute(() -> {
            try {
                String body = doHttpRequest("GET", baseUrl + "/api/v1/services/home-tower/status", null);
                JSONObject json = new JSONObject(body);
                JSONObject towerInfo = json.optJSONObject("tower_info");
                if (towerInfo != null) {
                    String crop = towerInfo.optString("crop", "");
                    if (!crop.isEmpty()) {
                        runOnUiThread(() -> txtActiveCrop.setText("Cultivo Activo: " + crop));
                    }
                }
            } catch (Exception e) {
                Log.w("ASAI_HTTP", "fetchActiveProfileFromServer fallo: " + e.getMessage());
            }
        });
    }

    private void generateCropReport() {
        if (!hasLocalNetworkPermission()) {
            ensureLocalNetworkPermission();
            Toast.makeText(this, "Concede permiso de red local y vuelve a intentar", Toast.LENGTH_SHORT).show();
            return;
        }
        String custom = edtCustomCrop.getText().toString().trim();
        String cropName = custom.isEmpty() ? String.valueOf(spinnerCrop.getSelectedItem()) : custom;
        final String baseUrl = getServerUrl();

        btnGenerateReport.setEnabled(false);
        btnGenerateReport.setText("Consultando IA...");
        txtAiReportResult.setVisibility(View.VISIBLE);
        txtAiReportResult.setText("Generando informe agronómico para " + cropName + "...");
        btnApplyCrop.setVisibility(View.GONE);

        httpExecutor.execute(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("crop_name", cropName);
                String resp = doHttpRequest("POST", baseUrl + "/api/v1/services/home-tower/ai-report", payload.toString());
                JSONObject data = new JSONObject(resp);

                JSONObject rec = data.getJSONObject("recommended_params");
                lastReportParamsJson = rec.toString();

                StringBuilder sb = new StringBuilder();
                sb.append("Informe: ").append(data.optString("crop_name", cropName)).append("\n");
                sb.append("Fuente: ").append(data.optString("source_label", "IA"));
                JSONObject tok = data.optJSONObject("token_usage");
                if (tok != null) {
                    sb.append(" (").append(tok.optInt("total_tokens")).append(" tokens)");
                }
                sb.append("\n\n").append(data.optString("summary", "")).append("\n\n");
                sb.append("Óptimos Celda 01:\n");
                sb.append("• Temp: ").append(rec.optDouble("temp_min")).append(" - ").append(rec.optDouble("temp_max")).append(" °C\n");
                sb.append("• Humedad: ").append(rec.optDouble("humidity_min")).append(" - ").append(rec.optDouble("humidity_max")).append(" %\n");
                sb.append("• DPV: ").append(rec.optDouble("dpv_min")).append(" - ").append(rec.optDouble("dpv_max")).append(" kPa\n");
                sb.append("• pH / EC: ").append(rec.optString("ph_range")).append(" | ").append(rec.optString("ec_range")).append("\n\n");

                JSONObject comp = data.optJSONObject("live_comparison");
                if (comp != null) {
                    sb.append("Estado Actual [").append(comp.optString("status", "")).append("]:\n");
                    JSONArray findings = comp.optJSONArray("findings");
                    if (findings != null) {
                        for (int i = 0; i < findings.length(); i++) {
                            sb.append("• ").append(findings.getString(i)).append("\n");
                        }
                    }
                }

                final String formatted = sb.toString().trim();
                runOnUiThread(() -> {
                    txtAiReportResult.setText(formatted);
                    btnApplyCrop.setVisibility(View.VISIBLE);
                    btnGenerateReport.setEnabled(true);
                    btnGenerateReport.setText("Generar Informe IA");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    txtAiReportResult.setText("No se pudo conectar al servidor (" + baseUrl + "). Verifica que estén en el mismo Wi-Fi.\nDetalle: " + e.getMessage());
                    btnGenerateReport.setEnabled(true);
                    btnGenerateReport.setText("Generar Informe IA");
                });
            }
        });
    }

    private void applyCropProfile() {
        if (lastReportParamsJson == null) return;
        final String baseUrl = getServerUrl();
        btnApplyCrop.setEnabled(false);
        btnApplyCrop.setText("Aplicando...");

        httpExecutor.execute(() -> {
            try {
                String resp = doHttpRequest("POST", baseUrl + "/api/v1/services/home-tower/profile", lastReportParamsJson);
                JSONObject data = new JSONObject(resp);
                JSONObject prof = data.optJSONObject("profile");
                String especie = prof != null ? prof.optString("especie", "") : "";
                String msg = data.optString("message", "Parámetros aplicados a la Celda 01.");
                runOnUiThread(() -> {
                    if (!especie.isEmpty()) {
                        txtActiveCrop.setText("Cultivo Activo: " + especie);
                    }
                    Toast.makeText(MainActivity.this, msg, Toast.LENGTH_LONG).show();
                    btnApplyCrop.setEnabled(true);
                    btnApplyCrop.setText("Aplicar Parámetros a la Celda 01");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    Toast.makeText(MainActivity.this, "Error aplicando parámetros: " + e.getMessage(), Toast.LENGTH_SHORT).show();
                    btnApplyCrop.setEnabled(true);
                    btnApplyCrop.setText("Aplicar Parámetros a la Celda 01");
                });
            }
        });
    }

    private void sendChatQuestion() {
        if (!hasLocalNetworkPermission()) {
            ensureLocalNetworkPermission();
            Toast.makeText(this, "Concede permiso de red local y vuelve a intentar", Toast.LENGTH_SHORT).show();
            return;
        }
        String q = edtChatQuestion.getText().toString().trim();
        if (q.isEmpty()) return;
        final String baseUrl = getServerUrl();

        btnSendChat.setEnabled(false);
        btnSendChat.setText("Consultando...");
        txtChatAnswer.setVisibility(View.VISIBLE);
        txtChatAnswer.setText("Analizando sensores de la Celda 01...");

        httpExecutor.execute(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("question", q);
                payload.put("session_id", "android_user");
                String resp = doHttpRequest("POST", baseUrl + "/api/v1/chat/farm", payload.toString());
                JSONObject data = new JSONObject(resp);

                String model = data.optString("model_used", "ASAI Bot");
                JSONObject tok = data.optJSONObject("token_usage");
                String tokTxt = tok != null
                        ? " • " + tok.optInt("total_tokens") + " tokens (in: " + tok.optInt("prompt_tokens") + " / out: " + tok.optInt("completion_tokens") + ")"
                        : " • modo local";
                String answer = data.optString("answer", "");

                final String output = model + tokTxt + "\n\n" + answer;
                runOnUiThread(() -> {
                    txtChatAnswer.setText(output);
                    btnSendChat.setEnabled(true);
                    btnSendChat.setText("Consultar Asistente IA");
                });
            } catch (Exception e) {
                runOnUiThread(() -> {
                    txtChatAnswer.setText("Error conectando con " + baseUrl + ". Revisa la IP del servidor PC.\nDetalle: " + e.getMessage());
                    btnSendChat.setEnabled(true);
                    btnSendChat.setText("Consultar Asistente IA");
                });
            }
        });
    }

    private String doHttpRequest(String method, String urlStr, String jsonBody) throws Exception {
        URL url = new URL(urlStr);
        HttpURLConnection conn = (HttpURLConnection) url.openConnection();
        conn.setRequestMethod(method);
        conn.setConnectTimeout(10000);
        conn.setReadTimeout(25000);
        conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");

        if (jsonBody != null) {
            conn.setDoOutput(true);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(jsonBody.getBytes(StandardCharsets.UTF_8));
            }
        }

        int code = conn.getResponseCode();
        InputStream is = (code >= 200 && code < 300) ? conn.getInputStream() : conn.getErrorStream();
        StringBuilder sb = new StringBuilder();
        if (is != null) {
            try (BufferedReader br = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) {
                    sb.append(line);
                }
            }
        }
        conn.disconnect();
        if (code < 200 || code >= 300) {
            throw new Exception("HTTP " + code + " " + sb);
        }
        return sb.toString();
    }

    // -- Aqui la app Android PUBLICA un mensaje MQTT al broker en el topico /cmd hacia el ESP32 --
    private void publishCommand(String topic, String payload, String toastMessage) {
        if (mqttClient == null || !mqttClient.isConnected()) {
            Toast.makeText(MainActivity.this, "Reconectando con broker MQTT, intenta en un segundo...", Toast.LENGTH_SHORT).show();
            return;
        }
        try {
            MqttMessage message = new MqttMessage(payload.getBytes());
            message.setQos(0);
            mqttClient.publish(topic, message);
            Toast.makeText(MainActivity.this, toastMessage, Toast.LENGTH_SHORT).show();
        } catch (MqttException e) {
            Log.e("MQTT", "Error al publicar comando: " + e.getMessage());
            Toast.makeText(MainActivity.this, "Error al enviar comando MQTT", Toast.LENGTH_SHORT).show();
        }
    }

    // -- Aqui Android crea el cliente asincrono MQTT, activa reconexion automatica y se conecta a broker.emqx.io --
    private void connectToMqtt() {
        if (isDestroyedFlag) {
            return;
        }
        String mqttServer = "tcp://broker.emqx.io:1883";
        String clientId = MqttClient.generateClientId();
        try {
            if (mqttClient != null) {
                try {
                    mqttClient.close();
                } catch (Exception ignored) {
                }
            }
            mqttClient = new MqttAsyncClient(mqttServer, clientId, null);
            MqttConnectOptions options = new MqttConnectOptions();
            options.setCleanSession(true);
            options.setAutomaticReconnect(true);
            options.setKeepAliveInterval(30);
            options.setConnectionTimeout(15);

            mqttClient.setCallback(new MqttCallbackExtended() {
                @Override
                public void connectComplete(boolean reconnect, String serverURI) {
                    Log.d("MQTT", "Conectado (reconnect=" + reconnect + ") a " + serverURI);
                    runOnUiThread(() -> {
                        txtMqttStatus.setText("MQTT: En línea (broker.emqx.io)");
                        txtMqttStatus.setTextColor(ContextCompat.getColor(MainActivity.this, R.color.Verde));
                    });
                    subscribeToTopics();
                }

                @Override
                public void connectionLost(Throwable cause) {
                    runOnUiThread(() -> {
                        txtMqttStatus.setText("MQTT: Reconectando...");
                        txtMqttStatus.setTextColor(ContextCompat.getColor(MainActivity.this, R.color.Amarillo));
                    });
                }

                @Override
                public void messageArrived(String topic, MqttMessage message) {
                    String payload = message.toString();
                    Intent intent = new Intent("mqtt_data");
                    if (topic.equals("ASAI/Temperatura") || topic.equals("ESP8266/Temperatura")) {
                        intent.putExtra("temperature", payload);
                    } else if (topic.equals("ASAI/Humedad") || topic.equals("ESP8266/Humedad")) {
                        intent.putExtra("humidity", payload);
                    } else if (topic.equals("ASAI/Exterior/Temperatura")) {
                        intent.putExtra("ext_temperature", payload);
                    } else if (topic.equals("ASAI/Exterior/Humedad")) {
                        intent.putExtra("ext_humidity", payload);
                    } else if (topic.equals("ASAI/Nivel")) {
                        intent.putExtra("level", payload);
                    } else if (topic.equals("ASAI/DPV")) {
                        intent.putExtra("vpd", payload);
                    } else if (topic.equals("ASAI/Presion")) {
                        intent.putExtra("pressure", payload);
                    } else if (topic.equals("ASAI/Bomba")) {
                        intent.putExtra("pump", payload);
                    } else if (topic.equals("ASAI/Alerta")) {
                        intent.putExtra("alert", payload);
                    }
                    LocalBroadcastManager.getInstance(MainActivity.this).sendBroadcast(intent);
                }

                @Override
                public void deliveryComplete(IMqttDeliveryToken token) {
                }
            });

            mqttClient.connect(options, null, new IMqttActionListener() {
                @Override
                public void onSuccess(IMqttToken asyncActionToken) {
                    runOnUiThread(() -> {
                        txtMqttStatus.setText("MQTT: En línea (broker.emqx.io)");
                        txtMqttStatus.setTextColor(ContextCompat.getColor(MainActivity.this, R.color.Verde));
                    });
                    subscribeToTopics();
                }

                @Override
                public void onFailure(IMqttToken asyncActionToken, Throwable exception) {
                    runOnUiThread(() -> {
                        txtMqttStatus.setText("MQTT: Reintentando conexión...");
                        txtMqttStatus.setTextColor(ContextCompat.getColor(MainActivity.this, R.color.Rojo));
                    });
                    if (!isDestroyedFlag) {
                        reconnectHandler.postDelayed(() -> connectToMqtt(), 3000);
                    }
                }
            });
        } catch (MqttException e) {
            Log.e("MQTT", "Error al crear cliente MQTT: " + e.getMessage());
        }
    }

    private void subscribeToTopics() {
        String[] topics = new String[]{
                "ASAI/Temperatura",
                "ASAI/Humedad",
                "ASAI/Exterior/Temperatura",
                "ASAI/Exterior/Humedad",
                "ASAI/Nivel",
                "ASAI/DPV",
                "ASAI/Presion",
                "ASAI/Bomba",
                "ASAI/Alerta",
                "ESP8266/Temperatura",
                "ESP8266/Humedad"
        };
        try {
            for (String topic : topics) {
                mqttClient.subscribe(topic, 0);
            }
        } catch (MqttException e) {
            Log.e("MQTT", "Error al suscribirse: " + e.getMessage());
        }
    }

    private final BroadcastReceiver mqttReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            String temperature = intent.getStringExtra("temperature");
            String humidity = intent.getStringExtra("humidity");
            String extTemperature = intent.getStringExtra("ext_temperature");
            String extHumidity = intent.getStringExtra("ext_humidity");
            String level = intent.getStringExtra("level");
            String vpd = intent.getStringExtra("vpd");
            String pressure = intent.getStringExtra("pressure");
            String pump = intent.getStringExtra("pump");
            String alert = intent.getStringExtra("alert");

            if (temperature != null) {
                txtTemperature.setText("Temp. Interior:\n" + temperature + " °C");
            }
            if (humidity != null) {
                txtHumidity.setText("Hum. Interior:\n" + humidity + " %");
            }
            if (extTemperature != null) {
                currentExtTemp = extTemperature;
                txtExteriorEnv.setText("Exterior (DHT11):\n" + currentExtTemp + " °C | " + currentExtHum + " %");
            }
            if (extHumidity != null) {
                currentExtHum = extHumidity;
                txtExteriorEnv.setText("Exterior (DHT11):\n" + currentExtTemp + " °C | " + currentExtHum + " %");
            }
            if (level != null) {
                updateWaterLevelCard(level);
            }
            if (vpd != null) {
                currentVpd = vpd;
                txtVpd.setText("DPV: " + currentVpd + " kPa\nPresión: " + currentPressure + " hPa");
            }
            if (pressure != null) {
                currentPressure = pressure;
                txtVpd.setText("DPV: " + currentVpd + " kPa\nPresión: " + currentPressure + " hPa");
            }
            if (pump != null) {
                currentPumpState = pump;
                updateActuatorLabel();
            }
            if ("ESTANQUE_BAJO".equals(alert)) {
                if (!lowWaterAlertShown) {
                    lowWaterAlertShown = true;
                    Toast.makeText(
                            MainActivity.this,
                            "Alerta crítica: Estanque bajo (<20%)",
                            Toast.LENGTH_SHORT
                    ).show();
                }
            } else if ("NORMAL".equals(alert)) {
                lowWaterAlertShown = false;
            }
        }
    };

    private void updateWaterLevelCard(String levelStr) {
        try {
            float levelVal = Float.parseFloat(levelStr.trim());
            currentWaterLevel = levelVal;
            int clampedProgress = Math.max(0, Math.min(100, Math.round(levelVal)));
            progressWaterLevel.setProgress(clampedProgress);

            int colorRes = levelVal < 20.0f ? R.color.Rojo : R.color.humedadCeleste;
            int resolvedColor = ContextCompat.getColor(MainActivity.this, colorRes);
            txtWaterLevel.setTextColor(resolvedColor);
            progressWaterLevel.setProgressTintList(ColorStateList.valueOf(resolvedColor));

            if (levelVal < 20.0f) {
                txtWaterLevel.setText("Nivel Estanque: " + levelStr + " % (¡BAJO!)");
            } else {
                txtWaterLevel.setText("Nivel Estanque: " + levelStr + " %");
            }
        } catch (NumberFormatException e) {
            txtWaterLevel.setText("Nivel Estanque: " + levelStr + " %");
        }
    }

    private void updateActuatorLabel() {
        txtActuatorStatus.setText("Estado Bomba: " + currentPumpState);
    }

    @Override
    protected void onDestroy() {
        isDestroyedFlag = true;
        reconnectHandler.removeCallbacksAndMessages(null);
        httpExecutor.shutdownNow();
        super.onDestroy();
        LocalBroadcastManager.getInstance(this).unregisterReceiver(mqttReceiver);
        try {
            if (mqttClient != null) {
                if (mqttClient.isConnected()) {
                    mqttClient.disconnect();
                }
                mqttClient.close();
            }
        } catch (MqttException e) {
            Log.e("MQTT", "Error al desconectar: " + e.getMessage());
        }
    }
}
