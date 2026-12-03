"""
Datos reales del Hyundai Matrix (FC) 2001-2010, con fuentes.

Este modulo es la UNICA fuente de verdad de cotas, masas y datos mecanicos.
Todo el JBeam y las mallas se generan a partir de aqui: si se corrige un dato,
se regenera el mod con `python tools/build.py` y el cambio se propaga.

Fuentes (ver docs/DATOS_TECNICOS.md para el detalle y la fecha de consulta):
  [AD]  auto-data.net  (fichas 13860, 13861, 13862, 13864, 13865, 24818)
  [KM]  km77.com       (Hyundai Matrix 2005, datos de cada version GLS / GLS Full)
  [US]  ultimatespecs.com (Matrix 2006 facelift)
  [MT]  Manual de taller Hyundai Matrix 2001-2010 (hyundaibook.ru), tablas
        1.1, 1.2, 2.3, 2.8, 3.1, 3.2, 3.5, 3.7, 3.19, 4.1, 4.2, 5.1, 6.1
  [PH]  Medicion sobre fotografia lateral ortografica (km77, Matrix 2009,
        misma carroceria que 2005-2008), corregida de perspectiva.

Sistema de coordenadas BeamNG: +X izquierda, +Y hacia atras, +Z arriba.
Origen: Y=0 eje delantero, X=0 plano de simetria, Z=0 suelo (altura estatica).
Unidades SI (m, kg, N, Nm, s).
"""

# ---------------------------------------------------------------------------
# Dimensiones generales
# ---------------------------------------------------------------------------
LENGTH = 4.025            # [AD][KM] longitud total
WIDTH = 1.740             # [AD][KM] anchura sin espejos
HEIGHT = 1.635            # [AD] altura sin barras de techo
HEIGHT_RAILS = 1.685      # [KM][US] altura con barras de techo (GLS)
WHEELBASE = 2.600         # [AD][KM]
TRACK_F = 1.485           # [AD][KM]
TRACK_R = 1.485           # [AD][KM]
OVERHANG_F = 0.778        # [PH] voladizo delantero medido (4025-2600 = 1425 total)
OVERHANG_R = LENGTH - WHEELBASE - OVERHANG_F   # 0.647 [PH]
Y_FRONT_TIP = -OVERHANG_F
Y_REAR_AXLE = WHEELBASE
Y_REAR_TIP = WHEELBASE + OVERHANG_R
TURNING_CIRCLE = 10.4     # [KM] diametro de giro entre bordillos (m)

# ---------------------------------------------------------------------------
# Pesos (orden de marcha, sin conductor, deposito ~90 %)
# ---------------------------------------------------------------------------
CURB_WEIGHT = {
    "d4fa_102": 1305,     # [KM] 1.5 CRDi 16v 102 CV GLS Full (2005-2008)
    "d4fa_110": 1370,     # [KM][US] 1.5 CRDi VGT 110 CV (2008-2010)
    "d3ea_82": 1323,      # [AD]/[KM] 1.5 CRDi 82 CV (2001-2005) (AD indica 1370 con conductor)
    "g4ed_103": 1248,     # [KM] 1.6 GLS Full manual
    "g4ed_103_at": 1269,  # [US] 1.6 GLS automatico
    "g4gb_122": 1283,     # [KM] 1.8 GLS Full manual
    "g4gb_122_at": 1310,  # estimado (+27 kg caja automatica F4A42)
}
GROSS_WEIGHT = 1840       # [AD] MMA
FRONT_AXLE_SHARE = {      # reparto estatico estimado (traccion delantera, motor transversal)
    "diesel": 0.615,
    "petrol": 0.600,
}

# ---------------------------------------------------------------------------
# Suspension  [MT tabla 4.1 / 4.2]
# ---------------------------------------------------------------------------
SUSP_F = {
    "type": "MacPherson, muelle helicoidal, barra estabilizadora",
    "stroke": 0.1651,              # carrera del vastago (m)
    "damp_rebound_N_at_0_3": 1270, # fuerza de extension a 0,3 m/s (+/-190)
    "damp_bump_N_at_0_3": 410,     # fuerza de compresion a 0,3 m/s (+/-90)
    "spring_free_length": {        # longitud libre del muelle (m)
        "g4ed_mt": 0.3344, "g4ed_at": 0.3401, "g4gb_mt": 0.3440, "g4gb_at": 0.3486,
    },
    "toe_deg": 0.0,                # -2'...+2'
    "camber_deg": 0.0,             # 0 +/- 30'
    "caster_deg": 2.0 + 47 / 60,   # 2 grados 47'
    "kpi_deg": 12.0 + 12 / 60,     # 12 grados 12'
    "scrub_radius": -0.0014,       # -1,4 mm (radio de pivotamiento negativo)
}
SUSP_R = {
    "type": "Independiente de doble brazo (dual link) con brazo longitudinal, muelle y barra",
    "stroke": 0.2037,
    "damp_rebound_N_at_0_3": 720,  # +/-110
    "damp_bump_N_at_0_3": 320,     # +70
    "toe_deg": 3 / 60,             # +3' (convergencia)
    "camber_deg": -1.0,            # -1 grado +/- 30'
}

