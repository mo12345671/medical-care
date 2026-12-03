# Copy to config.py (gitignored) and fill in. Upload both config.py and the rest of firmware/pico to the Pico.
WIFI_SSID = "your-wifi"
WIFI_PASSWORD = "your-wifi-password"
# Optional: several networks, tried in turn (e.g. your Wi-Fi and the client's). Overrides the two lines above.
# WIFI_NETWORKS = [("home-wifi", "home-password"), ("client-wifi", "client-password")]

MQTT_HOST = "your-cluster-id.s1.eu.hivemq.cloud"
MQTT_PORT = 8883
MQTT_USER = ""
MQTT_PASSWORD = ""

DEVICE_ID = "device01"          # must match the device registered in the app
PUBLISH_INTERVAL_S = 5
CA_CERT_FILE = None             # e.g. "isrg-root-x1.der" to verify the broker certificate (recommended)
