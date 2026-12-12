#!/usr/bin/env python3
"""Convert the Studienarbeit chapters (Markdown) into LaTeX chapter files
for the DHBW template. Usage: md2tex.py <md-dir> <repo-dir>"""
import re, subprocess, sys, pathlib

SRC = pathlib.Path(sys.argv[1])
REPO = pathlib.Path(sys.argv[2])
FILTER = pathlib.Path(__file__).with_name("filter.lua")

CHAPTERS = [
    "01_Einleitung.md", "02_Aufgabenstellung_und_Abgrenzung.md", "03_Grundlagen.md",
    "04_Anforderungen_und_Konzept.md", "05_Hardware.md", "06_Firmware.md",
    "07_Serveranbindung_und_Visualisierung.md", "08_Test_und_Inbetriebnahme.md",
    "09_Zusammenfassung_und_Ausblick.md",
]

# citation key in the text -> BibLaTeX key
CITE = {
    "Aufgabe": "Aufgabe", "Pfenning-README": "PfenningREADME", "Pfenning-Package": "PfenningPackage",
    "gas_logger": "gaslogger", "DS18B20": "DS18B20", "SDM230": "SDM230",
    "Ubidots-SDM230": "UbidotsSDM230", "Modbus-AP": "ModbusAP", "Modbus-Serial": "ModbusSerial",
    "TIA-485": "TIA485", "IEC 62053-21": "IEC62053-21", "RFC 2104": "RFC2104",
    "RFC 5905": "RFC5905", "RFC 6598": "RFC6598", "Waveshare-P4": "WaveshareP4",
    "Waveshare-RS485": "WaveshareRS485", "BerryBase": "BerryBase", "ESPHome-Devices": "ESPHomeDevices",
    "ESPHome-2025.6": "ESPHome2025.6", "ESPHome-SDM": "ESPHomeSDM", "HA-Community": "HACommunity",
    "Arduino-ESP32": "ArduinoESP32", "ESP-IDF": "ESPIDF", "pioarduino": "pioarduino",
    "OneWireNg": "OneWireNg", "DallasTemperature": "DallasTemperature", "eModbus": "eModbus",
    "AsyncTCP": "AsyncTCP", "ArduinoJson": "ArduinoJson", "OneWire": "OneWire",
}
# words that mark an open placeholder like [Messwert einfügen]
OPEN_WORDS = re.compile(r"einfügen|ergänzen|prüfen|anpassen|Abstimmung|neu zeichnen|Zeitraum|übernehmen|festlegen|ersetzen|streichen|offen", re.I)

def tex_escape(s):
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
           "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    return "".join(rep.get(c, c) for c in s)

def inline_tex(s):
    """Tiny inline converter for figure captions (raw LaTeX blocks)."""
    parts = re.split(r"(`[^`]+`)", s)
    out = []
    for p in parts:
        if p.startswith("`"):
            out.append(r"\texttt{" + tex_escape(p[1:-1]) + "}")
        else:
            p = tex_escape(p)
            p = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", p)
            p = re.sub(r"\*(.+?)\*", r"\\emph{\1}", p)
            out.append(p)
    return "".join(out)

sec_labels = set()

def collect_labels():
    for f in CHAPTERS:
        for line in (SRC / f).read_text(encoding="utf-8").splitlines():
            m = re.match(r"^#{1,3} (\d+(?:\.\d+)?) ", line)
            if m:
                sec_labels.add(m.group(1))

def ref_numbers(text, kind, prefix, known=None):
    num = r"\d+(?:\.\d+)?"
    pat = re.compile(rf"\b({kind})\s+({num})((?:\s*(?:,|und|bis|sowie)\s*{num}(?![\d.]*\d))*)")
    def repl(m):
        word, first, rest = m.group(1), m.group(2), m.group(3)
        def r(n):
            if known is not None and n not in known:
                return n
            return rf"\ref{{{prefix}:{n}}}"
        rest = re.sub(num, lambda x: r(x.group(0)), rest)
        return f"{word}\u00a0{r(first)}{rest}"
    return pat.sub(repl, text)

def figure_block(line):
    """'> **Abbildung N** (opt) – caption (Datei `plakat/x`) **[marker]**' -> LaTeX figure."""
    m = re.match(r"^> \*\*Abbildung (\d+)\*\*\s*(\([^)]*\))?\s*–\s*(.*)$", line)
    if not m:
        return None
    n, opt, rest = m.group(1), m.group(2), m.group(3)
    filem = re.search(r"\(Datei `plakat/([^`]+)`(;[^)]*)?\)", rest)
    note = None
    if filem:
        if filem.group(2):
            note = filem.group(2).lstrip("; ").strip()
        rest = rest.replace(filem.group(0), "").strip()
    markers = re.findall(r"\*\*\[([^\]]+)\]\*\*", rest)
    rest = re.sub(r"\s*\*\*\[[^\]]+\]\*\*", "", rest).strip()
    rest = re.sub(r"\s+\.", ".", rest).rstrip()
    if note:
        rest = rest.rstrip(".") + f" ({note})."
    if not rest.endswith("."):
        rest += "."
    cap = inline_tex(rest)
    short = inline_tex(re.split(r"[:.]", rest)[0])
    lines = [r"\begin{figure}[htbp]", r"\centering"]
    if filem:
        lines.append(rf"\includegraphics[width=\textwidth,height=0.75\textheight,keepaspectratio]{{plakat/{filem.group(1)}}}")
    else:
        txt = "; ".join(markers) if markers else "Abbildung fehlt"
        lines.append(rf"\platzhalter{{{inline_tex(txt)}}}")
    lines.append(rf"\caption[{short}]{{{cap}}}")
    lines.append(rf"\label{{fig:{n}}}")
    lines.append(r"\end{figure}")
    if opt and re.search(r"kürzbar|optional", opt):
        lines.insert(0, f"% Abbildung {n} ist {opt.strip('()')}")
    return "\n".join(lines)

