#!/usr/bin/env python3
"""TSAI-FOC6 v2 hybrid carrier: schematic, placement and manual power copper.

Forked from pcb/scripts/generate.py (v1). Same six plug-in Mini columns, axis
pins and SH encoder order. Adds: TCA9548A I2C mux with one AS5600 port per
column, STS3215 wrist half-duplex bus, SMD passives for JLC assembly, a 12 V LED.
Run with KiCad's bundled Python. Signal routing is route.py's job.
"""
import csv, json, os, re, uuid
from pathlib import Path
import pcbnew as k
from kicad_source import write_schematic, write_project

V2 = Path(__file__).resolve().parents[1]
V1 = V2.parent
SHARE = Path(os.environ.get("KICAD_SHARE", "/Applications/KiCad/KiCad.app/Contents/SharedSupport"))
D = json.loads((V1 / "design/data/design.json").read_text())
PROJECT = "tsai-foc6-v2"
NAMESPACE = uuid.UUID("7b0e7a52-3c55-4a43-9d0f-6f2d2b1a9e01")
def uid(s): return str(uuid.uuid5(NAMESPACE, s))
def xy(x, y): return k.VECTOR2I(k.FromMM(x), k.FromMM(y))

# ---- geometry (v1 3+3 transform, board grown to 170 x 160) -----------------
WIDTH, HEIGHT = 170, 160
MID = 10                      # Teensy corridor moves down with the taller board
BANKS = {'upper': [2, 3, 5], 'lower': [1, 4, 6]}
SD_SERVICE = [61.66, 62.5 + MID, 81.66, 77.5 + MID]
def axis_point(axis, x, y):
    bank = 'upper' if axis in BANKS['upper'] else 'lower'
    offset = 8 + 35 * BANKS[bank].index(axis)
    return (offset + x, y) if bank == 'upper' else (offset + 26 - x, HEIGHT - y)
def axis_angle(axis, angle):
    return (angle + (180 if axis in BANKS['lower'] else 0)) % 360

# ---- parts ---------------------------------------------------------------
parts, pages = [], {}
def page(name, title, notes): pages[name] = dict(title=title, notes=notes, parts=[])
def add(ref, value, fp, pins, nets, pg, sch, pcb, note="", lcsc="", assembly="Hand", pin_names=None):
    assert len(pins) == len(nets) and ref not in {p["ref"] for p in parts}, ref
    p = dict(ref=ref, value=value, fp=fp, pins=[str(n) for n in pins], nets=nets, page=pg,
             sch=sch, pcb=pcb, note=note, lcsc=lcsc, assembly=assembly)
    if pin_names: p["pin_names"] = pin_names
    parts.append(p); pages[pg]["parts"].append(p)

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
R10K = dict(value="10k 0603", lcsc="C25804", assembly="JLC")
R4K7 = dict(value="4.7k 0603", lcsc="C23162", assembly="JLC")
R1K = dict(value="1k 0603", lcsc="C21190", assembly="JLC")
C100N = dict(value="100nF 50V X7R 0603", lcsc="C14663", assembly="JLC")
def res(ref, spec, a, b, pg, sch, pcb, note=""):
    add(ref, spec["value"], R0603, [1, 2], [a, b], pg, sch, pcb, note, spec["lcsc"], spec["assembly"])
def cap(ref, a, b, pg, sch, pcb, note=""):
    add(ref, C100N["value"], C0603, [1, 2], [a, b], pg, sch, pcb, note, C100N["lcsc"], C100N["assembly"])

page("controller", "01 / USB-powered Teensy sockets", [
    "USB is the ONLY Teensy power source. VIN socket contact is deliberately unconnected.",
    "Axis pins unchanged from v1. New: I2C 18/19 to the mux, Serial8 34/35 to the wrist bus.",
    "Teensy 3.3V powers encoders, mux, wrist buffer and kill buffers."])
pin_nets = {}
for i, a in enumerate(D["axes"], 1):
    for n, pin in enumerate(a["pwm"], 1): pin_nets[pin] = f"A{i}_PWM{n}"
    pin_nets[a["enable"]] = f"A{i}_EN_CMD"; pin_nets[a["cs"]] = f"A{i}_CS"
pin_nets.update({11: "SPI_MOSI", 12: "SPI_MISO", 13: "SPI_SCK",
                 18: "I2C_SDA", 19: "I2C_SCL", 34: "WRIST_RX", 35: "WRIST_TX"})
