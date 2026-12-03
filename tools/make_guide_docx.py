"""Builds docs/client/Neonatal-Monitor-Guide.docx (client guide to set up and run the full system).

Needs python-docx:  pip install python-docx   then   python tools/make_guide_docx.py
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401  (kept for easy landscape changes)
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "client" / "Neonatal-Monitor-Guide.docx"
WIRING = ROOT / "docs" / "client" / "wiring-diagram.png"
APK_URL = "https://github.com/mo12345671/medical-care/releases/download/latest-apk/neonatal-monitor.apk"

TEAL, INK, MUTED, RED = RGBColor(0x0F, 0x76, 0x6E), RGBColor(0x1F, 0x29, 0x37), RGBColor(0x6B, 0x72, 0x80), RGBColor(0xB9, 0x1C, 0x1C)
FONT, MONO = "Calibri", "Consolas"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.0)
sec.top_margin, sec.bottom_margin = Cm(2.0), Cm(2.0)
TEXT_W = sec.page_width - sec.left_margin - sec.right_margin

st = doc.styles
st["Normal"].font.name = FONT
st["Normal"].font.size = Pt(11)
st["Normal"].font.color.rgb = INK
st["Normal"].paragraph_format.space_after = Pt(6)
st["Normal"].paragraph_format.line_spacing = 1.15
for name, size, color, before, after in [("Heading 1", 18, TEAL, 6, 8), ("Heading 2", 13, INK, 12, 4), ("Title", 32, TEAL, 0, 4)]:
    s = st[name]
    s.font.name, s.font.size, s.font.bold, s.font.color.rgb = FONT, Pt(size), True, color
    s.element.rPr.rFonts.set(qn("w:asciiTheme"), "") if s.element.rPr is not None and s.element.rPr.rFonts is not None else None
    s.paragraph_format.space_before, s.paragraph_format.space_after = Pt(before), Pt(after)
    s.paragraph_format.keep_with_next = True
for lst in ("List Number", "List Bullet"):
    st[lst].font.name, st[lst].font.size = FONT, Pt(11)
    st[lst].paragraph_format.space_after = Pt(4)


def set_font(run, name: str) -> None:  # type: ignore[no-untyped-def]
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(k), name)


def rich(p, text: str) -> None:  # type: ignore[no-untyped-def]
    """Tiny markup: **bold**, `code`."""
    import re
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", text):
        if not part:
            continue
        if part.startswith("**"):
            r = p.add_run(part[2:-2]); r.bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1]); set_font(r, MONO); r.font.size = Pt(10)
        else:
            p.add_run(part)


def para(text: str, color: RGBColor | None = None, size: float | None = None, bold: bool = False,
         align=None) -> None:  # type: ignore[no-untyped-def]
    p = doc.add_paragraph()
    rich(p, text)
    for r in p.runs:
        if color is not None:
            r.font.color.rgb = color
        if size:
            r.font.size = Pt(size)
        if bold:
            r.bold = True
    if align is not None:
        p.alignment = align


def h1(t: str) -> None:
    doc.add_heading(t, level=1)


def h2(t: str) -> None:
    doc.add_heading(t, level=2)


_num_restart: list[int] = [0]


def steps(items: list[str], restart: bool = True) -> None:
    """Numbered list; restart=True starts again at 1 (a new numbering instance)."""
    num_id = None
    if restart:
        numbering = doc.part.numbering_part.element
        base = doc.styles["List Number"].element.pPr.numPr.numId.val
        abstract = numbering.num_having_numId(base).abstractNumId.val
        num = numbering.add_num(abstract)
        ov = OxmlElement("w:lvlOverride"); ov.set(qn("w:ilvl"), "0")
        so = OxmlElement("w:startOverride"); so.set(qn("w:val"), "1")
        ov.append(so); num.append(ov)
        num_id = num.numId
        _num_restart[0] = num_id
    else:
        num_id = _num_restart[0]
    for it in items:
        p = doc.add_paragraph(style="List Number")
        rich(p, it)
        pPr = p._p.get_or_add_pPr()
        numPr = pPr.get_or_add_numPr()
        numPr.get_or_add_ilvl().val = 0
        numPr.get_or_add_numId().val = num_id


def bullets(items: list[str]) -> None:
    for it in items:
        rich(doc.add_paragraph(style="List Bullet"), it)


def code(lines: list[str]) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = t.rows[0].cells[0]
    cell.width = TEXT_W
    shade(cell, "F3F4F6")
    cell.paragraphs[0].text = ""
    for i, ln in enumerate(lines):
        p = cell.paragraphs[0] if i == 0 else cell.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(ln); set_font(r, MONO); r.font.size = Pt(10)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def shade(cell, hex_fill: str) -> None:  # type: ignore[no-untyped-def]
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def table(rows: list[list[str]], widths_cm: list[float]) -> None:
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for ri, row in enumerate(rows):
        for ci, txt in enumerate(row):
            c = t.cell(ri, ci)
            c.width = Cm(widths_cm[ci])
            c.paragraphs[0].text = ""
            rich(c.paragraphs[0], txt)
            c.paragraphs[0].paragraph_format.space_after = Pt(2)
            for r in c.paragraphs[0].runs:
                r.font.size = Pt(10)
                if ri == 0:
                    r.bold = True
            if ri == 0:
                shade(c, "E6F4F1")
    # repeat header row on page breaks
    trPr = t.rows[0]._tr.get_or_add_trPr()
    h = OxmlElement("w:tblHeader"); h.set(qn("w:val"), "true"); trPr.append(h)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def page_break() -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def footer() -> None:
    p = sec.footer.paragraphs[0]
    p.text = ""
    r = p.add_run("Neonatal Monitor - setup and operation guide. Not a medical device.    Page ")
    r.font.size, r.font.color.rgb = Pt(8), MUTED
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        run = p.add_run(); run.font.size, run.font.color.rgb = Pt(8), MUTED
        if kind:
            fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); run._r.append(fc)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = txt; run._r.append(it)


# ------------------------------------------------------------------ content
footer()
for _ in range(5):
    doc.add_paragraph()
t = doc.add_paragraph("Neonatal Monitor", style="Title"); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
para("Setup and operation guide", MUTED, 15, align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph()
para("Home monitoring of a newborn's skin temperature and heart rate with a Raspberry Pi Pico 2 W, a laptop server "
     "and an Android app.", align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph()
table([["How the parts connect"],
       ["**Pico 2 W** (MAX30205 + AD8232 sensors) → every 5 s over Wi-Fi → **HiveMQ Cloud** (encrypted MQTT) → "
        "**Laptop server** (start-server.bat: data quality, rules, ML, history, alerts) → internet tunnel → "
        "**Phone app** (live charts, alerts, English / Arabic)"]], [17.0])
para("Start order every day: 1) laptop: start-server.bat   2) power on the Pico   3) open the app", RED, bold=True,
     align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_paragraph()
table([["Important: not a medical device"],
       ["This system supports monitoring at home. It does not replace medical care or a certified medical device and has "
        "not been clinically validated. The alert thresholds have **not been reviewed by a clinician**. The temperature is "
        "measured on the skin, not the core. If you are worried about the baby, contact a doctor or emergency services "
        "immediately. Do not wait for the app."]], [17.0])
page_break()

h1("1. What is in the package")
table([["File / folder", "What it is"],
       ["Neonatal-Monitor-Guide.docx / .pdf", "This guide."],
       ["wiring-diagram.png", "Full-size wiring diagram (also in section 2)."],
       ["neonatal-monitor.apk", "The Android app. Install it on the parent's phone."],
       ["source/setup-server.bat", "First-time setup of the laptop server (run once)."],
       ["source/start-server.bat", "Starts the server. Double-click it every time before using the app."],
       ["source/firmware/pico/", "Program for the Raspberry Pi Pico 2 W (MicroPython)."],
       ["source/backend/", "Server program: receives readings, analyses them, sends alerts."],
       ["source/mobile/", "Source code of the Android app."],
       ["source/README.md", "Technical reference for developers."]], [6.0, 11.0])
para("Passwords are **not** in the package. You receive them separately (HiveMQ login, Wi-Fi password), or create "
     "your own as described below.", MUTED, 9.5)
h2("You need")
bullets(["Raspberry Pi Pico 2 W, MAX30205 temperature module, AD8232 ECG module with 3-lead cable and small neonatal ECG "
         "electrodes, jumper wires, and a battery holder (3 x AA) or a 1-cell LiPo.",
         "A Windows laptop with internet, Python 3.10 or newer (python.org) and Thonny (thonny.org).",
         "An Android phone.",
         "A free HiveMQ Cloud account (console.hivemq.cloud) and a free ngrok account (ngrok.com) for a fixed address."])
page_break()

h1("2. Wiring")
doc.add_picture(str(WIRING), width=TEXT_W)
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
table([["Module pin", "Pico 2 W pin", "Notes"],
       ["MAX30205 VCC / GND", "3V3 OUT (36) / GND (3)", "3.3 V only."],
       ["MAX30205 SDA / SCL", "GP0 (1) / GP1 (2)", "I2C0. A0-A2 to GND gives address 0x48 (any 0x48-0x4F works)."],
       ["AD8232 3.3V / GND", "3V3 OUT (36) / GND (38)", "Never 5 V."],
       ["AD8232 OUTPUT", "GP26 / ADC0 (31)", "ECG signal."],
       ["AD8232 LO+ / LO-", "GP14 (19) / GP15 (20)", "Electrode-off detection."],
       ["AD8232 SDN", "GP16 (21)", "Optional. Held high = running."],
       ["Battery + / -", "VSYS (39) / GND (38)", "3 x AA (4.5 V) or 1-cell LiPo (3.7 V)."]], [4.6, 4.6, 7.8])
h2("Electrodes")
para("Use small neonatal ECG electrodes. RA on the right upper chest, LA on the left upper chest, RL on the lower right "
     "belly. Cable colours differ between cables; check the RA/LA/RL marks. Stop if the skin gets red or irritated.")
para("Safety: while electrodes are on the baby, power the Pico from the battery only. Never connect it by USB to a laptop "
     "or charger that is plugged into the mains. The AD8232 board has no medical isolation.", RED, bold=True)
page_break()

h1("3. HiveMQ Cloud (one time)")
para("HiveMQ carries the readings from the Pico to the server over an encrypted connection.")
steps(["Sign in at **console.hivemq.cloud** and create a free **Serverless** cluster.",
       "Open the cluster and copy the **Cluster URL** (looks like `abc123.s1.eu.hivemq.cloud`). The port is **8883**.",
       "Under **Access Management**, create a username and password with **Publish and Subscribe** permission.",
       "Keep these three values: they go into the server's `.env` (section 4) and the Pico's `config.py` (section 5)."])

h1("4. Laptop server")
h2("First-time setup")
steps(["Install **Python 3.10 or newer** from python.org. In the installer, tick **Add python.exe to PATH**.",
       "Unzip the package to a short path, for example `C:\\neonatal-monitor` (long paths cause Windows errors).",
       "Open the `source` folder and double-click **setup-server.bat**. It installs the server packages (a few minutes), "
       "creates the settings file `.env` with random passwords, and downloads the tunnel programs (it checks their "
       "digital signatures).",
       "Open `.env` with Notepad and fill in the HiveMQ values from section 3:"])
code(["HIVEMQ_HOST=abc123.s1.eu.hivemq.cloud", "HIVEMQ_PORT=8883", "HIVEMQ_USERNAME=your-user", "HIVEMQ_PASSWORD=your-password"])
para("`DEMO_PASSWORD` in the same file is the password for signing in to the app (user `demo@example.com`). Change it if "
     "you like; it takes effect at the next start.")
h2("Fixed internet address with ngrok (one time)")
para("With a free ngrok account the server always has the same internet address, so the phone app finds it every time.")
steps(["Create a free account at **dashboard.ngrok.com** and choose **Share Localhost**.",
       "Copy the token shown after `ngrok config add-authtoken` (do not run the command). Copy the domain shown in "
       "**Start your endpoint** (like `name.ngrok-free.dev`).",
       "Add both to `.env` and save:"])
code(["NGROK_AUTHTOKEN=your-token", "NGROK_DOMAIN=name.ngrok-free.dev"])
para("Without these two lines the server still works, but it gets a new temporary address at every start that must be "
     "typed into the app again.", MUTED, 9.5)
h2("Starting the server (every time)")
steps(["Double-click **start-server.bat**.",
       "Wait until the window shows **READY**, the server address and the app password.",
       "Keep the window open, the laptop plugged in and the lid open. The window stops the laptop from sleeping. Closing "
       "the window stops the server."])
page_break()

h1("5. Raspberry Pi Pico 2 W (one time)")
steps(["Hold the **BOOTSEL** button and plug the Pico into the laptop by USB. A drive called `RP2350` appears.",
       "Download MicroPython for the **Pico 2 W** (micropython.org/download/RPI_PICO2_W) and copy the `.uf2` file onto "
       "that drive. The Pico restarts.",
       "Open **Thonny**. Bottom-right, choose **MicroPython (Raspberry Pi Pico)**.",
       "In Thonny's shell, connect to Wi-Fi and install the MQTT library (put your Wi-Fi name and password):"])
code(["import network, mip", "w = network.WLAN(network.STA_IF); w.active(True)", 'w.connect("WIFI-NAME", "WIFI-PASSWORD")',
      'mip.install("umqtt.simple")'])
steps(["In `source/firmware/pico`, copy `config.example.py` to `config.py` and fill it in:"], restart=False)
code(['WIFI_SSID = "WIFI-NAME"', 'WIFI_PASSWORD = "WIFI-PASSWORD"', 'MQTT_HOST = "abc123.s1.eu.hivemq.cloud"', "MQTT_PORT = 8883",
      'MQTT_USER = "your-user"', 'MQTT_PASSWORD = "your-password"', 'DEVICE_ID = "device01"'])
steps(["In Thonny, open each file and use **File > Save as > Raspberry Pi Pico** to copy to the Pico: `main.py`, "
       "`config.py`, `telemetry.py`, and the folders `sensors` and `net` (create the folders on the Pico with the same "
       "names).",
       "Press the Pico's reset (or unplug and plug in). It connects to Wi-Fi, sets its clock and sends a reading every 5 "
       "seconds. The on-board LED blinks at each reading.",
       "Unplug the USB and power the Pico from the battery before putting electrodes on the baby."], restart=False)
para('`DEVICE_ID = "device01"` is already linked to the baby called **Baby Normal** in the app. For your own baby, edit the '
     "profile in the app (More > Baby profile), or add a new device ID under More > Devices.", MUTED, 9.5)
page_break()

h1("6. Android app")
h2("Install")
steps([f"On the phone, open `{APK_URL}` or copy `neonatal-monitor.apk` from the package to the phone.",
       "Tap the file. If Android asks, allow installing from this source, then tap **Install**. If Play Protect warns about "
       "an unknown developer, choose **Install anyway** (the app is not from the Play Store).",
       "Open the app and accept the disclaimer."])
h2("Sign in (first time)")
steps(["Choose **Real monitor** (choose **Demo** to try the app with sample data and no server).",
       "Server address: type your fixed address, for example `https://name.ngrok-free.dev` (the address shown in the "
       "start-server window). The app remembers it.",
       "Email `demo@example.com` and the password shown in the start-server window."])
h2("Screens")
table([["Screen", "What it shows"],
       ["Home", "Latest skin temperature and heart rate, status (normal / warning / critical), open alerts."],
       ["Live", "Charts for the last 10 min to 24 h, signal quality."],
       ["Insights", "Why the status is what it is, triggered rules, trend, what to do."],
       ["Alerts", "Alert list. Acknowledge (I have seen it) or resolve."],
       ["More", "Baby profile (birth date and gestational age set the age-specific limits), devices, settings, language "
                "(English / Arabic), sign out."]], [3.2, 13.8])
h2("Colours and alerts")
table([["Status", "Meaning"],
       ["Normal (green)", "Readings inside the expected range for the baby's age."],
       ["Warning (orange)", "A reading has been outside the range for a while, or the pattern is unusual. Check on the baby."],
       ["Critical (red)", "A reading has been far outside the range for a while. Check the baby now and contact a doctor or "
                          "emergency services."],
       ["Sensor problem", "Electrode or sensor is loose, or the signal is too weak. No health judgement is made."],
       ["Monitor offline", "No data from the Pico for more than a minute (power, Wi-Fi or battery)."]], [3.6, 13.4])
para("Push notifications on the phone need a Firebase project (see README). Without it, alerts show while the app is open.",
     MUTED, 9.5)
page_break()

h1("7. Daily use")
steps(["Laptop: double-click **start-server.bat** and wait for **READY**.",
       "Pico: connect the battery. Put the electrodes on and the temperature sensor against the skin.",
       "Phone: open the app. Readings appear within about 10 seconds."])
h1("8. Troubleshooting")
table([["Problem", "What to do"],
       ['App: "Cannot reach the server"', "Is the start-server window open and showing READY? Check the address in the app "
        "(Settings shows it; sign out to change it)."],
       ['App shows "Monitor offline"', "Pico has no power or no Wi-Fi. Check the battery. Connect the Pico to Thonny and read "
        "the messages (Wi-Fi, NTP and MQTT steps are printed)."],
       ['Heart rate empty, "Sensor problem"', "An electrode is off or dry. Replace electrodes, check the LO+/LO- wires and the "
        "3.5 mm cable."],
       ["Temperature empty", "Check the MAX30205 wires (SDA GP0, SCL GP1, 3V3, GND)."],
       ['start-server: "Backend did not start"', "Run setup-server.bat again; check that .env exists."],
       ["start-server: no READY", "Check the internet connection and the NGROK values in .env. Wrong values fall back to a "
        "temporary address."],
       ["Pico prints MQTT error", "Check MQTT_HOST, MQTT_USER and MQTT_PASSWORD in config.py (same as HiveMQ)."],
       ["Sign-in fails", "Use the password shown in the start-server window (DEMO_PASSWORD in .env)."]], [5.4, 11.6])
h1("9. Limitations")
bullets(["Skin temperature runs about 0.5-1 °C below core temperature and changes with clothing, room temperature and "
         "contact.",
         "The AD8232 is a hobby module, sensitive to movement and electrode contact; it gives heart rate only.",
         "Thresholds are engineering estimates and have not been clinically reviewed. A neonatal clinician must review them "
         "before any real use.",
         "The machine-learning check was trained on simulated data only. It can only raise normal to warning; it never "
         "lowers an alert.",
         "The laptop must stay on. Alerts can be delayed by network problems. Never rely on the app alone."])

doc.core_properties.title = "Neonatal Monitor - setup and operation guide"
doc.core_properties.author = "Neonatal Monitor project"
OUT.parent.mkdir(parents=True, exist_ok=True)
doc.save(str(OUT))
print(OUT)
