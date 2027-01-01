"""Single source of truth for the trash-sensor node board (rev A).

Every part is listed once with its schematic symbol, footprint, pin->net map,
board position and BOM data. gen_sch.py turns this into the KiCad schematic,
gen_pcb.py into the placed and routed board, and export.py into the BOM.

Board coordinates are millimetres, origin at the top-left corner of the board,
x to the right and y down (KiCad convention). Rotation is degrees CCW.
"""

PROJECT = "trash-sensor-node"
TITLE = "RecyKOOL trash-bin fill sensor node"
REV = "A"
DATE = "2026-11-09"

BOARD_W = 66.0
BOARD_H = 40.0
CORNER_R = 2.0

# ---------------------------------------------------------------- footprints
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
LED0603 = "LED_SMD:LED_0603_1608Metric"
SOD123 = "Diode_SMD:D_SOD-123"
DSMA = "Diode_SMD:D_SMA"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
SOT236 = "Package_TO_SOT_SMD:SOT-23-6"
SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
QFN16 = "trashsense:VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm_ThermalVias_D0.3mm"
B3U = "Button_Switch_SMD:SW_SPST_B3U-1000P"
HDR = "Connector_PinHeader_2.54mm:PinHeader_1x%02d_P2.54mm_Vertical"
HOLE = "MountingHole:MountingHole_3.2mm_M3"
FID = "Fiducial:Fiducial_1mm_Mask2mm"

PARTS = []


def P(ref, value, sym, fp, x, y, rot, pins, group, mfr="", mpn="", desc="",
      side="F", dnp=False, bom=True):
    PARTS.append(dict(ref=ref, value=value, sym=sym, fp=fp, x=x, y=y, rot=rot,
                      pins={str(k): v for k, v in pins.items()}, group=group,
                      mfr=mfr, mpn=mpn, desc=desc, side=side, dnp=dnp, bom=bom))


def R(ref, value, x, y, rot, n1, n2, group, mpn, dnp=False):
    desc = "Resistor 0R jumper 0603" if value == "0R" else "Resistor %s 1%% 0603" % value
    P(ref, value, "Device:R", R0603, x, y, rot, {1: n1, 2: n2}, group,
      "Yageo", mpn, desc, dnp=dnp)


def C(ref, value, fp, x, y, rot, n1, n2, group, mfr, mpn, desc, dnp=False):
    P(ref, value, "Device:C", fp, x, y, rot, {1: n1, 2: n2}, group, mfr, mpn, desc, dnp=dnp)


# ------------------------------------------------------------------ radio/MCU
P("U4", "RAK3172-9-SM-NI", "trashsense:RAK3172", "RF_Module:RAK3172", 24.5, 21.75, 0, {
    1: "DBG_RX", 2: "DBG_TX", 4: "UART1_TX", 5: "UART1_RX", 6: "LED_STAT",
    7: "SWDIO", 8: "SWCLK", 9: "I2C_SCL", 10: "I2C_SDA", 11: "GND", 12: "RF_MOD",
    17: "GND", 18: "GND", 19: "SENS_EN", 20: "PGOOD_N", 21: "BOOT0", 22: "NRST",
    23: "GND", 24: "+3V3", 25: "AUX2", 28: "GND", 31: "AUX1", 32: "VBAT_SENSE"},
  "MCU and radio", "RAKwireless", "RAK3172-9-SM-NI",
  "LoRaWAN module, STM32WLE5CC, US915/AU915/AS923, FCC/ISED certified, RF on pin 12 (RAK order code 306041 no-IPEX; confirm 306041/no-IPEX on JLCPCB C18548052, not C19723905 -SM-I; DigiKey 4735-RAK3172-9-SM-NICT-ND)")
P("J9", "SMA", "Connector:Conn_Coaxial", "Connector_Coaxial:SMA_Amphenol_132291-12_Vertical",
  6.0, 27.0, 0, {1: "RF_ANT", 2: "GND"}, "MCU and radio", "Amphenol RF", "132291-12",
  "SMA jack, straight, bulkhead rear-mount, PCB through-hole, 50 ohm", side="B")
R("R19", "0R", 12.775, 27.0, 0, "RF_ANT", "RF_MOD", "MCU and radio", "RC0603JR-070RL")
C("C14", "DNP", C0603, 10.45, 26.225, 90, "RF_ANT", "GND", "MCU and radio", "", "",
  "Antenna matching shunt, not fitted", dnp=True)
