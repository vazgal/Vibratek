#include <WiFi.h>
#include <HTTPClient.h>

// --- CONFIGURACIÓN DE RED Y SERVIDOR ---
const char* ssid = "TU_RED_WIFI";
const char* password = "TU_PASSWORD";

// IMPORTANTE: Cambia "192.168.X.X" por la IP local de tu computadora ejecutando FastAPI
const char* serverName = "http://192.168.X.X:8000/api/telemetria";

// Temporizadores para no bloquear el loop()
unsigned long lastTime = 0;
const unsigned long timerDelay = 3000; // 3000 milisegundos = 3 segundos

void setup() {
  Serial.begin(115200);
  delay(10);

  Serial.println("\n--- Iniciando Nodo Vibratek ESP32 ---");
  WiFi.begin(ssid, password);
  
  Serial.print("Conectando a la red Wi-Fi");
  while(WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\n[EXITO] Conectado a la red Wi-Fi.");
  Serial.print("Direccion IP del ESP32: ");
  Serial.println(WiFi.localIP());
}

void loop() {
  // Verificamos si es momento de enviar datos y si el Wi-Fi sigue activo
  if ((millis() - lastTime) > timerDelay) {
    if (WiFi.status() == WL_CONNECTED) {
      HTTPClient http;
      
      http.begin(serverName); // Inicia la conexión con el servidor
      http.addHeader("Content-Type", "application/json"); // Indicamos que enviamos un JSON
      
      // Simulación de los valores
      String id_motor = "M-01";
      float vib_rms = random(200, 300) / 100.0; // Valores simulados entre 2.00 y 3.00
      float temp = random(350, 450) / 10.0;     // Valores simulados entre 35.0 y 45.0
      
      // Construcción del JSON manualmente (String concatenation)
      String jsonPayload = "{\"id_motor\":\"" + id_motor + "\", \"vib_rms\":" + String(vib_rms, 2) + ", \"temp\":" + String(temp, 1) + "}";
      
      // Enviar petición HTTP POST
      int httpResponseCode = http.POST(jsonPayload);
      
      if (httpResponseCode > 0) {
        Serial.printf("[HTTP] POST OK, Codigo: %d | Payload: %s\n", httpResponseCode, jsonPayload.c_str());
      } else {
        Serial.printf("[HTTP] Error en la peticion: %s\n", http.errorToString(httpResponseCode).c_str());
      }
      http.end(); // Liberar recursos
    } else {
      Serial.println("[ERROR] Desconectado del Wi-Fi. Intentando reconectar...");
    }
    lastTime = millis();
  }
}