def convert_text(seg):
    """Transform a non-code Markdown segment."""
    # the Markdown source contains no intended raw TeX: keep backslashes literal
    seg = seg.replace("\\", "\\\\")
    # citations: [Key] or [Key, post]
    def cite(m):
        key, post = m.group(1), m.group(2)
        if key not in CITE:
            return m.group(0)
        if post:
            return rf"\cite[{post.strip()}]{{{CITE[key]}}}"
        return rf"\cite{{{CITE[key]}}}"
    seg = re.sub(r"\[([^\]\[,]+?)(?:,\s*([^\]]+))?\](?!\()", cite, seg)
    # open placeholders (bold or not)
    seg = re.sub(r"\*\*\[([^\]]+)\]\*\*", lambda m: rf"\offen{{{m.group(1)}}}" if OPEN_WORDS.search(m.group(1)) else m.group(0), seg)
    seg = re.sub(r"\[([^\]]+)\](?![({])", lambda m: rf"\offen{{{m.group(1)}}}" if OPEN_WORDS.search(m.group(1)) else m.group(0), seg)
    # cross references
    seg = ref_numbers(seg, "Kapitel|Kapiteln|Abschnitt|Abschnitten", "sec", sec_labels)
    seg = ref_numbers(seg, "Tabelle|Tabellen", "tab")
    seg = ref_numbers(seg, "Abbildung|Abbildungen", "fig")
    return seg

def preprocess(md):
    out, lines, i = [], md.splitlines(), 0
    in_code = False
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            in_code = not in_code
            out.append(line); i += 1; continue
        if in_code:
            out.append(line); i += 1; continue
        # headings: strip manual numbers, add labels
        m = re.match(r"^(#{1,3}) (\d+(?:\.\d+)?) (.*)$", line)
        if m:
            out.append(f"{m.group(1)} {m.group(3)} {{#sec:{m.group(2)}}}"); i += 1; continue
        # repeated figure reference in chapter 7
        if re.match(r"^> \*\*Abbildung 4\*\* \(siehe Kapitel 3\.8\)", line):
            out.append("```{=latex}\nDer Ablauf von Anmeldung und Upload ist in Abbildung~\\ref{fig:4} (Abschnitt~\\ref{sec:3.8}) dargestellt.\n```")
            i += 1; continue
        fig = figure_block(line)
        if fig:
            out.append("```{=latex}\n" + fig + "\n```"); i += 1; continue
        # table caption line after a table
        m = re.match(r"^\*Tabelle (\d+\.\d+): (.*)\*\s*$", line)
        if m:
            out.append(f": {m.group(2)} @@tab:{m.group(1)}@@"); i += 1; continue
        out.append(line); i += 1
    text = "\n".join(out) + "\n"
    # apply text transforms outside code fences and inline code
    pieces = re.split(r"(```.*?```|`[^`\n]+`)", text, flags=re.S)
    res = []
    for p in pieces:
        if p.startswith("`"):
            res.append(p)
        else:
            # do not touch lines we already produced as LaTeX (captions/labels)
            res.append(convert_text(p))
    return "".join(res)

def main():
    collect_labels()
    outdir = REPO / "content" / "chapter"
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob("*.tex"):
        old.unlink()
    for idx, f in enumerate(CHAPTERS, 1):
        md = preprocess((SRC / f).read_text(encoding="utf-8"))
        tex = subprocess.run(
            ["pandoc", "-f", "markdown-auto_identifiers-smart", "-t", "latex",
             "--top-level-division=chapter", "--listings", f"--lua-filter={FILTER}", "--wrap=preserve"],
            input=md, capture_output=True, text=True, check=True).stdout
        tex = re.sub(r"\s*@@(tab:[\d.]+)@@", r" \\label{\1}", tex)
        name = f"{idx:02d}_" + re.sub(r"^\d+_", "", f).replace(".md", ".tex").lower()
        header = "%!TEX root = ../../main.tex\n% Automatisch aus studienarbeit/" + f + " erzeugt, danach frei editierbar.\n\n"
        (outdir / name).write_text(header + tex, encoding="utf-8")
        print("wrote", name)

main()