C("C13", "DNP", C0603, 15.1, 27.775, 270, "RF_MOD", "GND", "MCU and radio", "", "",
  "Antenna matching shunt, not fitted", dnp=True)
C("C6", "100n", C0603, 34.2, 16.5, 90, "GND", "+3V3", "MCU and radio",
  "Yageo", "CC0603KRX7R9BB104", "Capacitor 100 nF 50 V X7R 0603")
C("C5", "22u", C0805, 36.0, 12.6, 0, "+3V3", "GND", "MCU and radio",
  "Samsung", "CL21A226MPQNNNE", "Capacitor 22 uF 10 V X5R 0805")
P("SW1", "RESET", "Switch:SW_Push", B3U, 37.5, 20.4, 0, {1: "NRST", 2: "GND"},
  "MCU and radio", "Omron", "B3U-1000P", "Tactile switch SMD")
C("C11", "100n", C0603, 37.5, 22.9, 0, "NRST", "GND", "MCU and radio",
  "Yageo", "CC0603KRX7R9BB104", "Capacitor 100 nF 50 V X7R 0603")
P("SW2", "BOOT", "Switch:SW_Push", B3U, 37.5, 25.4, 0, {1: "BOOT0", 2: "+3V3"},
  "MCU and radio", "Omron", "B3U-1000P", "Tactile switch SMD")
R("R18", "10k", 37.5, 27.9, 0, "BOOT0", "GND", "MCU and radio", "RC0603FR-0710KL")
P("D4", "GREEN", "Device:LED", LED0603, 6.0, 17.6, 0, {1: "GND", 2: "LED_A"},
  "MCU and radio", "Lite-On", "LTST-C191KGKT", "LED green 0603 (status)")
R("R17", "1k", 10.0, 17.6, 0, "LED_A", "LED_STAT", "MCU and radio", "RC0603FR-071KL")
R("R9", "1M", 22.8, 11.4, 0, "VBAT_SENSE", "VBAT", "MCU and radio", "RC0603FR-071ML")
R("R10", "1M", 19.4, 11.4, 0, "GND", "VBAT_SENSE", "MCU and radio", "RC0603FR-071ML")
C("C10", "100n", C0603, 19.4, 9.6, 0, "GND", "VBAT_SENSE", "MCU and radio",
  "Yageo", "CC0603KRX7R9BB104", "Capacitor 100 nF 50 V X7R 0603")

# ---------------------------------------------------------------------- debug
P("J6", "UART", "Connector_Generic:Conn_01x06", HDR % 6, 9.0, 2.6, 90,
  {1: "GND", 4: "DBG_RX", 5: "DBG_TX"}, "Programming and debug",
  "Wurth", "61300611121", "Pin header 1x6 2.54 mm, FTDI cable pinout (VCC not connected)")
P("J7", "SWD", "Connector_Generic:Conn_01x05", HDR % 5, 2.6, 9.0, 0,
  {1: "+3V3", 2: "SWCLK", 3: "GND", 4: "SWDIO", 5: "NRST"}, "Programming and debug",
  "Wurth", "61300511121", "Pin header 1x5 2.54 mm, ST-LINK SWD order")

# ---------------------------------------------------------- temperature / I2C
P("U5", "TMP1075DR", "Sensor_Temperature:TMP1075D", SOIC8, 9.5, 12.5, 0,
  {1: "I2C_SDA", 2: "I2C_SCL", 4: "GND", 5: "GND", 6: "GND", 7: "GND", 8: "+3V3_SW"},
  "Sensors", "Texas Instruments", "TMP1075DR", "Temperature sensor, I2C, +/-1 C, SOIC-8, address 0x48")
C("C9", "100n", C0603, 12.0, 8.5, 0, "GND", "+3V3_SW", "Sensors",
  "Yageo", "CC0603KRX7R9BB104", "Capacitor 100 nF 50 V X7R 0603")
