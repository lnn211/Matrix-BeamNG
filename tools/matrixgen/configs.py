"""
Configuraciones (.pc), fichas info_*.json y ficha del modelo (info.json).

Cada configuracion reproduce una version comercializada en Espana (o un escenario
de uso: coche usado tipico, coche muy castigado, invierno...).
"""
import json
import os
from . import spec

MODEL = "hyundai_matrix"

PAINTS = {
    "Plata Brillante": ([0.62, 0.63, 0.64, 1.2], 0.85, 0.35),
    "Blanco Noble": ([0.86, 0.86, 0.85, 1.2], 0.0, 0.55),
    "Negro Ebano": ([0.02, 0.02, 0.022, 1.2], 0.6, 0.35),
    "Gris Oscuro Metalizado": ([0.18, 0.19, 0.20, 1.2], 0.85, 0.35),
    "Verde Salvia Metalizado": ([0.40, 0.46, 0.40, 1.2], 0.8, 0.35),
    "Azul Oceano Metalizado": ([0.06, 0.13, 0.30, 1.2], 0.85, 0.35),
    "Rojo Electrico": ([0.55, 0.04, 0.04, 1.2], 0.0, 0.5),
    "Azul Hielo Metalizado": ([0.46, 0.56, 0.66, 1.2], 0.85, 0.35),
}

# ------------------------------------------------------------------ piezas por acabado
GLS = {}
GL = {
    "matrix_wheel_F": "matrix_wheel_14_steel_F", "matrix_wheel_R": "matrix_wheel_14_steel_R",
    "matrix_tire_F_14": "matrix_tire_F_185_65_14_oem", "matrix_tire_R_14": "matrix_tire_R_185_65_14_oem",
    "matrix_interior": "matrix_interior_gl", "matrix_roofrails": "", "matrix_foglight": "",
}
PETROL_16 = {"matrix_engine": "matrix_engine_g4ed_103", "matrix_spring_F": "matrix_spring_F_petrol",
             "matrix_brake_R": "matrix_brake_R_drum"}
PETROL_18 = {"matrix_engine": "matrix_engine_g4gb_122", "matrix_spring_F": "matrix_spring_F_petrol",
             "matrix_brake_R": "matrix_brake_R_drum",
             "matrix_wheel_F": "matrix_wheel_15_alloy6_F", "matrix_wheel_R": "matrix_wheel_15_alloy6_R",
             "matrix_tire_F_15": "matrix_tire_F_205_55_15_oem", "matrix_tire_R_15": "matrix_tire_R_205_55_15_oem"}


def cond_vars(km, age, maint, climate=30, city=50, **adj):
    v = {"$cond_km": km, "$cond_age": age, "$cond_maint": maint, "$cond_climate": climate, "$cond_city": city}
    for k, val in adj.items():
        v["$adj_" + k] = val
    return v


def tire_vars(tread_f, tread_r, age, psi=30.5):
    return {"$tiretread_F": tread_f, "$tiretread_R": tread_r, "$tireage_F": age, "$tireage_R": age,
            "$tirepressure_F": psi, "$tirepressure_R": psi}