# ---------------------------------------------------------------------------
# Direccion  [MT 5.1 y comprobaciones]
# ---------------------------------------------------------------------------
STEERING = {
    "type": "cremallera con asistencia hidraulica",
    "rack_travel": 0.144,          # 144 +1 mm
    "turns_lock_to_lock": 3.15,    # [MT] (3.19 segun [US])
    "inner_wheel_lock_deg": 40 + 1 / 60,
    "outer_wheel_lock_deg": 33 + 45 / 60,
    "free_play_max_mm": 30,        # holgura nominal 0-30 mm en el aro
}

# ---------------------------------------------------------------------------
# Frenos  [MT tabla 6.1]
# ---------------------------------------------------------------------------
BRAKES = {
    "master_cyl_diam": {"CBS": 0.02222, "ABS": 0.02381},
    "booster_ratio": {"CBS": 5.5, "ABS": 6.0},
    "rear_valve_knee_kPa": 2600, "rear_valve_ratio": 0.27,
    "front": {"type": "vented-disc", "diameter": 0.257, "thickness": 0.024,
              "pad_thickness": 0.011, "caliper_piston": 0.054},
    "rear_disc": {"type": "disc", "diameter": 0.258, "thickness": 0.010,
                  "pad_thickness": 0.009},
    "rear_drum": {"type": "drum", "diameter": 0.2032, "drum_thickness": 0.0094,
                  "lining_thickness": 0.00514},
    "parking": "palanca, cable en V a las zapatas/pastillas traseras",
}

# ---------------------------------------------------------------------------
# Ruedas y neumaticos  [MT 4.2][KM][AD]
# ---------------------------------------------------------------------------
TIRES = {
    "185/65R14": {"width": 0.185, "aspect": 0.65, "rim_in": 14},   # GL / 1.6 base
    "195/60R15": {"width": 0.195, "aspect": 0.60, "rim_in": 15},   # [MT] opcion
    "195/55R15": {"width": 0.195, "aspect": 0.55, "rim_in": 15},   # [KM] GLS / GLS Full
    "205/55R15": {"width": 0.205, "aspect": 0.55, "rim_in": 15},   # [KM] 1.8 GLS
}
RIMS = {"14x5.5": (14, 5.5), "15x5.5": (15, 5.5), "15x6": (15, 6.0)}
TIRE_PRESSURE_KPA = (210, 217)       # [MT] 30.5-31.5 psi
BOLT_PATTERN = "4x114.3"


def tire_radius(size):
    t = TIRES[size]
    return (t["rim_in"] * 0.0254) / 2 + t["width"] * t["aspect"]


# ---------------------------------------------------------------------------
# Motores
# ---------------------------------------------------------------------------
ENGINES = {
    # Motor principal: 1.5 CRDi 16v VGT (familia U)  [AD 13860][KM][US]
    "d4fa_102": {
        "name": "1.5 CRDi 16v VGT D4FA (102 CV)", "code": "D4FA", "fuel": "diesel",
        "years": (2005, 2008), "cylinders": 4, "layout": "I4",
        "displacement": 1.493, "bore": 0.075, "stroke": 0.0845, "compression": 17.8,
        "valvetrain": "DOHC 16v, cadena+correa", "injection": "common rail directo, turbo VGT + intercooler",
        "power_kw": 75, "power_rpm": 4000, "torque_nm": 235, "torque_rpm": (1900, 2500),
        "idle_rpm": 800, "max_rpm": 4750, "oil_l": 5.3, "coolant_l": 6.3,
        "block": "iron", "head": "aluminum",
        "perf": {"0-100": 14.3, "vmax_kmh": 164},
    },
    "d4fa_110": {
        "name": "1.5 CRDi VGT D4FA (110 CV)", "code": "D4FA", "fuel": "diesel",
        "years": (2008, 2010), "cylinders": 4, "layout": "I4",
        "displacement": 1.493, "bore": 0.075, "stroke": 0.0845, "compression": 17.8,
        "power_kw": 81, "power_rpm": 4000, "torque_nm": 235, "torque_rpm": (1900, 2750),
        "idle_rpm": 800, "max_rpm": 4800, "oil_l": 5.3, "coolant_l": 6.3,
        "block": "iron", "head": "aluminum",
        "perf": {"0-100": 13.9, "vmax_kmh": 170},
    },
    # 1.5 CRDi tricilindrico (primera serie)  [AD 13861][MT 1.1]
    "d3ea_82": {
        "name": "1.5 CRDi D3EA 3 cil. (82 CV)", "code": "D3EA", "fuel": "diesel",
        "years": (2001, 2005), "cylinders": 3, "layout": "I3",
        "displacement": 1.493, "bore": 0.083, "stroke": 0.092, "compression": 17.7,
        "power_kw": 60, "power_rpm": 4000, "torque_nm": 187, "torque_rpm": (1900, 2750),
        "idle_rpm": 800, "max_rpm": 4600, "oil_l": 4.8, "coolant_l": 6.3, "firing_order": "1-3-2",
        "block": "iron", "head": "aluminum",
        "perf": {"0-100": 14.0, "vmax_kmh": 157},
    },
    # 1.6 Alpha II  [AD 13862][KM][MT 2.3]
    "g4ed_103": {
        "name": "1.6 DOHC 16v G4ED Alpha II (103 CV)", "code": "G4ED", "fuel": "gasoline",
        "years": (2001, 2010), "cylinders": 4, "layout": "I4",
        "displacement": 1.599, "bore": 0.0765, "stroke": 0.087, "compression": 10.0,
        "power_kw": 76, "power_rpm": 5800, "torque_nm": 141, "torque_rpm": (4500, 4500),
        "idle_rpm": 750, "max_rpm": 6300, "oil_l": 3.3, "coolant_l": 6.2, "firing_order": "1-3-4-2",
        "block": "iron", "head": "aluminum",
        "perf": {"0-100": 12.7, "vmax_kmh": 170},
    },
    # 1.8 Beta II  [AD 13864][KM][MT 2.8]
    "g4gb_122": {
        "name": "1.8 DOHC 16v G4GB Beta II (122 CV)", "code": "G4GB", "fuel": "gasoline",
        "years": (2001, 2008), "cylinders": 4, "layout": "I4",
        "displacement": 1.795, "bore": 0.082, "stroke": 0.085, "compression": 10.0,
        "power_kw": 90, "power_rpm": 6000, "torque_nm": 162, "torque_rpm": (4500, 4500),
        "idle_rpm": 750, "max_rpm": 6500, "oil_l": 4.0, "coolant_l": 6.5, "firing_order": "1-3-4-2",
        "block": "iron", "head": "aluminum",
        "perf": {"0-100": 11.3, "vmax_kmh": 184},
    },
}
OIL_CONSUMPTION_MAX = {"normal_l_per_km": 1 / 1500, "severe_l_per_km": 1 / 1000}  # [MT 1.2]