R("R15", "4k7", 14.4, 10.5, 90, "I2C_SDA", "+3V3_SW", "Sensors", "RC0603FR-074K7L")
R("R16", "4k7", 14.4, 13.7, 90, "I2C_SCL", "+3V3_SW", "Sensors", "RC0603FR-074K7L")
P("J5", "QWIIC", "Connector_Generic_MountingPin:Conn_01x04_MountingPin",
  "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", 27.8, 3.4, 180,
  {1: "GND", 2: "+3V3_SW", 3: "I2C_SDA", 4: "I2C_SCL", "MP": "GND"}, "Sensors",
  "JST", "SM04B-SRSS-TB", "JST SH 4-pin, Qwiic / STEMMA QT pinout (second sensor: ToF or radar)")
P("J8", "AUX", "Connector_Generic:Conn_01x04", HDR % 4, 33.5, 2.6, 90,
  {1: "+3V3_SW", 2: "AUX1", 3: "AUX2", 4: "GND"}, "Sensors",
  "Wurth", "61300411121", "Pin header 1x4 2.54 mm, two spare ADC/GPIO pins", dnp=True)

# ------------------------------------------------------- switched sensor rail
P("U3", "TPS22917DBVR", "Power_Management:TPS22917DBV", SOT236, 46.0, 10.0, 0,
  {1: "+3V3", 2: "GND", 3: "SENS_EN", 4: "CT", 5: "QOD", 6: "+3V3_SW"},
  "Sensor power and connector", "Texas Instruments", "TPS22917DBVR",
  "Load switch 1-5.5 V 2 A, 10 nA off, SOT-23-6 (alt: TPS22917DBVT / LCSC C2680344)")
R("R20", "100R", 49.75, 10.35, 0, "QOD", "+3V3_SW", "Sensor power and connector", "RC0603FR-07100RL")
R("R12", "100k", 42.4, 11.9, 0, "GND", "SENS_EN", "Sensor power and connector", "RC0603FR-07100KL")
C("C12", "1n", C0603, 46.0, 12.6, 180, "CT", "+3V3", "Sensor power and connector",
  "Yageo", "CC0603KRX7R9BB102", "Capacitor 1 nF 50 V X7R 0603 (rise-time, CT to VIN per TI)")
C("C7", "1u", C0603, 49.9, 8.7, 0, "+3V3_SW", "GND", "Sensor power and connector",
  "Samsung", "CL10A105KA8NNNC", "Capacitor 1 uF 25 V X5R 0603")
C("C8", "10u", C0805, 55.9, 6.2, 90, "GND", "+3V3_SW", "Sensor power and connector",
  "Samsung", "CL21A106KOQNNNE", "Capacitor 10 uF 16 V X5R 0805")
R("R13", "330R", 52.2, 11.6, 90, "UART1_TX", "SENS_RX", "Sensor power and connector", "RC0603FR-07330RL")
R("R14", "330R", 52.2, 14.9, 270, "UART1_RX", "SENS_TX", "Sensor power and connector", "RC0603FR-07330RL")
P("D5", "SP0502BAHTG", "Power_Protection:SP0502BAHT", SOT23, 55.1, 13.25, 180,
  {1: "SENS_TX", 2: "SENS_RX", 3: "GND"}, "Sensor power and connector",
  "Littelfuse", "SP0502BAHTG", "ESD diode array, 2 channel, SOT-23")
P("J4", "SENSOR+SOLAR", "Connector:Screw_Terminal_01x06",
  "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-6-3.5-H_1x06_P3.50mm_Horizontal",
  60.8, 22.0, 90,
  {6: "+3V3_SW", 5: "GND", 4: "SENS_RX", 3: "SENS_TX", 2: "SOLAR_IN", 1: "GND"},
  "Sensor power and connector", "Phoenix Contact", "1984659",
  "Screw terminal 6-pos 3.5 mm: sensor V+, GND, RX, TX, solar +, solar -")

# -------------------------------------------------------------- power inputs
P("J1", "USB-C", "Connector:USB_C_Receptacle_PowerOnly_6P",
  "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal", 62.4, 33.0, 90,
  {"A5": "CC1", "B5": "CC2", "A9": "VBUS", "B9": "VBUS", "A12": "GND", "B12": "GND", "SH": "GND"},
  "Power input", "GCT", "USB4125-GF-A", "USB Type-C receptacle, power only, 6 pin")