CONFIGS = [
    # nombre, titulo, descripcion, piezas, vars, info extra
    ("15crdi_gls_full", "1.5 CRDi 16v GLS Full (2006)",
     "Version principal: 1.5 CRDi VGT D4FA de 102 CV y 235 Nm, caja manual de 5 velocidades M5CF2, llantas de "
     "aleacion de 15\", ABS con discos traseros, barras de techo y antinieblas. Estado: nuevo, recien salido del concesionario.",
     {}, {}, dict(value=15960, years=(2005, 2008), ctype="Factory")),
    ("15crdi_gl", "1.5 CRDi 16v GL (2006)",
     "Acabado de acceso: llantas de acero de 14\" con tapacubos y neumaticos 185/65 R14, interior GL, sin barras de techo ni antinieblas.",
     GL, {}, dict(value=14200, years=(2005, 2008), ctype="Factory")),
    ("15crdi_gls_used", "1.5 CRDi GLS - usado (210.000 km, 18 anos)",
     "Coche de segunda mano tipico: 210.000 km, 18 anos y un mantenimiento irregular. Amortiguadores cansados, "
     "silentblocks blandos, embrague a mitad de vida, neumaticos economicos con 4,5 mm de dibujo y 6 anos.",
     {"matrix_tire_F_15": "matrix_tire_F_195_55_15_budget", "matrix_tire_R_15": "matrix_tire_R_195_55_15_budget"},
     dict(cond_vars(210000, 18, 55, 30, 55), **tire_vars(4.5, 5.0, 6)), dict(value=2300, years=(2005, 2008), ctype="Custom")),
    ("15crdi_gls_beater", "1.5 CRDi GLS - muy castigado (340.000 km, 20 anos)",
     "Coche al limite: 340.000 km, 20 anos, casi sin mantenimiento y en zona costera. Humea, el turbo silba, el embrague "
     "patina con facilidad, el escape esta roto, el filtro de aire colmatado y los neumaticos cristalizados (12 anos, 2,2 mm).",
     {"matrix_intake_diesel": "matrix_intake_diesel_clogged", "matrix_exhaust": "matrix_exhaust_broken",
      "matrix_tire_F_15": "matrix_tire_F_195_55_15_oem", "matrix_tire_R_15": "matrix_tire_R_195_55_15_oem"},
     dict(cond_vars(340000, 20, 20, 65, 60, clutch=-15), **tire_vars(2.2, 2.6, 12, 27)), dict(value=600, years=(2005, 2008), ctype="Custom")),
    ("15crdi_gls_winter", "1.5 CRDi GLS - invierno (neumaticos de nieve)",
     "Version GLS con neumaticos de invierno 195/55 R15 (laminillas, 3PMSF) a estrenar.",
     {"matrix_tire_F_15": "matrix_tire_F_195_55_15_winter", "matrix_tire_R_15": "matrix_tire_R_195_55_15_winter"},
     {}, dict(value=16400, years=(2005, 2008), ctype="Custom")),
    ("15crdi_gls_stage1", "1.5 CRDi GLS - reprogramado Stage 1",
     "Reprogramacion de centralita (+20 % de par), filtro deportivo, muelles y amortiguadores deportivos y neumaticos premium.",
     {"matrix_ecu_d4fa_102": "matrix_ecu_d4fa_102_stage1", "matrix_intake_diesel": "matrix_intake_diesel_sport",
      "matrix_spring_F": "matrix_spring_F_sport", "matrix_spring_R": "matrix_spring_R_sport",
      "matrix_shock_F": "matrix_shock_F_sport", "matrix_shock_R": "matrix_shock_R_sport",
      "matrix_swaybar_F": "matrix_swaybar_F_sport", "matrix_brake_F": "matrix_brake_F_sport",
      "matrix_tire_F_15": "matrix_tire_F_195_55_15_premium", "matrix_tire_R_15": "matrix_tire_R_195_55_15_premium"},
     {}, dict(value=18500, years=(2005, 2008), ctype="Custom")),
    ("15crdi_82_gl", "1.5 CRDi 82 CV GL (2003, 3 cilindros)",
     "Primera serie: 1.5 CRDi D3EA de 3 cilindros, 82 CV y 187 Nm, frenos traseros de tambor, sin ABS, acabado GL.",
     dict(GL, **{"matrix_engine": "matrix_engine_d3ea_82", "matrix_ABS": "matrix_ABS_none", "matrix_brake_R": "matrix_brake_R_drum"}),
     {}, dict(value=13200, years=(2001, 2005), ctype="Factory")),
    ("15crdi_110_gls", "1.5 CRDi VGT 110 CV GLS (2009)",
     "Ultima evolucion del D4FA: 110 CV y 235 Nm entre 1.900 y 2.750 rpm.",
     {"matrix_engine": "matrix_engine_d4fa_110"}, {}, dict(value=16900, years=(2008, 2010), ctype="Factory")),
    ("16_gls", "1.6 16v GLS (103 CV)",
     "Gasolina 1.6 DOHC G4ED Alpha II (103 CV, 141 Nm), caja manual M5BF2 y frenos traseros de tambor.",
     PETROL_16, {}, dict(value=13500, years=(2001, 2010), ctype="Factory")),
    ("16_gls_at", "1.6 16v GLS Automatico (103 CV)",
     "1.6 G4ED con cambio automatico de 4 velocidades A4AF3 y convertidor de par con embrague de bloqueo.",
     dict(PETROL_16, **{"matrix_transmission_g4ed": "matrix_transmission_a4af3"}), {}, dict(value=14800, years=(2001, 2010), ctype="Factory")),
    ("18_gls", "1.8 16v GLS (122 CV)",
     "Gasolina 1.8 DOHC G4GB Beta II (122 CV, 162 Nm), llantas 6Jx15 y neumaticos 205/55 R15.",
     PETROL_18, {}, dict(value=15000, years=(2001, 2008), ctype="Factory")),
    ("18_gls_at", "1.8 16v GLS Automatico (122 CV)",
     "1.8 G4GB con automatico de 4 velocidades F4A42 (origen Mitsubishi).",
     dict(PETROL_18, **{"matrix_transmission_g4gb": "matrix_transmission_f4a42"}), {}, dict(value=16200, years=(2001, 2008), ctype="Factory")),
]

