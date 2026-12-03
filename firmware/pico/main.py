"""Pico 2W neonatal monitor firmware (MicroPython).

Wiring: MAX30205 on I2C0 (GP0 SDA, GP1 SCL). AD8232 ECG: OUTPUT -> GP26/ADC0, LO+ -> GP14, LO- -> GP15,
SDN -> GP16 (optional, held high = on). Both modules on 3V3 OUT and GND.
SAFETY: while electrodes are on a baby the Pico must run from a battery only, never USB to a mains-powered PC.
Publishes baby-monitor/{DEVICE_ID}/telemetry every PUBLISH_INTERVAL_S over MQTT/TLS (QoS 1),
retained status with Last Will "offline", listens on .../commands.
"""
import json
import time

import machine
import network
import ntptime
from machine import ADC, I2C, Pin

import config
from net.backoff import Backoff
from net.buffer import Outbox
from sensors.max30205 import MAX30205
from sensors.ecg import ECGBeatDetector
import telemetry

try:
    from umqtt.simple import MQTTClient
except ImportError:
    raise SystemExit("umqtt.simple missing: in Thonny REPL run  import mip; mip.install('umqtt.simple')")

BASE = "baby-monitor/%s" % config.DEVICE_ID
SAMPLE_US = 4_000                      # 250 Hz ECG sampling
led = Pin("LED", Pin.OUT)
wdt = machine.WDT(timeout=8000)

i2c = I2C(0, sda=Pin(0), scl=Pin(1), freq=100_000)
temp_sensor = MAX30205(i2c)
adc = ADC(Pin(26))
lo_plus = Pin(14, Pin.IN)
lo_minus = Pin(15, Pin.IN)
try:
    Pin(16, Pin.OUT, value=1)          # AD8232 SDN high = running (harmless if not wired)
except Exception:
    pass
beats = ECGBeatDetector(fs_hz=250)
outbox = Outbox(120)
interval_s = config.PUBLISH_INTERVAL_S
seq = 0
wlan = network.WLAN(network.STA_IF)
mqtt = None
time_synced = False
wifi_backoff, mqtt_backoff = Backoff(2, 60), Backoff(1, 60)


def now_s():
    return time.ticks_ms() // 1000


# Wi-Fi networks to try in turn: WIFI_NETWORKS = [("name", "password"), ...] in config.py,
# or the single WIFI_SSID / WIFI_PASSWORD. Lets one Pico work at home and at the client's.
WIFI_LIST = list(getattr(config, "WIFI_NETWORKS", None) or [(config.WIFI_SSID, config.WIFI_PASSWORD)])
wifi_index = 0


def wifi_up():
    global wifi_index
    if wlan.isconnected():
        return True
    if wifi_backoff.ready(now_s()):
        wlan.active(True)
        wlan.config(pm=0xa11140)       # disable power save for steady MQTT
        ssid, password = WIFI_LIST[wifi_index % len(WIFI_LIST)]
        wifi_index += 1                # next attempt tries the next network
        print("Wi-Fi: trying", ssid)
        wlan.connect(ssid, password)   # non-blocking; checked next loop
        wifi_backoff.failed(now_s())
    return False


def sync_time():
    global time_synced
    try:
        ntptime.settime()
        time_synced = True
    except Exception as e:
        print("NTP failed:", e)


def on_command(topic, msg):
    global interval_s
    try:
        cmd = json.loads(msg)
    except ValueError:
        return
    if cmd.get("cmd") == "set_interval" and cmd.get("seconds"):
        interval_s = max(1, min(300, float(cmd["seconds"])))
    elif cmd.get("cmd") == "reboot":
        machine.reset()


def ssl_context():
    import ssl
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if config.CA_CERT_FILE:
        ctx.load_verify_locations(cafile=config.CA_CERT_FILE)
        ctx.verify_mode = ssl.CERT_REQUIRED
    else:
        ctx.verify_mode = ssl.CERT_NONE   # encrypted but not verified; set CA_CERT_FILE for verification
    return ctx


def mqtt_up():
    global mqtt
    if mqtt is not None:
        return True
    if not mqtt_backoff.ready(now_s()):
        return False
    try:
        c = MQTTClient(config.DEVICE_ID, config.MQTT_HOST, port=config.MQTT_PORT, user=config.MQTT_USER,
                       password=config.MQTT_PASSWORD, keepalive=30, ssl=ssl_context())
        c.set_last_will(BASE + "/status", "offline", retain=True, qos=1)
        c.set_callback(on_command)
        wdt.feed()
        c.connect()
        c.publish(BASE + "/status", "online", retain=True, qos=1)
        c.subscribe(BASE + "/commands", qos=1)
        mqtt = c
        mqtt_backoff.reset()
        print("MQTT connected")
        return True
    except Exception as e:
        print("MQTT connect failed:", e)
        mqtt_backoff.failed(now_s())
        return False


def drop_mqtt():
    global mqtt
    try:
        mqtt.sock.close()
    except Exception:
        pass
    mqtt = None


def send(payload):
    if mqtt is None:
        return False
    try:
        mqtt.publish(BASE + "/telemetry", payload, qos=1)
        return True
    except Exception as e:
        print("publish failed:", e)
        drop_mqtt()
        return False


def build_reading():
    global seq
    if seq == 0:
        # start from the clock (NTP is synced before the first reading) so seq never repeats after a reboot;
        # the backend drops a repeated (device_id, seq) as a duplicate
        seq = int(time.time())
    temp, temp_ok = temp_sensor.read()
    q = beats.quality()
    bpm = beats.bpm()
    hr_ok = not beats.leads_off        # electrode off -> "sensor problem", never a fake heart rate
    raw = adc.read_u16()
    if raw < 300 or raw > 65200:       # output stuck at a rail: saturated or module unpowered
        hr_ok = False
    if not hr_ok:
        bpm, q = None, 0.0
    reading = telemetry.build(config.DEVICE_ID, seq, temp, temp_ok, bpm, q, hr_ok)
    seq += 1
    return json.dumps(reading)


def main():
    global time_synced
    next_sample = time.ticks_us()
    next_publish = time.ticks_ms() + int(interval_s * 1000)
    while True:
        wdt.feed()
        # 1) sample pulse at a fixed rate
        if time.ticks_diff(time.ticks_us(), next_sample) >= 0:
            beats.update(adc.read_u16(), time.ticks_ms(), leads_off=bool(lo_plus.value() or lo_minus.value()))
            next_sample = time.ticks_add(next_sample, SAMPLE_US)
            if time.ticks_diff(time.ticks_us(), next_sample) > 100_000:
                next_sample = time.ticks_us()  # fell behind (network stall): resync instead of bursting
        # 2) networking
        if wifi_up():
            if not time_synced:
                sync_time()
            if mqtt_up():
                try:
                    mqtt.check_msg()
                except Exception:
                    drop_mqtt()
                if len(outbox):
                    outbox.flush(send)
        elif mqtt is not None:
            drop_mqtt()
        # 3) publish (or buffer) a reading
        if time.ticks_diff(time.ticks_ms(), next_publish) >= 0:
            next_publish = time.ticks_add(time.ticks_ms(), int(interval_s * 1000))
            if not time_synced:
                continue               # without NTP the timestamp would be wrong; the backend would reject it
            payload = build_reading()
            led.toggle()
            if not send(payload):
                outbox.push(payload)


main()