R("R1", "5k1", 56.2, 33.9, 0, "GND", "CC1", "Power input", "RC0603FR-075K1L")
R("R2", "5k1", 56.2, 32.1, 0, "GND", "CC2", "Power input", "RC0603FR-075K1L")
P("D1", "MBR120VLSFT1G", "Device:D_Schottky", SOD123, 50.9, 20.9, 0, {1: "VIN_CHG", 2: "VBUS"},
  "Power input", "onsemi", "MBR120VLSFT1G", "Schottky 20 V 1 A low-Vf SOD-123FL (USB input)")
P("D2", "MBR120VLSFT1G", "Device:D_Schottky", SOD123, 50.9, 18.3, 0, {1: "VIN_CHG", 2: "SOLAR_IN"},
  "Power input", "onsemi", "MBR120VLSFT1G", "Schottky 20 V 1 A low-Vf SOD-123FL (solar input)")
P("D3", "SMAJ9.0A", "Device:D_TVS", DSMA, 55.2, 20.25, 270, {1: "SOLAR_IN", 2: "GND"},
  "Power input", "Littelfuse", "SMAJ9.0A", "TVS 9 V 400 W unidirectional SMA (solar input)")

# -------------------------------------------------------------------- charger
P("U1", "BQ24074RGTR", "Battery_Management:BQ24074RGT", QFN16, 46.05, 27.05, 0, {
    1: "TS", 2: "VBAT", 3: "VBAT", 4: "GND", 5: "GND", 6: "EN1", 7: "PGOOD_N", 8: "GND",
    9: "CHG_N", 10: "VSYS", 11: "VSYS", 12: "ILIM", 13: "VIN_CHG", 14: "TMR", 16: "ISET",
    17: "GND"},
  "Charger and power path", "Texas Instruments", "BQ24074RGTR",
  "Li-ion charger with power path, 10.5 V OVP, input DPM, NTC, VQFN-16")
C("C1", "4u7", C0805, 48.5, 23.4, 0, "VIN_CHG", "GND", "Charger and power path",
  "Samsung", "CL21A475KAQNNNE", "Capacitor 4.7 uF 25 V X5R 0805")
R("R6", "1k", 44.2, 23.2, 90, "ISET", "GND", "Charger and power path", "RC0603FR-071KL")
R("R7", "68k1", 45.9, 23.2, 90, "TMR", "GND", "Charger and power path", "RC0603FR-0768K1L")
R("R5", "1k5", 50.2, 25.6, 0, "ILIM", "GND", "Charger and power path", "RC0603FR-071K5L")
C("C2", "10u", C0805, 50.6, 27.5, 0, "VSYS", "GND", "Charger and power path",
  "Samsung", "CL21A106KOQNNNE", "Capacitor 10 uF 16 V X5R 0805")
C("C3", "10u", C0805, 41.8, 27.05, 0, "GND", "VBAT", "Charger and power path",
  "Samsung", "CL21A106KOQNNNE", "Capacitor 10 uF 16 V X5R 0805")
P("D6", "AMBER", "Device:LED", LED0603, 51.2, 31.4, 0, {1: "CHG_N", 2: "CHG_A"},
  "Charger and power path", "Lite-On", "LTST-C191KFKT", "LED orange 0603 (charging)")
R("R8", "1k", 53.6, 29.6, 90, "CHG_A", "VSYS", "Charger and power path", "RC0603FR-071KL")
R("R4", "200k", 44.4, 30.6, 0, "GND", "EN1", "Charger and power path", "RC0603FR-07200KL")
R("R3", "100k", 44.4, 32.4, 180, "EN1", "VIN_CHG", "Charger and power path", "RC0603FR-07100KL")
P("J2", "NTC", "Connector_Generic:Conn_01x02",
  "Connector_JST:JST_ZH_B2B-ZR_1x02_P1.50mm_Vertical", 44.0, 16.0, 0, {1: "TS", 2: "GND"},
  "Charger and power path", "JST", "B2B-ZR",
  "JST ZH 2-pin, pack-coupled 10k NTC header (do not fit TH1 when used)")
P("TH1", "10k NTC", "Device:Thermistor_NTC", R0603, 44.8, 20.1, 0, {1: "TS", 2: "GND"},
  "Charger and power path", "TDK", "NTCG163JF103FT1",
  "NTC thermistor 10k B3380 0603 (on-board fallback, DNP when J2 pack NTC used; alt: Murata NCU18XH103F60RB C440252)",
  dnp=True)