lower = ["GND"] + [str(n) for n in range(13)] + ["3V3"] + [str(n) for n in range(24, 33)]
upper = ["VIN", "GND", "3V3"] + [str(n) for n in range(23, 12, -1)] + ["GND"] + [str(n) for n in range(41, 32, -1)]
for ref, names, sch, pos in [("J1", lower, (65, 85), (1.97, 77.62 + MID, 90)), ("J2", upper, (190, 85), (1.97, 62.38 + MID, 90))]:
    nets = [pin_nets.get(int(n)) if n.isdigit() else {"GND": "GND", "3V3": "3V3", "VIN": None}[n] for n in names]
    add(ref, "Teensy 4.1 FEMALE 1x24", "Connector_PinSocket_2.54mm:PinSocket_1x24_P2.54mm_Vertical",
        list(range(1, 25)), nets, "controller", sch, pos, "Physical pin legend: " + ",".join(names))

# Per-axis column: local coordinates as v1; new AS5600 port beside the SH socket.
LOCAL = {'J1': (21, 13, 270), 'J2': (6.58, 3, 270), 'J3': (17, 3.3, 180), 'J4': (24, 3, 90),
         'C1': (12.5, 41.5, 0), 'C2': (5, 37, 180), 'R2': (2, 36.5, 270), 'R3': (25, 37, 270)}
def local(axis, key):
    x, y, ang = LOCAL[key]
    return (*axis_point(axis, x, y), axis_angle(axis, ang))
for i, a in enumerate(D["axes"], 1):
    pg = f"axis{i}"; ch = i - 1
    page(pg, f"{i+1:02} / A{i}: {a['name']}", [
        "Entire axis population optional. Mini v1.0 exact 15-hole footprint, NOT mirrored.",
        "Buffered EN with local 10k pull-down. CS has an individual 10k pull-up.",
        "SH order as v1 (bench harnesses work with it). Fit SH (GM3506/AS5048A) OR AS5600 port (2804).",
        f"AS5600 port on mux channel {ch}: GND, 3V3, SDA, SCL (Qwiic order)."])
    add(f"J{10+i}", "Mini v1.0 / 15-hole socket", "TrueSkate:SimpleFOC_Mini_v1.0",
        list(range(1, 11)) + ["P1", "P2", "P3", "GND", "VIN"],
        ["GND", None, f"A{i}_PWM1", "GND", f"A{i}_PWM2", None,
         f"A{i}_PWM3", None, f"A{i}_EN", None, f"A{i}_PH3", f"A{i}_PH2", f"A{i}_PH1", "GND", "12V_FUSED"],
        pg, (70, 65), local(i, 'J1'), "Female 2x5 + 1x3 sockets, two >=3A receptacles; as v1")
    add(f"J{20+i}", "MOTOR PHASES male 1x3", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
        [1, 2, 3], [f"A{i}_PH{n}" for n in (1, 2, 3)], pg, (190, 45), local(i, 'J2'))
    encmap = {"CLK": "SPI_SCK", "MISO": "SPI_MISO", "MOSI": "SPI_MOSI", "CSn": f"A{i}_CS", "3V3": "3V3", "GND": "GND"}
    add(f"J{30+i}", "SM06B-SRSS-TB", "Connector_JST:JST_SH_SM06B-SRSS-TB_1x06-1MP_P1.00mm_Horizontal",
        list(range(1, 7)) + ["MP"], [encmap[n] for n in D['encoder_pin_order']] + ["GND"], pg, (190, 90), local(i, 'J3'),
        "AS5048A SPI encoder; genuine JST", lcsc="C160405", assembly="JLC")
    add(f"J{40+i}", "AS5600 port 1x4", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
        [1, 2, 3, 4], ["GND", "3V3", f"MUX_SD{ch}", f"MUX_SC{ch}"], pg, (190, 130), local(i, 'J4'),
        f"AS5600 I2C encoder on mux channel {ch}", pin_names=["GND", "3V3", "SDA", "SCL"])
    res(f"R{20+i}", R10K, f"A{i}_EN", "GND", pg, (70, 120), local(i, 'R2'), "EN pull-down")
    res(f"R{30+i}", R10K, f"A{i}_CS", "3V3", pg, (190, 185), local(i, 'R3'), "CS pull-up")
    add(f"C{10+i}", "1000uF 35V EEUFR1V102B", "Capacitor_THT:CP_Radial_D12.5mm_P5.00mm",
        [1, 2], ["12V_FUSED", "GND"], pg, (70, 155), local(i, 'C1'), "Owned; as v1", lcsc="C128476", assembly="Hand / owned")
    cap(f"C{20+i}", "12V_FUSED", "GND", pg, (190, 155), local(i, 'C2'), "12V local ceramic")