ENGINE_OF = {
    "matrix_engine_d4fa_102": "d4fa_102", "matrix_engine_d4fa_110": "d4fa_110", "matrix_engine_d3ea_82": "d3ea_82",
    "matrix_engine_g4ed_103": "g4ed_103", "matrix_engine_g4gb_122": "g4gb_122",
}


def write_all(vdir, stats_by_config=None):
    stats_by_config = stats_by_config or {}
    info = {
        "Name": "Matrix", "Brand": "Hyundai", "Author": "Matrix-BeamNG", "Country": "Corea del Sur",
        "Type": "Car", "Body Style": "Minivan", "Derby Class": "Compact Car", "default_pc": CONFIGS[0][0],
        "defaultPaintName1": "Plata Brillante", "defaultPaintName2": "Plata Brillante", "defaultPaintName3": "Plata Brillante",
        "Years": {"min": 2001, "max": 2010},
        "paints": {n: {"baseColor": c, "clearcoat": 1, "clearcoatRoughness": 0.08, "metallic": m, "roughness": r}
                   for n, (c, m, r) in PAINTS.items()},
    }
    with open(os.path.join(vdir, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    for name, title, desc, parts, vars_, extra in CONFIGS:
        pc = {"format": 2, "model": MODEL, "mainPartName": "hyundai_matrix_body", "parts": dict(parts), "vars": dict(vars_)}
        with open(os.path.join(vdir, name + ".pc"), "w", encoding="utf-8") as f:
            json.dump(pc, f, indent=2, ensure_ascii=False)
        ekey = ENGINE_OF[parts.get("matrix_engine", "matrix_engine_d4fa_102")]
        e = spec.ENGINES[ekey]
        auto = any("a4af3" in v or "f4a42" in v for v in parts.values())
        st = stats_by_config.get(name, {})
        inf = {
            "Configuration": title, "Description": desc, "Config Type": extra["ctype"], "Value": extra["value"],
            "Years": {"min": extra["years"][0], "max": extra["years"][1]},
            "Drivetrain": "FWD", "Propulsion": "ICE", "Fuel Type": "Diesel" if e["fuel"] == "diesel" else "Gasoline",
            "Induction Type": "Turbo" if e["fuel"] == "diesel" else "NA",
            "Transmission": "Automatic" if auto else "Manual",
            "Power": round(e["power_kw"] * 1.3596), "PowerPeakRPM": str(e["power_rpm"]),
            "Torque": e["torque_nm"], "TorquePeakRPM": "%d - %d" % e["torque_rpm"],
            "Weight": round(st.get("mass_total", spec.CURB_WEIGHT.get(ekey, 1300))),
            "0-100 km/h": e["perf"]["0-100"] + (1.5 if auto else 0.0), "Top Speed": round(e["perf"]["vmax_kmh"] / 3.6, 2),
            "Population": 10 if extra["ctype"] == "Factory" else 3,
            "defaultPaintName1": "Plata Brillante" if "used" not in name and "beater" not in name else "Verde Salvia Metalizado",
        }
        inf["Weight/Power"] = round(inf["Weight"] / inf["Power"], 2)
        with open(os.path.join(vdir, "info_%s.json" % name), "w", encoding="utf-8") as f:
            json.dump(inf, f, indent=2, ensure_ascii=False)
    return [c[0] for c in CONFIGS]