# -------------------------------------------------------------------- battery
P("J3", "BATTERY", "Connector_Generic:Conn_01x02",
  "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical", 42.0, 36.2, 0,
  {1: "GND", 2: "BAT_P"}, "Battery", "JST", "B2B-PH-K-S",
  "JST PH 2-pin, 1S Li-ion pack with protection (pin 2 = +)")
P("Q1", "DMG2305UX", "Transistor_FET:DMG2301L", SOT23, 48.7, 34.3, 180,
  {1: "Q1_G", 2: "VBAT", 3: "BAT_P"}, "Battery", "Diodes Inc.", "DMG2305UX-7",
  "P-MOSFET -20 V 4.2 A SOT-23 (reverse-battery protection, driven by Q2)")
R("R11", "4M7", 51.7, 34.0, 90, "VBAT", "Q1_G", "Battery", "RC0603FR-074M7L")
C("C15", "100n", C0603, 53.5, 34.0, 90, "VBAT", "Q1_G", "Battery",
  "Yageo", "CC0603KRX7R9BB104", "Capacitor 100 nF 50 V X7R 0603")
P("Q2", "BSS138", "Transistor_FET:BSS138", SOT23, 52.4, 37.6, 0,
  {1: "BAT_P", 2: "GND", 3: "Q1_G"}, "Battery", "onsemi", "BSS138LT1G",
  "N-MOSFET 50 V 200 mA SOT-23 (pack-driven Q1 gate switch; alt: BSS138-7-F C40912)")
R("R21", "10M", 48.4, 37.2, 0, "BAT_P", "GND", "Battery", "RC0603FR-0710ML")

# ------------------------------------------------------------------ regulator
P("U2", "MCP1700T-3302E/TT", "Regulator_Linear:MCP1700x-330xxTT", SOT23, 39.0, 16.5, 0,
  {1: "GND", 2: "+3V3", 3: "VSYS"}, "3.3 V regulator", "Microchip", "MCP1700T-3302E/TT",
  "LDO 3.3 V 250 mA, 1.6 uA quiescent, SOT-23")
C("C4", "10u", C0805, 36.0, 16.5, 90, "+3V3", "GND", "3.3 V regulator",
  "Samsung", "CL21A106KOQNNNE", "Capacitor 10 uF 16 V X5R 0805")

# ----------------------------------------------------------------- mechanical
for i, (hx, hy) in enumerate([(3.5, 3.5), (3.5, 36.5), (47.0, 3.5), (36.0, 36.5)], 1):
    P("H%d" % i, "M3", "Mechanical:MountingHole", HOLE, hx, hy, 0, {}, "Mechanical", bom=False)
for i, (fx, fy) in enumerate([(10.0, 37.5), (56.0, 38.2), (20.0, 5.9)], 1):
    P("FID%d" % i, "FID", "Mechanical:Fiducial", FID, fx, fy, 0, {}, "Mechanical", bom=False)

MOUNT_HOLES = [(p["x"], p["y"]) for p in PARTS if p["ref"].startswith("H")]
SMA_POS = (6.0, 27.0)

# ------------------------------------------------------------- net properties
POWER_NETS = ["VBUS", "SOLAR_IN", "VIN_CHG", "VSYS", "VBAT", "BAT_P", "+3V3", "+3V3_SW"]
RF_NETS = ["RF_ANT", "RF_MOD"]
PWR_FLAG_NETS = ["GND", "VIN_CHG", "BAT_P", "VBUS", "SOLAR_IN"]