page("power", "08 / Power and hardware kill", [
    "12V motor rail only. 12mm shared bus; 2mm per-axis feeds; 1oz copper.",
    "NC switch across J6: closed permits EN commands, open tri-states every EN output.",
    "R1 pulls /OE high on open loop. R21-R26 pull EN low independently of firmware.",
    "Reclosing switch restores commanded state; no restart latch. Kill does NOT isolate 12V.",
    "J6 pin 2 GND has an explicit trace (v1 boards shipped without it)."])
add("J5", "12V INPUT + / -", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
    [1, 2], ["12V_IN", "GND"], "power", (60, 55), (165, 56, 90))
add("F1", "Keystone 3557-2 ATO holder", "TrueSkate:Keystone_3557-2_ATO",
    [1, 2], ["12V_IN", "12V_PREPOL"], "power", (190, 55), (135, 42, 90), "Fuse purchased separately", lcsc="C352820")
add("J6", "NC KILL SWITCH", "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    [1, 2], ["EN_DISABLE", "GND"], "power", (60, 85), (166, 92, 0))
res("R1", R10K, "EN_DISABLE", "3V3", "power", (190, 85), (150, 70, 90), "/OE pull-up")
BUF = {1: (122, 65), 2: (137, 65)}
for chip in (1, 2):
    a = 1 if chip == 1 else 4; bx, by = BUF[chip]
    add(f"U{chip}", "SN74HC125N", "Package_DIP:DIP-14_W7.62mm", list(range(1, 15)),
        ["EN_DISABLE", f"A{a}_EN_CMD", f"A{a}_EN", "EN_DISABLE", f"A{a+1}_EN_CMD", f"A{a+1}_EN", "GND",
         f"A{a+2}_EN", f"A{a+2}_EN_CMD", "EN_DISABLE", None, "GND", "3V3", "3V3"],
        "power", (60 if chip == 1 else 190, 135), (bx, by, 0), "Kill buffer; as v1", lcsc="C2890",
        pin_names=['/1OE', '1A', '1Y', '/2OE', '2A', '2Y', 'GND', '3Y', '3A', '/3OE', '4Y', '4A', '/4OE', 'VCC'])
    cap(f"C{chip}", "3V3", "GND", "power", (60 if chip == 1 else 190, 175), (bx + 3.8, 61.5, 0), "Buffer bypass")
    for n in range(3):
        i = a + n
        res(f"R{40+i}", R10K, f"A{i}_EN_CMD", "GND", "controller", (65 if chip == 1 else 190, 145 + n * 25),
            (bx - 2 + 3 * n, 85, 90), "EN command pull-down")

page('protection', '09 / Fused reverse-polarity protection', [
    'F1 -> Q1 drain; Q1 source -> protected 12V_FUSED bus. As v1.',
    'D1 cathode to source; anode to gate. R2 10k from gate to GND.',
    'D2 red LED: 12V_FUSED present.'])
add('Q1', 'IRF4905PBF', 'Package_TO_SOT_THT:TO-220-3_Vertical', [1, 2, 3],
    ['POL_GATE', '12V_PREPOL', '12V_FUSED'], 'protection', (70, 60), (126, 24, 90), 'As v1', lcsc='C2564',
    pin_names=['G', 'D / tab', 'S'])
res('R2', R10K, 'POL_GATE', 'GND', 'protection', (70, 110), (122, 32, 270), 'Gate pull-down')
add('D1', '1N4742A 12V', 'Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal', [1, 2],
    ['12V_FUSED', 'POL_GATE'], 'protection', (190, 110), (120, 9, 0), 'As v1', lcsc='C2545',
    pin_names=['K / source', 'A / gate'])
res('R3', R10K, '12V_FUSED', 'LED_12V', 'protection', (70, 160), (159.5, 106, 0), '~1 mA LED current')
add('D2', 'KT-0603R red', 'LED_SMD:LED_0603_1608Metric', [1, 2], ['GND', 'LED_12V'], 'protection',
    (190, 160), (163, 106, 180), '12V present', lcsc='C2286', assembly='JLC', pin_names=['K', 'A'])

page('mux', '10 / AS5600 I2C mux', [
    'TCA9548A at 0x70 (A0-A2 = GND). Teensy Wire: SDA 18, SCL 19, 400 kHz.',
    'Channel n-1 serves axis An. Channels 6/7 go to the spare header J9.',
    '4.7k pull-ups to 3V3 upstream and on every channel. Parallel module pull-ups stay within 3 mA.'])
add('U3', 'TCA9548APWR', 'Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm', list(range(1, 25)),
    ['GND', 'GND', 'MUX_RESET'] + [f'MUX_S{c}{n}' for n in range(4) for c in 'DC'] + ['GND'] +
    [f'MUX_S{c}{n}' for n in range(4, 8) for c in 'DC'] + ['GND', 'I2C_SCL', 'I2C_SDA', '3V3'],
    'mux', (130, 100), (93, 80, 0), 'TI TCA9548APWR', lcsc='C130026', assembly='JLC',
    pin_names=['A0', 'A1', '/RESET', 'SD0', 'SC0', 'SD1', 'SC1', 'SD2', 'SC2', 'SD3', 'SC3', 'GND',
               'SD4', 'SC4', 'SD5', 'SC5', 'SD6', 'SC6', 'SD7', 'SC7', 'A2', 'SCL', 'SDA', 'VCC'])
cap('C3', '3V3', 'GND', 'mux', (25, 150), (99, 75, 0), 'Mux bypass')
res('R4', R10K, 'MUX_RESET', '3V3', 'mux', (65, 150), (99, 85, 0), '/RESET pull-up')
pulls = [('I2C_SDA', 'I2C_SCL')] + [(f'MUX_SD{n}', f'MUX_SC{n}') for n in range(8)]
for n, pair in enumerate(pulls):
    for m, net in enumerate(pair):
        row_y = 68 if n % 2 == 0 else 92
        x = 82 + 2.0 * (2 * (n // 2) + m)
        res(f'R{60 + 2 * n + m}', R4K7, net, '3V3', 'mux', (25 + 40 * m, 30 + 12 * n),
            (x, row_y, 90), 'I2C pull-up')
add('J9', 'Spare I2C ch6/ch7 1x6', 'Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical',
    [1, 2, 3, 4, 5, 6], ['GND', '3V3', 'MUX_SD6', 'MUX_SC6', 'MUX_SD7', 'MUX_SC7'], 'mux', (130, 150),
    (84, 97, 90), 'Spare mux channels', pin_names=['GND', '3V3', 'SD6', 'SC6', 'SD7', 'SC7'])

page('wrist', '11 / STS3215 wrist bus', [
    'Replaces the Seeed bus servo board. Teensy Serial8 at 1 Mbaud: TX 35, RX 34.',
    'U4A drives DATA open-drain from TX; U4B pulls RX low from DATA. Own bytes echo, as on the bench.',
    'DATA and RX each have a 1k pull-up to 3V3. 74LVC inputs are 5V tolerant.',
    'Servo ports: Molex 5264-compatible 2.50 mm, pin 1 GND, 2 12V, 3 DATA (Feetech). Parallel = daisy chain.'])
add('U4', '74LVC2G07GW', 'Package_TO_SOT_SMD:SOT-363_SC-70-6', [1, 2, 3, 4, 5, 6],
    ['WRIST_TX', 'GND', 'SERVO_DATA', 'WRIST_RX', '3V3', 'SERVO_DATA'], 'wrist', (120, 80), (152, 140, 0),
    'Nexperia dual open-drain buffer', lcsc='C52140489', assembly='JLC',
    pin_names=['1A', 'GND', '2A', '2Y', 'VCC', '1Y'])
cap('C4', '3V3', 'GND', 'wrist', (60, 150), (152, 136, 0), 'Buffer bypass')
res('R5', R1K, 'SERVO_DATA', '3V3', 'wrist', (190, 150), (157, 140, 90), 'DATA pull-up')
res('R6', R1K, 'WRIST_RX', '3V3', 'wrist', (60, 175), (147, 140, 90), 'RX pull-up')
for n, y in [(7, 114), (8, 127)]:
    add(f'J{n}', 'STS3215 servo 5264-3P', 'Connector_Molex:Molex_SPOX_5267-03A_1x03_P2.50mm_Vertical',
        [1, 2, 3], ['GND', '12V_FUSED', 'SERVO_DATA'], 'wrist', (190, 60 + 35 * (n - 7)), (164, y, 270),
        'BOOMELE 5264-3A, Mini-SPOX compatible; JLC hand-solders (THT)', lcsc='C146133', assembly='JLC',
        pin_names=['GND', '12V', 'DATA'])
add('C7', '1000uF 35V EEUFR1V102B', 'Capacitor_THT:CP_Radial_D12.5mm_P5.00mm', [1, 2], ['12V_FUSED', 'GND'],
    'wrist', (60, 100), (147, 112, 0), 'Servo bulk; same type as axis bulk', lcsc='C128476', assembly='Hand')

# ---- footprints ------------------------------------------------------------
def save_fp(fp):
    path = V2 / 'design/TrueSkate.pretty' / (str(fp.GetFPID().GetLibItemName()) + '.kicad_mod')
    previous = path.read_text() if path.exists() else None
    k.PCB_IO_MGR.FindPlugin(k.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(V2 / 'design/TrueSkate.pretty'), fp)
    norm = lambda s: re.sub(r'\(uuid "[^"]+"\)', '(uuid "")', s)
    if previous is not None and norm(previous) == norm(path.read_text()): path.write_text(previous)

def edge_libraries():
    # As v1: project-local copies with silkscreen body graphics moved to Fab.
    for p in parts:
        lib, name = p['fp'].split(':', 1)
        if lib == 'TrueSkate': continue
        f = k.FootprintLoad(str(SHARE / 'footprints' / (lib + '.pretty')), name)
        assert f is not None, p['fp']
        if p['ref'] == 'Q1':
            for pad in f.Pads(): pad.SetDrillSize(xy(1.4, 1.4)); pad.SetSize(xy(2.2, 2.2))
        if lib not in ('Resistor_SMD', 'Capacitor_SMD', 'LED_SMD', 'Package_SO', 'Package_TO_SOT_SMD'):
            for g in f.GraphicalItems():
                if g.GetLayer() == k.F_SilkS: g.SetLayer(k.F_Fab)
        name = 'Edge_' + name
        f.SetFPID(k.LIB_ID('TrueSkate', name)); save_fp(f); p['fp'] = 'TrueSkate:' + name

# ---- board -----------------------------------------------------------------
def line(parent, a, z, layer, width=.15):
    s = k.PCB_SHAPE(parent); s.SetShape(k.SHAPE_T_SEGMENT); s.SetStart(xy(*a)); s.SetEnd(xy(*z))
    s.SetLayer(layer); s.SetWidth(k.FromMM(width)); parent.Add(s)

def board():
    b = k.BOARD(); b.SetCopperLayerCount(2); b.GetDesignSettings().SetBoardThickness(k.FromMM(1.6))
    b.GetDesignSettings().m_SolderMaskMinWidth = k.FromMM(.1)
    def nc_name(p, number):
        index = p['pins'].index(number)
        label = p['note'].split('Physical pin legend: ')[-1].split(',')[index] if p['ref'] in ('J1', 'J2') else p.get("pin_names", p["pins"])[index]
        return f"unconnected-({p['ref']}{'-'+label if label != number else ''}-Pad{number})"
    nets = {}
    names = {n or nc_name(p, num) for p in parts for num, n in zip(p['pins'], p['nets'])}
    for name in sorted(names): nets[name] = k.NETINFO_ITEM(b, name); b.Add(nets[name])
    fps = {}
    for p in parts:
        lib, name = p["fp"].split(":", 1)
        f = k.FootprintLoad(str(V2 / "design/TrueSkate.pretty"), name); assert f is not None, p["fp"]
        f.SetFPID(k.LIB_ID(lib, name)); f.SetReference(p["ref"]); f.SetValue(p["value"])
        f.SetPosition(xy(*p["pcb"][:2])); f.SetOrientationDegrees(p["pcb"][2])
        f.Reference().SetVisible(False); f.Value().SetVisible(False)
        path = k.KIID_PATH()
        for label in ("root", "sheet-" + p["page"], p["ref"]): path.push_back(k.KIID(uid(label)))
        f.SetPath(path)
        pin_net = dict(zip(p["pins"], p["nets"]))
        for pad in f.Pads():
            num = pad.GetNumber()
            if num in pin_net: pad.SetNet(nets[pin_net[num] or nc_name(p, num)])
        b.Add(f); fps[p["ref"]] = f
    # H4 moves up the left edge: the A1 AS5600 port occupies the lower-left corner.
    for n, (x, y) in enumerate([(4, 4), (WIDTH - 4, 4), (WIDTH - 4, HEIGHT - 4), (4, HEIGHT - 22)], 1):
        f = k.FootprintLoad(str(SHARE / "footprints/MountingHole.pretty"), "MountingHole_3.2mm_M3")
        f.SetAttributes(k.FP_BOARD_ONLY | k.FP_EXCLUDE_FROM_BOM | k.FP_EXCLUDE_FROM_POS_FILES)
        f.SetReference(f"H{n}"); f.Reference().SetVisible(False); f.Value().SetVisible(False)
        for hp in f.Pads(): hp.SetLocalClearance(k.FromMM(.5))
        f.SetPosition(xy(x, y)); b.Add(f)
    for a, z in [((0, 0), (WIDTH, 0)), ((WIDTH, 0), (WIDTH, HEIGHT)), ((WIDTH, HEIGHT), (0, HEIGHT)), ((0, HEIGHT), (0, 0))]:
        line(b, a, z, k.Edge_Cuts, .05)
    # Silkscreen is applied after routing by silkscreen.py.
    sx0, sy0, sx1, sy1 = SD_SERVICE
    for a, z in [((sx0, sy0), (sx1, sy0)), ((sx1, sy0), (sx1, sy1)), ((sx1, sy1), (sx0, sy1)), ((sx0, sy1), (sx0, sy0))]:
        line(b, a, z, k.Dwgs_User, .15)
    def pad(ref, n): return next(p for p in fps[ref].Pads() if p.GetNumber() == str(n))
    def pos(p): return k.ToMM(p.GetPosition().x), k.ToMM(p.GetPosition().y)
    def track(name, points, width, layer=k.F_Cu):
        for a, z in zip(points, points[1:]):
            if a == z: continue
            t = k.PCB_TRACK(b); t.SetStart(xy(*a)); t.SetEnd(xy(*z)); t.SetNet(nets[name])
            t.SetWidth(k.FromMM(width)); t.SetLayer(layer); t.SetLocked(True); b.Add(t)
    def via(name, at, size=1.2, drill=.6):
        v = k.PCB_VIA(b); v.SetPosition(xy(*at)); v.SetWidth(k.FromMM(size)); v.SetDrill(k.FromMM(drill))
        v.SetLayerPair(k.F_Cu, k.B_Cu); v.SetViaType(k.VIATYPE_THROUGH); v.SetNet(nets[name]); v.SetLocked(True); b.Add(v)
    def route(ref, n, ref2, n2, width=1, layer=k.F_Cu, bends=()):
        a, z = pad(ref, n), pad(ref2, n2); assert a.GetNetname() == z.GetNetname()
        track(a.GetNetname(), [pos(a), *bends, pos(z)], width, layer)
    # Per-axis phases and Mini supply copper: v1 geometry.
    for i in range(1, 7):
        ap = lambda x, y: axis_point(i, x, y)
        for ph in (1, 2, 3):
            a = pos(pad(f"J{10+i}", f"P{4-ph}")); end = pos(pad(f"J{20+i}", ph))
            lane = 1.4 - (ph - 1) * 1.4
            phase_y = {1: 16.556, 2: 19.096, 3: 21.636}[ph]
            track(f"A{i}_PH{ph}", [a, ap(lane, phase_y), ap(lane, 12 - 2 * ph), ap(6.58 - 2.54 * (ph - 1), 12 - 2 * ph), end], 1)
        mini, bulk, cer = f"J{10+i}", f"C{10+i}", f"C{20+i}"
        route(mini, 'VIN', bulk, 1, 2, bends=[ap(12.237, 41.5)])
        route(mini, 'VIN', cer, 1, .6, bends=[ap(12.237, 37)])
        track('12V_FUSED', [ap(12.5, 53), pos(pad(bulk, 1))], 2)
    # Bank backbones and the common trunk: 12 mm, as v1, stretched to the taller board.
    track('12V_FUSED', [(20.5, 53), (112, 53), (112, HEIGHT - 53), (21.5, HEIGHT - 53)], 12)
    for p in fps['F1'].Pads():
        pp = pos(p)
        if p.GetNumber() == '2': track('12V_PREPOL', [pp, (pp[0], 21.46), (131, 21.46)], 6)
        if p.GetNumber() == '1': track('12V_IN', [pp, (pp[0], 56), pos(pad('J5', 1))], 6)
    track('12V_PREPOL', [pos(pad('Q1', 2)), (131, 21.46)], 2)
    track('12V_FUSED', [pos(pad('Q1', 3)), (121.5, 18.92)], 2)
    track('12V_FUSED', [(121.5, 18.92), (112, 18.92)], 6)
    track('12V_FUSED', [(112, 18.92), (112, 53)], 12)
    track('POL_GATE', [pos(pad('Q1', 1)), (126, 28), pos(pad('R2', 1))], .3)
    track('POL_GATE', [pos(pad('D1', 2)), (145, 9), (145, 34), (124, 34)], .3, k.B_Cu)
    via('POL_GATE', (124, 34), .8, .4); track('POL_GATE', [(124, 34), pos(pad('R2', 1))], .3)
    track('12V_FUSED', [pos(pad('D1', 1)), (120, 15.5), (121.5, 18.92)], .6)
    track('12V_PREPOL', [pos(pad('Q1', 2)), (131, 21.46), (132.5, 21.46)], 2, k.B_Cu)
    track('12V_PREPOL', [(131, 21.46), (132.5, 21.46)], 6, k.B_Cu)
    track('12V_FUSED', [pos(pad('Q1', 3)), (121.5, 18.92)], 2, k.B_Cu)
    track('12V_FUSED', [(121.5, 18.92), (120, 18.92)], 6, k.B_Cu)
    for name, points in [('12V_PREPOL', [(131, 21.46), (132.5, 21.46), (131, 22.96), (132.5, 22.96)]),
                         ('12V_FUSED', [(120, 18.92), (121.5, 18.92), (120, 17.42), (121.5, 17.42)])]:
        for x, y in points:
            v = k.PCB_VIA(b); v.SetPosition(xy(x, y)); v.SetWidth(k.FromMM(1.2)); v.SetDrill(k.FromMM(.6))
            v.SetLayerPair(k.F_Cu, k.B_Cu); v.SetViaType(k.VIATYPE_THROUGH); v.SetNet(nets[name]); v.SetLocked(True); b.Add(v)
    # Wrist servo feed: 2.5 mm from the trunk, 1.5 mm into each servo port, bulk cap tap.
    j7, j8 = pos(pad('J7', 2)), pos(pad('J8', 2))
    track('12V_FUSED', [(115, 100), (158, 100), (158, j8[1])], 2.5)
    track('12V_FUSED', [(158, j7[1]), j7], 1.5); track('12V_FUSED', [(158, j8[1]), j8], 1.5)
    track('12V_FUSED', [pos(pad('C7', 1)), (pos(pad('C7', 1))[0], 100)], 2)
    track('12V_FUSED', [pos(pad('R3', 1)), (158, pos(pad('R3', 1))[1])], .4)
    # GND fanouts: every SMD ground pad gets a locked stub + via, so the pour is
    # never the only path through dense routing. Recorded for route.py keepouts.
    import math
    fan = []
    def fanout(ref, n, end, viad=.7):
        x, y = pos(pad(ref, n)); track('GND', [(x, y), end], .25); via('GND', end, viad, .3)
        fan.append(dict(ref=ref, pad=str(n), start=[x, y], end=list(end), via=viad))
    # TSSOP mux: stubs run inward to vias under the body, leaving every outer escape free.
    for n, dx, dy in [(1, 1.9, .33), (12, 1.9, 0), (21, -1.9, 0)]:
        x, y = pos(pad('U3', n)); fanout('U3', n, (round(x + dx, 3), round(y + dy, 3)))
    x2, y2 = pos(pad('U3', 2)); track('GND', [(x2, y2), (x2 + 1.9, y2)], .25)
    # Everything else: search directions/lengths for a stub + via clear of foreign copper.
    obst = []                                    # (x, y, r) circles of non-GND copper
    for f in fps.values():
        for p_ in f.Pads():
            if p_.GetNetname() == 'GND': continue
            px, py = pos(p_); obst.append((px, py, math.hypot(k.ToMM(p_.GetSize().x), k.ToMM(p_.GetSize().y)) / 2))
    segs = [(k.ToMM(t.GetStart().x), k.ToMM(t.GetStart().y), k.ToMM(t.GetEnd().x), k.ToMM(t.GetEnd().y), k.ToMM(t.GetWidth()) / 2)
            for t in b.GetTracks() if not isinstance(t, k.PCB_VIA) and t.GetNetname() != 'GND']
    guards = []
    for i in range(1, 7):
        a_, z_ = axis_point(i, -2, 0), axis_point(i, 12.5, 34.75)
        guards.append((min(a_[0], z_[0]), min(a_[1], z_[1]), max(a_[0], z_[0]), max(a_[1], z_[1])))
    def seg_d(px, py, ax, ay, zx, zy):
        dx, dy = zx - ax, zy - ay; L = dx * dx + dy * dy
        u = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L)) if L else 0
        return math.hypot(px - ax - u * dx, py - ay - u * dy)
    def legal(x, y, ex, ey):
        if not (2 <= ex <= WIDTH - 2 and 2 <= ey <= HEIGHT - 2): return False
        if any(g[0] - .6 <= ex <= g[2] + .6 and g[1] - .6 <= ey <= g[3] + .6 for g in guards): return False
        for ox, oy, r in obst:
            if math.hypot(ex - ox, ey - oy) < r + .35 + .35: return False
            if seg_d(ox, oy, x, y, ex, ey) < r + .125 + .3 and math.hypot(x - ox, y - oy) > .01: return False
        for ax, ay, zx, zy, w in segs:
            if seg_d(ex, ey, ax, ay, zx, zy) < w + .35 + .35: return False
        for f_ in fan:
            if math.hypot(ex - f_['end'][0], ey - f_['end'][1]) < 1.3: return False
        return True
    # U4 (SOT-363, 0.65 mm pitch): straight stub between pins 1 and 3 clears their
    # pads by 0.33 mm (rule 0.2); the circle search above is too conservative here.
    x4, y4 = pos(pad('U4', 2)); fanout('U4', 2, (round(x4 - 2.0, 3), y4))
    # SH sockets: pin 6 (GND) tied straight to the adjacent GND mounting pad.
    for i in range(1, 7):
        j = fps[f'J{30+i}']; p6 = pos(pad(f'J{30+i}', 6))
        mp = min((q for q in j.Pads() if q.GetNumber() == 'MP'), key=lambda q: math.dist(pos(q), p6))
        track('GND', [p6, pos(mp)], .3)
    unfanned = []
    for p in parts:
        if p['ref'] in ('U3',) or p['assembly'] != 'JLC': continue
        if p['ref'].startswith('J3'): continue
        for p_ in fps[p['ref']].Pads():
            if p_.GetNetname() != 'GND' or p_.GetAttribute() != k.PAD_ATTRIB_SMD: continue
            if (p['ref'], p_.GetNumber()) in {(f_['ref'], f_['pad']) for f_ in fan}: continue
            x, y = pos(p_); done = False
            for L in (1.6, 2.0, 2.5, 3.0):
                for ang in range(0, 360, 45):
                    ex, ey = round(x + L * math.cos(math.radians(ang)), 3), round(y + L * math.sin(math.radians(ang)), 3)
                    if legal(x, y, ex, ey):
                        fanout(p['ref'], p_.GetNumber(), (ex, ey)); done = True; break
                if done: break
            if not done: unfanned.append(f"{p['ref']}.{p_.GetNumber()}")
    (V2 / 'design/data').mkdir(exist_ok=True)
    (V2 / 'design/data/gnd-fanouts.json').write_text(json.dumps(dict(fanouts=fan, unfanned=unfanned), indent=1) + '\n')
    if unfanned: print('GND pads left to the pour:', ', '.join(unfanned))
    # J6 kill return: explicit GND trace to the J5 GND terminal (v1 bench fault).
    j6g, j5g = pos(pad('J6', 2)), pos(pad('J5', 2))
    track('GND', [j6g, (j6g[0] - 4, j6g[1])], .8)
    via('GND', (j6g[0] - 4, j6g[1]))
    for layer in (k.F_Cu, k.B_Cu):
        z = k.ZONE(b); z.SetLayer(layer); z.SetNet(nets["GND"]); z.SetLocalClearance(k.FromMM(.3))
        z.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS); z.SetMinThickness(k.FromMM(.25))
        z.SetPadConnection(k.ZONE_CONNECTION_FULL)
        o = z.Outline(); o.NewOutline()
        for x, y in [(1, 1), (WIDTH - 1, 1), (WIDTH - 1, HEIGHT - 1), (1, HEIGHT - 1)]: o.Append(int(k.FromMM(x)), int(k.FromMM(y)))
        b.Add(z)
    k.ZONE_FILLER(b).Fill(b.Zones())
    pcb = V2 / 'design' / (PROJECT + ".kicad_pcb")
    k.SaveBoard(str(pcb), b, True)
    stack = '(stackup (layer "F.SilkS" (type "Top Silk Screen")) (layer "F.Mask" (type "Top Solder Mask") (thickness 0.01)) (layer "F.Cu" (type "copper") (thickness 0.035)) (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02)) (layer "B.Cu" (type "copper") (thickness 0.035)) (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01)) (layer "B.SilkS" (type "Bottom Silk Screen")) (copper_finish "HASL lead-free") (dielectric_constraints no))'
    pcb.write_text(pcb.read_text().replace('(setup', '(setup ' + stack, 1))

def bom():
    (V2 / "design/data").mkdir(exist_ok=True)
    (V2 / "design/data/circuit.json").write_text(json.dumps(parts, indent=2) + "\n")
    (V2 / "bom").mkdir(exist_ok=True)
    with (V2 / "bom/bom-review.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["Reference", "Value", "Footprint", "LCSC", "Assembly", "Notes"])
        for p in parts: w.writerow([p["ref"], p["value"], p["fp"], p["lcsc"], p["assembly"], p["note"]])

if __name__ == "__main__":
    edge_libraries()
    write_project(V2 / 'design', PROJECT, parts)
    write_schematic(V2 / 'design', PROJECT, parts, pages, uid)
    bom(); board()
    print(f"Generated {len(parts)} parts on {WIDTH} x {HEIGHT} mm. Signals unrouted; run route.py.")
