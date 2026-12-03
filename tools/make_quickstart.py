"""Builds docs/client/Client-Quick-Start.pdf: a short guide for the client using the ready-to-run package.

Needs reportlab:  pip install reportlab   then   python tools/make_quickstart.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "client" / "Client-Quick-Start.pdf"

FONTS = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(FONTS / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", str(FONTS / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-M", str(FONTS / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV", boldItalic="DV-B")

INK, MUTED, TEAL, RED = colors.HexColor("#1f2937"), colors.HexColor("#6b7280"), colors.HexColor("#0f766e"), colors.HexColor("#b91c1c")
T = ParagraphStyle("T", fontName="DV-B", fontSize=22, leading=27, textColor=TEAL, alignment=TA_CENTER, spaceAfter=2)
SUB = ParagraphStyle("S", fontName="DV", fontSize=11, leading=15, textColor=MUTED, alignment=TA_CENTER, spaceAfter=10)
H = ParagraphStyle("H", fontName="DV-B", fontSize=13, leading=17, textColor=TEAL, spaceBefore=10, spaceAfter=5)
P = ParagraphStyle("P", fontName="DV", fontSize=10.5, leading=14.5, textColor=INK, spaceAfter=4)
CELL = ParagraphStyle("C", parent=P, fontSize=9.5, leading=12.5, spaceAfter=0)
CELLB = ParagraphStyle("CB", parent=CELL, fontName="DV-B")
WARN = ParagraphStyle("W", parent=P, fontName="DV-B", textColor=RED)
CODE = ParagraphStyle("CODE", parent=P, fontName="DV-M", fontSize=8.6, leading=11.5, backColor=colors.HexColor("#f3f4f6"),
                      borderPadding=(4, 6, 4, 6), leftIndent=22, rightIndent=4, spaceBefore=2, spaceAfter=8)
APK_URL = "https://github.com/mo12345671/medical-care/releases/download/latest-apk/neonatal-monitor.apk"


def code(lines: list[str]) -> Paragraph:
    return Paragraph("<br/>".join(l.replace("&", "&amp;").replace("<", "&lt;") for l in lines), CODE)


def steps(items: list[str], start: int = 1) -> ListFlowable:
    return ListFlowable([ListItem(Paragraph(i, P), leftIndent=16, value=start + n) for n, i in enumerate(items)],
                        bulletType="1", start=start, bulletFontName="DV-B", bulletFontSize=11, bulletColor=TEAL, leftIndent=16)


def table(rows: list[list[str]], widths: list[float], head_fill: str = "#e6f4f1") -> Table:
    t = Table([[Paragraph(c, CELLB if r == 0 else CELL) for c in row] for r, row in enumerate(rows)], colWidths=widths)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(head_fill)),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def daily_box(w: float) -> Table:
    hd = ParagraphStyle("hd", parent=CELL, fontName="DV-B", textColor=colors.white, alignment=TA_CENTER, fontSize=11, leading=14)
    cells = [[Paragraph("1  Laptop", hd), Paragraph("2  Pico", hd), Paragraph("3  Phone", hd)],
             [Paragraph("Double-click <b>start-server.bat</b>. Wait for <b>READY</b>.", CELL),
              Paragraph("Connect the <b>battery</b>. Put the sensors on the baby.", CELL),
              Paragraph("Open the <b>Neonatal Monitor</b> app. Readings appear in about 10 s.", CELL)]]
    t = Table(cells, colWidths=[w / 3] * 3)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), TEAL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("BOX", (0, 0), (-1, -1), 0.8, TEAL), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#99d5cc")),
                           ("ALIGN", (0, 0), (-1, 0), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f0fdfa")),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                           ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7)]))
    return t


def footer(c, doc) -> None:  # type: ignore[no-untyped-def]
    c.saveState(); c.setFont("DV", 8); c.setFillColor(MUTED)
    c.drawString(18 * mm, 10 * mm, "Neonatal Monitor - quick start. Not a medical device.")
    c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    c.restoreState()


def build() -> None:
    W = A4[0] - 36 * mm
    s: list = [Paragraph("Neonatal Monitor", T), Paragraph("Quick start for parents", SUB)]

    s += [Paragraph("Every day", H), daily_box(W), Spacer(1, 3 * mm),
          Paragraph("Keep the start-server window <b>open</b> and the laptop <b>plugged in with the lid open</b>. "
                    "Closing the window stops the monitor.", P)]

    safety = Table([[Paragraph("<b>Safety.</b> While electrodes are on the baby, the Pico must run on its <b>battery only</b>, "
                               "never by USB from a laptop or charger plugged into the wall. This is <b>not a medical device</b> "
                               "and its limits have not been checked by a doctor; the temperature is measured on the skin. "
                               "If you are worried about your baby, contact a doctor or emergency services <b>immediately</b>. "
                               "Do not wait for the app.", ParagraphStyle("sf", parent=CELL, textColor=RED, fontSize=9.5, leading=13))]],
                   colWidths=[W])
    safety.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.9, RED), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
                                ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                                ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    s += [Spacer(1, 2 * mm), safety]

    s += [Paragraph("First time only: laptop", H),
          steps(["Unzip the package to a short folder, for example <b>C:\\Neonatal-Monitor</b>.",
                 "Double-click <b>start-server.bat</b>. The first time it sets itself up: this takes <b>5-15 minutes</b> and "
                 "needs internet. If Windows asks for permission to install Python, choose <b>Yes</b>.",
                 "Wait until the window shows <b>READY</b>. Leave it open."])]

    s += [KeepTogether([Paragraph("First time only: phone", H),
          steps([f"On the phone, open this link and download the app:<br/><font face='DV-M' size='8'>{APK_URL}</font><br/>"
                 "(or copy <b>neonatal-monitor.apk</b> from the package to the phone). Tap the file. Allow <b>install unknown apps</b> if asked; "
                 "if Play Protect warns, choose <b>Install anyway</b>.",
                 "Open the app and accept the notice.",
                 "Choose <b>Real monitor</b>. The server address is already filled in.",
                 "Sign in: email <b>demo@example.com</b>, password from <b>QUICK-START.txt</b> (or as given to you)."])])]

    s += [Paragraph("The Pico", H),
          Paragraph("If you received the Pico already set up, just connect the battery: the small light blinks every "
                    "5 seconds while it sends readings. Otherwise set it up once as below.", P)]

    s += [KeepTogether([Paragraph("Pico program files (folder <b>firmware/pico</b> in the package)", H),
          table([["File on the Pico", "What it does"],
                 ["main.py", "The main program. Starts by itself when the Pico gets power."],
                 ["config.py", "Settings: Wi-Fi networks, HiveMQ server, device ID. Already filled in."],
                 ["telemetry.py", "Builds each reading message."],
                 ["sensors/__init__.py, sensors/max30205.py, sensors/ecg.py", "Temperature sensor and ECG heart-rate sensor."],
                 ["net/__init__.py, net/backoff.py, net/buffer.py", "Reconnecting and keeping readings while offline."]],
                [70 * mm, W - 70 * mm])])]

    s += [KeepTogether([Paragraph("Flashing the Pico (one time)", H),
          steps(["Install <b>Thonny</b> from thonny.org on the laptop.",
                 "Hold the <b>BOOTSEL</b> button on the Pico and plug it into the laptop by USB. A drive called "
                 "<b>RP2350</b> appears. Download MicroPython for the <b>Pico 2 W</b> from "
                 "micropython.org/download/RPI_PICO2_W and copy the <b>.uf2</b> file onto that drive. The Pico restarts.",
                 "Open Thonny. Bottom-right, choose <b>MicroPython (Raspberry Pi Pico)</b>.",
                 "In Thonny's <b>Shell</b> at the bottom, type these lines (your Wi-Fi name and password) to install the "
                 "MQTT library:"])]),
          code(['import network, mip', 'w = network.WLAN(network.STA_IF); w.active(True)',
                'w.connect("WIFI-NAME", "WIFI-PASSWORD")', 'mip.install("umqtt.simple")']),
          steps(["Choose <b>View &gt; Files</b>. In the top (This computer) panel, open the package folder "
                 "<b>firmware/pico</b>. Select <b>main.py</b>, <b>config.py</b>, <b>telemetry.py</b> and the folders "
                 "<b>sensors</b> and <b>net</b>, right-click and choose <b>Upload to /</b>.",
                 "Click <b>Stop/Restart</b> (or unplug and plug in). The Shell shows <b>Wi-Fi: trying ...</b>, then "
                 "readings start and the light blinks every 5 seconds.",
                 "Unplug the USB and connect the <b>battery</b>. The Pico starts by itself from now on."], start=5)]

    s += [KeepTogether([Paragraph("What the colours mean", H),
          table([["Status", "Meaning", "What to do"],
                 ["Normal (green)", "Readings in the expected range.", "Nothing."],
                 ["Warning (orange)", "Outside the range for a while, or unusual pattern.", "Check on the baby."],
                 ["Critical (red)", "Far outside the range for a while.",
                  "<b>Check the baby now. Call a doctor or emergency services.</b>"],
                 ["Sensor problem", "An electrode or the sensor is loose.", "Re-attach or replace the electrodes."],
                 ["Monitor offline", "No data from the Pico for over a minute.", "Check the battery and Wi-Fi."]],
                [34 * mm, 68 * mm, W - 102 * mm])])]

    s += [KeepTogether([Paragraph("If something does not work", H),
          table([["Problem", "Try this"],
                 ["App: \"Cannot reach the server\"", "Is the start-server window open and showing READY? If not, double-click "
                  "start-server.bat again."],
                 ["No readings / \"Monitor offline\"", "Connect a fresh battery. Is the Wi-Fi router on? Wait one minute."],
                 ["Heart rate empty", "Electrodes dry or loose: replace them. Check the cable is plugged in."],
                 ["start-server window closes or shows an error", "Check the internet, then double-click it again. "
                  "Still failing? Contact your provider and send a photo of the window."],
                 ["Asked to sign in again", "Normal after 12 hours. Use the same email and password."]],
                [55 * mm, W - 55 * mm])])]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=14 * mm,
                            bottomMargin=16 * mm, title="Neonatal Monitor - quick start", author="Neonatal Monitor project")
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    print(OUT)


if __name__ == "__main__":
    build()
