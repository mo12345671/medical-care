"""Builds docs/client/Neonatal-Monitor-Guide.pdf (how to set up and run the full system).

Needs reportlab:  pip install reportlab   then   python tools/make_guide.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "client" / "Neonatal-Monitor-Guide.pdf"
WIRING = ROOT / "docs" / "client" / "wiring-diagram.png"
APK_URL = "https://github.com/mo12345671/medical-care/releases/download/latest-apk/neonatal-monitor.apk"

FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(FONTS / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", str(FONTS / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-M", str(FONTS / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV", boldItalic="DV-B")

INK, MUTED, ACCENT, RED = colors.HexColor("#1f2937"), colors.HexColor("#6b7280"), colors.HexColor("#0f766e"), colors.HexColor("#b91c1c")
LIGHT = colors.HexColor("#f3f4f6")

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontName="DV-B", fontSize=17, leading=21, textColor=ACCENT, spaceBefore=4, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="DV-B", fontSize=12.5, leading=16, textColor=INK, spaceBefore=10, spaceAfter=4)
P = ParagraphStyle("P", parent=ss["BodyText"], fontName="DV", fontSize=10, leading=14.2, textColor=INK, spaceAfter=5)
SMALL = ParagraphStyle("S", parent=P, fontSize=8.6, leading=11.5, textColor=MUTED)
CELL = ParagraphStyle("C", parent=P, fontSize=9, leading=12, spaceAfter=0)
CELLB = ParagraphStyle("CB", parent=CELL, fontName="DV-B")
WARN = ParagraphStyle("W", parent=P, textColor=RED, fontName="DV-B")
CODE = ParagraphStyle("CODE", parent=P, fontName="DV-M", fontSize=8.8, leading=12, backColor=LIGHT, borderPadding=(4, 6, 4, 6),
                      leftIndent=6, rightIndent=6, spaceBefore=3, spaceAfter=8)


def para(t: str, st: ParagraphStyle = P) -> Paragraph:
    return Paragraph(t, st)


def code(t: str) -> Paragraph:
    return Paragraph(t.replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br/>"), CODE)


def steps(items: list[str], start: int = 1) -> ListFlowable:
    return ListFlowable([ListItem(para(i), leftIndent=14, value=start + n) for n, i in enumerate(items)],
                        bulletType="1", start=start, bulletFontName="DV-B", bulletFontSize=10, leftIndent=14)


def bullets(items: list[str]) -> ListFlowable:
    return ListFlowable([ListItem(para(i), leftIndent=12) for i in items], bulletType="bullet", start="•",
                        bulletFontName="DV", leftIndent=12)


def table(rows: list[list[str]], widths: list[float], header: bool = True) -> Table:
    data = [[Paragraph(c, CELLB if (header and r == 0) else CELL) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f4f1")))
    t.setStyle(TableStyle(style))
    return t


def flow_diagram() -> Drawing:
    w, h = 170 * mm, 62 * mm
    d = Drawing(w, h)
    boxes = [("Pico 2 W", "MAX30205 + AD8232", 0), ("HiveMQ Cloud", "MQTT over TLS", 1), ("Laptop server", "start-server.bat", 2),
             ("Phone app", "Android APK", 3)]
    bw, bh, gap, y = 34 * mm, 20 * mm, 11.3 * mm, 34 * mm
    fills = [colors.HexColor("#dcfce7"), colors.HexColor("#e0e7ff"), colors.HexColor("#fef3c7"), colors.HexColor("#fce7f3")]
    for title, sub, i in boxes:
        x = i * (bw + gap)
        d.add(Rect(x, y, bw, bh, rx=6, ry=6, fillColor=fills[i], strokeColor=INK, strokeWidth=0.8))
        d.add(String(x + bw / 2, y + bh - 8 * mm + 1, title, fontName="DV-B", fontSize=9.5, textAnchor="middle", fillColor=INK))
        d.add(String(x + bw / 2, y + 4 * mm, sub, fontName="DV", fontSize=7.6, textAnchor="middle", fillColor=MUTED))
        if i < 3:
            x1, x2, ym = x + bw + 1.5, x + bw + gap - 2, y + bh / 2
            d.add(Line(x1, ym, x2, ym, strokeColor=ACCENT, strokeWidth=1.6))
            d.add(Polygon([x2, ym, x2 - 5, ym + 3, x2 - 5, ym - 3], fillColor=ACCENT, strokeColor=ACCENT))
    labels = ["every 5 s, Wi-Fi", "subscribe", "internet tunnel"]
    for i, lab in enumerate(labels):
        x = (i + 1) * (bw + gap) - gap / 2
        d.add(String(x, y + bh + 4, lab, fontName="DV", fontSize=7, textAnchor="middle", fillColor=ACCENT))
    notes = ["reads skin temp and ECG", "passes messages on", "checks data quality, rules,", "live charts, alerts,"]
    notes2 = ["", "", "ML, saves history, alerts", "English / Arabic"]
    for i in range(4):
        x = i * (bw + gap) + bw / 2
        d.add(String(x, y - 6 * mm, notes[i], fontName="DV", fontSize=7.4, textAnchor="middle", fillColor=INK))
        d.add(String(x, y - 10 * mm, notes2[i], fontName="DV", fontSize=7.4, textAnchor="middle", fillColor=INK))
    d.add(String(w / 2, 4 * mm, "Start order every day:  1) laptop: start-server.bat   2) power on the Pico   3) open the app",
                 fontName="DV-B", fontSize=8.6, textAnchor="middle", fillColor=RED))
    return d


def on_page(c, doc) -> None:  # type: ignore[no-untyped-def]
    c.saveState()
    c.setFont("DV", 8)
    c.setFillColor(MUTED)
    c.drawString(18 * mm, 10 * mm, "Neonatal Monitor - setup and operation guide. Not a medical device.")
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    c.restoreState()


def build() -> None:
    W = A4[0] - 36 * mm
    s: list = []

    # ---- cover
    s += [Spacer(1, 30 * mm),
          para("Neonatal Monitor", ParagraphStyle("T", parent=H1, fontSize=30, leading=36, alignment=TA_CENTER)),
          para("Setup and operation guide", ParagraphStyle("ST", parent=P, fontSize=15, leading=20, alignment=TA_CENTER, textColor=MUTED)),
          Spacer(1, 10 * mm),
          para("Home monitoring of a newborn's skin temperature and heart rate with a Raspberry Pi Pico 2 W, "
               "a laptop server and an Android app.", ParagraphStyle("C1", parent=P, alignment=TA_CENTER)),
          Spacer(1, 12 * mm), flow_diagram(), Spacer(1, 14 * mm),
          table([["Important: not a medical device"],
                 ["This system supports monitoring at home. It does not replace medical care or a certified medical device and has "
                  "not been clinically validated. The alert thresholds have <b>not been reviewed by a clinician</b>. The temperature "
                  "is measured on the skin, not the core. If you are worried about the baby, contact a doctor or emergency "
                  "services immediately. Do not wait for the app."]], [W]),
          PageBreak()]

    # ---- 1 package
    s += [para("1. What is in the package", H1),
          table([["File / folder", "What it is"],
                 ["Neonatal-Monitor-Guide.pdf", "This guide."],
                 ["wiring-diagram.png", "Full-size wiring diagram (also on page 3)."],
                 ["neonatal-monitor.apk", "The Android app. Install it on the parent's phone."],
                 ["source/setup-server.bat", "First-time setup of the laptop server (run once)."],
                 ["source/start-server.bat", "Starts the server. Double-click it every time before using the app."],
                 ["source/firmware/pico/", "Program for the Raspberry Pi Pico 2 W (MicroPython)."],
                 ["source/backend/", "Server program: receives readings, analyses them, sends alerts."],
                 ["source/mobile/", "Source code of the Android app."],
                 ["source/README.md", "Technical reference for developers."]], [62 * mm, W - 62 * mm]),
          Spacer(1, 4 * mm),
          para("Passwords are <b>not</b> in the package. You receive them separately (HiveMQ login, Wi-Fi password, app password), "
               "or create your own as described below.", SMALL),
          para("You need", H2),
          bullets(["Raspberry Pi Pico 2 W, MAX30205 temperature module, AD8232 ECG module with 3-lead cable and small neonatal ECG "
                   "electrodes, jumper wires, and a battery holder (3 x AA) or a 1-cell LiPo.",
                   "A Windows laptop with internet, Python 3.10 or newer (python.org) and Thonny (thonny.org).",
                   "An Android phone.",
                   "A free HiveMQ Cloud account (console.hivemq.cloud). Optional: a free ngrok account (ngrok.com) for a fixed address."]),
          PageBreak()]

    # ---- 2 wiring
    s += [para("2. Wiring", H1),
          Image(str(WIRING), width=W, height=W * 1075 / 1750),
          Spacer(1, 3 * mm),
          table([["Module pin", "Pico 2 W pin", "Notes"],
                 ["MAX30205 VCC / GND", "3V3 OUT (36) / GND (3)", "3.3 V only."],
                 ["MAX30205 SDA / SCL", "GP0 (1) / GP1 (2)", "I2C0. A0-A2 to GND gives address 0x48 (any 0x48-0x4F works)."],
                 ["AD8232 3.3V / GND", "3V3 OUT (36) / GND (38)", "Never 5 V."],
                 ["AD8232 OUTPUT", "GP26 / ADC0 (31)", "ECG signal."],
                 ["AD8232 LO+ / LO-", "GP14 (19) / GP15 (20)", "Electrode-off detection."],
                 ["AD8232 SDN", "GP16 (21)", "Optional. Held high = running."],
                 ["Battery + / -", "VSYS (39) / GND (38)", "3 x AA (4.5 V) or 1-cell LiPo (3.7 V)."]],
                [45 * mm, 45 * mm, W - 90 * mm]),
          para("Electrodes", H2),
          para("Use small neonatal ECG electrodes. RA on the right upper chest, LA on the left upper chest, RL on the lower right "
               "belly. Cable colours differ between cables; check the RA/LA/RL marks. Stop if the skin gets red or irritated."),
          para("Safety: while electrodes are on the baby, power the Pico from the battery only. Never connect it by USB to a "
               "laptop or charger that is plugged into the mains. The AD8232 board has no medical isolation.", WARN),
          PageBreak()]

    # ---- 3 hivemq
    s += [para("3. HiveMQ Cloud (one time)", H1),
          para("HiveMQ carries the readings from the Pico to the server over an encrypted connection."),
          steps(["Sign in at <b>console.hivemq.cloud</b> and create a free <b>Serverless</b> cluster.",
                 "Open the cluster and copy the <b>Cluster URL</b> (looks like <font face='DV-M'>abc123.s1.eu.hivemq.cloud</font>). "
                 "The port is <b>8883</b>.",
                 "Under <b>Access Management</b>, create a username and password with <b>Publish and Subscribe</b> permission.",
                 "Keep these three values: they go into the server's <font face='DV-M'>.env</font> (section 4) and the "
                 "Pico's <font face='DV-M'>config.py</font> (section 5)."]),
          Spacer(1, 4 * mm),

          # ---- 4 server
          para("4. Laptop server", H1),
          para("First-time setup", H2),
          steps(["Install <b>Python 3.10 or newer</b> from python.org. In the installer, tick <b>Add python.exe to PATH</b>.",
                 "Unzip the package, for example to <font face='DV-M'>C:\\neonatal-monitor</font> (a short path avoids Windows "
                 "path-length problems).",
                 "Open the <font face='DV-M'>source</font> folder and double-click <b>setup-server.bat</b>. It installs the "
                 "server packages (a few minutes), creates the settings file <font face='DV-M'>.env</font> with random "
                 "passwords, and downloads the tunnel programs (it checks their digital signatures).",
                 "Open <font face='DV-M'>.env</font> with Notepad and fill in the HiveMQ values from section 3:"]),
          code("HIVEMQ_HOST=abc123.s1.eu.hivemq.cloud\nHIVEMQ_PORT=8883\nHIVEMQ_USERNAME=your-user\nHIVEMQ_PASSWORD=your-password"),
          para("<font face='DV-M'>DEMO_PASSWORD</font> in the same file is the password for signing in to the app "
               "(user <font face='DV-M'>demo@example.com</font>). Change it if you like; it takes effect at the next start."),
          para("Fixed address with ngrok (recommended)", H2),
          para("Without this, the server gets a new internet address every time it starts and you must type it into the app. "
               "With a free ngrok account the address never changes and the app connects by itself."),
          steps(["Create a free account at <b>dashboard.ngrok.com</b>.",
                 "Copy <b>Your Authtoken</b>. Under <b>Domains</b>, create your free domain (like "
                 "<font face='DV-M'>name.ngrok-free.app</font>).",
                 "Add both to <font face='DV-M'>.env</font>:"]),
          code("NGROK_AUTHTOKEN=your-token\nNGROK_DOMAIN=name.ngrok-free.app"),
          para("The app must also know this address. Either type it once on the app's sign-in screen (section 6), or ask the "
               "developer to build the APK with it (GitHub repository secret <font face='DV-M'>SERVER_URL</font>)."),
          para("Starting the server (every time)", H2),
          steps(["Double-click <b>start-server.bat</b>.",
                 "Wait until the window shows <b>READY</b> with the server address and the app password.",
                 "Keep the window open, the laptop plugged in and the lid open. The window stops the laptop from sleeping. "
                 "Closing the window stops the server."]),
          PageBreak()]

    # ---- 5 pico
    s += [para("5. Raspberry Pi Pico 2 W (one time)", H1),
          steps(["Hold the <b>BOOTSEL</b> button and plug the Pico into the laptop by USB. A drive called "
                 "<font face='DV-M'>RP2350</font> appears.",
                 "Download MicroPython for the <b>Pico 2 W</b> (micropython.org/download/RPI_PICO2_W) and copy the "
                 "<font face='DV-M'>.uf2</font> file onto that drive. The Pico restarts.",
                 "Open <b>Thonny</b>. Bottom-right, choose <b>MicroPython (Raspberry Pi Pico)</b>.",
                 "In Thonny's shell, connect to Wi-Fi and install the MQTT library (put your Wi-Fi name and password):"]),
          code('import network, mip\nw = network.WLAN(network.STA_IF); w.active(True); w.connect("WIFI-NAME", "WIFI-PASSWORD")\n'
               'mip.install("umqtt.simple")'),
          steps(start=5, items=["In <font face='DV-M'>source/firmware/pico</font>, copy <font face='DV-M'>config.example.py</font> to "
                 "<font face='DV-M'>config.py</font> and fill it in:"]),
          code('WIFI_SSID = "WIFI-NAME"\nWIFI_PASSWORD = "WIFI-PASSWORD"\nMQTT_HOST = "abc123.s1.eu.hivemq.cloud"\nMQTT_PORT = 8883\n'
               'MQTT_USER = "your-user"\nMQTT_PASSWORD = "your-password"\nDEVICE_ID = "device01"'),
          steps(start=6, items=["In Thonny, open each file and use <b>File, Save as, Raspberry Pi Pico</b> to copy to the Pico: "
                 "<font face='DV-M'>main.py</font>, <font face='DV-M'>config.py</font>, <font face='DV-M'>telemetry.py</font>, "
                 "and the folders <font face='DV-M'>sensors</font> and <font face='DV-M'>net</font> (create the folders on the "
                 "Pico with the same names).",
                 "Press the Pico's reset (or unplug and plug in). It connects to Wi-Fi, sets its clock and sends a reading every "
                 "5 seconds. The on-board LED blinks at each reading.",
                 "Unplug the USB and power the Pico from the battery before putting electrodes on the baby."]),
          para("<font face='DV-M'>DEVICE_ID = \"device01\"</font> is already linked to the baby called <b>Baby Normal</b> in "
               "the app. For your own baby, edit the profile in the app (More, Baby profile) and keep the device linked, or add "
               "a new device ID under More, Devices.", SMALL),
          PageBreak()]

    # ---- 6 app
    s += [para("6. Android app", H1),
          para("Install", H2),
          steps([f"On the phone, open <font face='DV-M' size='8'>{APK_URL}</font> or copy "
                 "<font face='DV-M'>neonatal-monitor.apk</font> from the package to the phone.",
                 "Tap the file. If Android asks, allow installing from this source, then tap <b>Install</b>. If Play Protect "
                 "warns about an unknown developer, choose <b>Install anyway</b> (the app is not from the Play Store).",
                 "Open the app and accept the disclaimer."]),
          para("Sign in", H2),
          steps(["Choose <b>Real monitor</b> (choose <b>Demo</b> to try the app with sample data and no server).",
                 "Server address: leave it as it is if it is already filled in, otherwise type the address shown in the "
                 "start-server window.",
                 "Email <font face='DV-M'>demo@example.com</font> and the password shown in the start-server window."]),
          para("Screens", H2),
          table([["Screen", "What it shows"],
                 ["Home", "Latest skin temperature and heart rate, status (normal / warning / critical), open alerts."],
                 ["Live", "Charts for the last 10 min to 24 h, signal quality."],
                 ["Insights", "Why the status is what it is, triggered rules, trend, what to do."],
                 ["Alerts", "Alert list. Acknowledge (I have seen it) or resolve."],
                 ["More", "Baby profile (birth date and gestational age set the age-specific limits), devices, settings, "
                          "language (English / Arabic), sign out."]], [30 * mm, W - 30 * mm]),
          para("Colours and alerts", H2),
          table([["Status", "Meaning"],
                 ["Normal (green)", "Readings inside the expected range for the baby's age."],
                 ["Warning (orange)", "A reading has been outside the range for a while, or the pattern is unusual. Check on the baby."],
                 ["Critical (red)", "A reading has been far outside the range for a while. Check the baby now and contact a doctor "
                                    "or emergency services."],
                 ["Sensor problem", "Electrode or sensor is loose, or the signal is too weak. No health judgement is made."],
                 ["Monitor offline", "No data from the Pico for more than a minute (power, Wi-Fi or battery)."]],
                [36 * mm, W - 36 * mm]),
          para("Push notifications on the phone need a Firebase project (see README). Without it, alerts show while the app is open.",
               SMALL),
          PageBreak()]

    # ---- 7 daily + troubleshooting
    s += [para("7. Daily use", H1),
          steps(["Laptop: double-click <b>start-server.bat</b> and wait for <b>READY</b>.",
                 "Pico: connect the battery. Put the electrodes on and the temperature sensor against the skin.",
                 "Phone: open the app. Readings appear within about 10 seconds."]),
          para("8. Troubleshooting", H1),
          table([["Problem", "What to do"],
                 ["App: \"Cannot reach the server\"", "Is the start-server window open and showing READY? Without ngrok the address "
                  "changes at every start: Settings, Sign out, then type the new address."],
                 ["App shows \"Monitor offline\"", "Pico has no power or no Wi-Fi. Check the battery. Connect the Pico to Thonny "
                  "and read the messages (Wi-Fi, NTP and MQTT steps are printed)."],
                 ["Heart rate empty, \"Sensor problem\"", "An electrode is off or dry. Replace electrodes, check the LO+/LO- wires "
                  "and the 3.5 mm cable."],
                 ["Temperature empty", "Check the MAX30205 wires (SDA GP0, SCL GP1, 3V3, GND)."],
                 ["start-server: \"Backend did not start\"", "Run setup-server.bat again; check that .env exists."],
                 ["start-server: no READY", "Check the internet connection. Wrong ngrok values fall back to a temporary address."],
                 ["Pico prints MQTT error", "Check MQTT_HOST, MQTT_USER and MQTT_PASSWORD in config.py (same as HiveMQ)."],
                 ["Sign-in fails", "Use the password shown in the start-server window (DEMO_PASSWORD in .env)."]],
                [52 * mm, W - 52 * mm]),
          para("9. Limitations", H1),
          bullets(["Skin temperature runs about 0.5-1 °C below core temperature and changes with clothing, room temperature and "
                   "contact.",
                   "The AD8232 is a hobby module, sensitive to movement and electrode contact; it gives heart rate only.",
                   "Thresholds are engineering estimates and have not been clinically reviewed. A neonatal clinician must review "
                   "them before any real use.",
                   "The machine-learning check was trained on simulated data only. It can only raise normal to warning; it never "
                   "lowers an alert.",
                   "The laptop must stay on. Alerts can be delayed by network problems. Never rely on the app alone."])]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=18 * mm, title="Neonatal Monitor - setup and operation guide",
                            author="Neonatal Monitor project")
    doc.build(s, onFirstPage=on_page, onLaterPages=on_page)
    print(OUT)


if __name__ == "__main__":
    build()