# ---------------------------------------------------------------------------
# Transmisiones
# ---------------------------------------------------------------------------
# Desarrollos publicados por km77 (km/h a 1000 rpm) con 195/55 R15:
KM77_SPEED_PER_1000 = {
    "d4fa_102": [7.6, 14.1, 22.0, 30.6, 39.4],
    "g4ed_103": [7.4, 13.1, 19.3, 25.3, 32.1],
    "g4gb_122": [7.6, 13.3, 19.6, 25.8, 32.7],
}

GEARBOXES = {
    # Caja manual de gasolina [MT 3.5] (el grupo 3.650 del manual no cuadra con los
    # desarrollos de km77: con 195/55R15 el grupo real resulta 4.059, valor habitual Hyundai)
    "m5bf2": {
        "name": "Manual 5V M5BF2 (gasolina)", "type": "manual",
        "ratios": [3.615, 2.053, 1.393, 1.061, 0.837], "reverse": 3.250,
        "final_drive": 4.059, "oil_l": 2.15, "max_input_torque": 190,
    },
    # Caja manual diesel M5CF2 (familia U-CRDi). Relaciones deducidas de los
    # desarrollos km77 del 1.5 CRDi 102 CV y de la 1a comun 3.615 (error < 1 %).
    "m5cf2": {
        "name": "Manual 5V M5CF2 (diesel CRDi)", "type": "manual",
        "ratios": [3.615, 1.950, 1.250, 0.900, 0.698], "reverse": 3.583,
        "final_drive": 3.952, "oil_l": 2.15, "max_input_torque": 260,
    },
    # Automatica 4V A4AF3 para el 1.6  [MT 3.7]
    "a4af3": {
        "name": "Automatica 4V A4AF3 (1.6)", "type": "automatic",
        "ratios": [2.846, 1.581, 1.000, 0.685], "reverse": 2.176,
        "final_drive": 4.381, "oil_l": 6.1, "max_input_torque": 170,
    },
    # Automatica 4V F4A42 (Mitsubishi) para el 1.8  [MT 3.7] (relaciones F4A42 estandar)
    "f4a42": {
        "name": "Automatica 4V F4A42 (1.8)", "type": "automatic",
        "ratios": [2.842, 1.529, 1.000, 0.712], "reverse": 2.480,
        "final_drive": 4.345, "oil_l": 6.7, "max_input_torque": 220,
    },
}
CLUTCH = {
    "petrol": {"diameter_out": 0.215, "diameter_in": 0.145, "disc_thickness": 0.0085},  # [MT 3.1/3.2]
    "diesel": {"diameter_out": 0.225, "diameter_in": 0.150, "disc_thickness": 0.0085},  # estimado (par 235 Nm)
    "pedal_free_travel_mm": (6, 13),
}
FUEL_TANK_L = 55          # [AD][KM]

# ---------------------------------------------------------------------------
# Aerodinamica (estimada; no publicada)
# ---------------------------------------------------------------------------
CD = 0.33
FRONTAL_AREA = 2.32