# Verified LCSC part numbers keyed by MPN. Blank/omitted entries are
# through-hole connectors (J4, J6, J7, J8, J9) not carried under the exact MPN
# on LCSC.
# - TPS22917DBVR (C2681320): TPS22917DBVT (LCSC C2680344) is the 250-pc
#   small-reel alternate (same SOT-23-6 IC) if DBVR is out of stock.
# - RAK3172-9-SM-NI (C18548052): RAK order code 306041 (no-IPEX, RF on pin 12);
#   confirm 306041 / no-IPEX on JLCPCB C18548052 (not C19723905 -SM-I) before
#   ordering. DigiKey alternate: 4735-RAK3172-9-SM-NICT-ND.
LCSC = {
    "CL21A475KAQNNNE": "C1779",
    "CL21A106KOQNNNE": "C1713",
    "CL21A226MPQNNNE": "C29277",
    "CC0603KRX7R9BB104": "C14663",
    "CL10A105KA8NNNC": "C5673",
    "CC0603KRX7R9BB102": "C100040",
    "MBR120VLSFT1G": "C223608",
    "SMAJ9.0A": "C151248",
    "LTST-C191KGKT": "C125098",
    "SP0502BAHTG": "C207261",
    "LTST-C191KFKT": "C160478",
    "USB4125-GF-A": "C5246813",      # LCSC lists USB4125-GF-A-0190 (same connector/footprint)
    "B2B-ZR": "C158011",             # LCSC lists B2B-ZR(LF)(SN); C20088552 is the same part with no stock
    "B2B-PH-K-S": "C131337",         # LCSC lists B2B-PH-K-S(LF)(SN)
    "SM04B-SRSS-TB": "C160404",      # LCSC lists SM04B-SRSS-TB(LF)(SN)
    "DMG2305UX-7": "C150470",
    "BSS138LT1G": "C82045",          # alt: BSS138-7-F (C40912)
    "RC0603FR-075K1L": "C105580",
    "RC0603FR-07100KL": "C14675",
    "RC0603FR-07200KL": "C105574",
    "RC0603FR-071K5L": "C114668",
    "RC0603FR-0768K1L": "C185315",  # not C245997: that is RC0603FR-07681RL, 681 ohm
    "RC0603JR-070RL": "C95177",
    "RC0603FR-071KL": "C22548",
    "RC0603FR-071ML": "C105578",
    "RC0603FR-074M7L": "C123423",
    "RC0603FR-0710ML": "C114606",
    "RC0603FR-0710KL": "C98220",
    "RC0603FR-07330RL": "C105881",
    "RC0603FR-074K7L": "C99782",
    "RC0603FR-07100RL": "C105588",
    "B3U-1000P": "C231329",
    "NTCG163JF103FT1": "C76589",     # DNP fallback NTC (alt: Murata NCU18XH103F60RB C440252)
    "BQ24074RGTR": "C54313",
    "MCP1700T-3302E/TT": "C39051",
    "TPS22917DBVR": "C2681320",      # alt: TPS22917DBVT (C2680344)
    "RAK3172-9-SM-NI": "C18548052",  # RAK order code 306041 (no-IPEX, not C19723905 -SM-I)
    "TMP1075DR": "C2878381",
}

# Things that are bought but not soldered to the board.
OFF_BOARD = [
    ("Battery", "Adafruit", "354", "Li-ion pack 3.7 V 4400 mAh, 2x18650, protection PCB, JST-PH", 1),
    ("Battery thermistor", "Semitec", "103AT-2", "10k NTC B3435, the type the charger data sheet names; bare 17 mm leads: solder and sleeve two AWG 28-26 wires, tape to battery pack (alt: Murata NXFT15XH103FA2B100, 100 mm flexible lead, obsolete)", 1),
    ("Thermistor plug", "JST", "ZHR-2", "ZH 2-pin housing for the thermistor lead, mates with J2 (either way round)", 1),
    ("Thermistor plug contact", "JST", "SZH-002T-P0.5", "ZH crimp contact, AWG 28-26, insulation 0.8-1.1 mm", 2),
    ("Ultrasonic sensor", "DFRobot", "SEN0311", "A02YYUW waterproof ultrasonic sensor, UART, 3-450 cm, IP67", 1),
    ("Antenna", "TE Connectivity / Linx", "ANT-916-CW-HWR-SMA", "915 MHz half-wave whip, SMA male (ground-plane independent)", 1),
    ("Cable gland", "generic", "PG7", "PG7 nylon cable gland, 3-6.5 mm cable, with nut and seal", 1),
    ("Programming cable", "FTDI", "TTL-232R-3V3", "USB to 3.3 V UART cable, 6-pin 0.1 in", 1),
]


def nets():
    out = []
    for p in PARTS:
        for n in p["pins"].values():
            if n not in out:
                out.append(n)
    return out


def part(ref):
    for p in PARTS:
        if p["ref"] == ref:
            return p
    raise KeyError(ref)


if __name__ == "__main__":
    print(len(PARTS), "parts,", len(nets()), "nets")
    for n in nets():
        users = ["%s.%s" % (p["ref"], k) for p in PARTS for k, v in p["pins"].items() if v == n]
        print("%-12s %s" % (n, " ".join(users)))
