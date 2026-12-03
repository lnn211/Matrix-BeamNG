"""
Modelo de estado / desgaste ("Condicion") del Matrix.

Entradas (menu Tuning > "Estado del vehiculo"):
  $cond_km      kilometraje total (km)
  $cond_age     antiguedad (anos)
  $cond_maint   calidad de mantenimiento (0 abandonado .. 100 impecable)
  $cond_climate dureza del clima (sal, humedad) -> corrosion
  $cond_city    porcentaje de uso urbano / trayectos cortos
  $adj_<comp>   ajuste manual por componente (-100..+100 %, 0 = automatico)
                +100 equivale a pieza nueva (recien sustituida).

Para cada componente se calcula una "salud" h in [0,1] (1 = nuevo) con una
expresion JBeam (clamp, min, max son funciones validas en JBeam, ver
documentacion "JBeam Syntax > Functions"). La MISMA expresion se pasa al
controlador Lua, que aplica los efectos dinamicos (desgaste progresivo, consumo
de aceite, humo, fallos aleatorios opcionales).
"""

KM = "$cond_km"
AGE = "$cond_age"
M = "($cond_maint/100)"
CLIM = "($cond_climate/100)"
CITY = "($cond_city/100)"
KMEFF = "($cond_km*(1.35-0.7*%s))" % M

# expresion base (sin clamp ni ajuste) de cada componente
_BASE = {
    "engine":   "1 - %s/420000 - %s*0.004" % (KMEFF, AGE),
    "turbo":    "1 - %s*(0.8+0.4*%s)/280000 - %s*0.004" % (KMEFF, CITY, AGE),
    "inject":   "1 - %s*(0.9+0.2*%s)/260000 - %s*0.003" % (KMEFF, CITY, AGE),
    "clutch":   "1 - %s*(0.7+0.8*%s)/190000" % (KM, CITY),
    "gearbox":  "1 - %s/360000 - %s*0.003" % (KMEFF, AGE),
    "cooling":  "1 - %s/320000 - %s*0.012" % (KMEFF, AGE),
    "mounts":   "1 - %s/320000 - %s*0.018" % (KM, AGE),
    "shock":    "1 - %s*(1+0.3*(1-%s))/160000 - %s*0.010" % (KM, M, AGE),
    "spring":   "1 - %s/520000 - %s*(0.006+0.006*%s)" % (KM, AGE, CLIM),
    "bushing":  "1 - %s/260000 - %s*0.014" % (KM, AGE),
    "steering": "1 - %s/320000 - %s*0.005" % (KMEFF, AGE),
    "brakes":   "1 - (1-%s)*min(1, %s/60000)*0.85 - %s*0.004" % (M, KM, AGE),
    "exhaust":  "1 - %s*(0.025+0.03*%s) - %s/600000" % (AGE, CLIM, KM),
    "battery":  "1 - ((%s %% 6)/7)*(1.25-0.6*%s)" % (AGE, M),
}

# ajuste manual asociado
_ADJ = {
    "engine": "$adj_engine", "turbo": "$adj_turbo", "inject": "$adj_inject", "clutch": "$adj_clutch",
    "gearbox": "$adj_gearbox", "cooling": "$adj_cooling", "mounts": "$adj_mounts",
    "shock_F": "$adj_shock_F", "shock_R": "$adj_shock_R", "spring": "$adj_spring",
    "bushing": "$adj_bushing", "steering": "$adj_steering", "brakes": "$adj_brakes",
    "exhaust": "$adj_exhaust", "battery": "$adj_battery",
}

COMPONENTS = {
    "engine": ("Motor (compresion, segmentos, cojinetes)", "engine"),
    "turbo": ("Turbo / geometria variable (VGT)", "turbo"),
    "inject": ("Inyectores y bomba (common rail)", "inject"),
    "clutch": ("Embrague (disco, prensa, volante bimasa)", "clutch"),
    "gearbox": ("Caja de cambios (sincronizadores, rodamientos)", "gearbox"),
    "cooling": ("Refrigeracion (radiador, bomba, termostato)", "cooling"),
    "mounts": ("Soportes de motor y caja", "mounts"),
    "shock_F": ("Amortiguadores delanteros", "shock"),
    "shock_R": ("Amortiguadores traseros", "shock"),
    "spring": ("Muelles (fatiga / hundimiento)", "spring"),
    "bushing": ("Silentblocks y rotulas de suspension", "bushing"),
    "steering": ("Direccion (cremallera, rotulas, holguras)", "steering"),
    "brakes": ("Frenos (pastillas, discos, liquido)", "brakes"),
    "exhaust": ("Escape (corrosion, fugas)", "exhaust"),
    "battery": ("Bateria y arranque", "battery"),
}


def h(comp):
    """Expresion JBeam (sin '$=') de la salud de un componente, en [0.02, 1]."""
    base = _BASE[COMPONENTS[comp][1]]
    return "clamp(%s + %s/100, 0.02, 1)" % (base, _ADJ[comp])


def expr(body):
    """Devuelve la cadena JBeam de una expresion."""
    return "$=" + body


def lerp_h(comp, worn, new):
    """Valor que pasa de `worn` (h=0) a `new` (h=1)."""
    return "(%s + (%s)*(%s))" % (_n(worn), _n(new - worn), h(comp))


def _n(v):
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def rust():
    """Factor de oxidacion estructural 0..0.8 (0 = sin oxido)."""
    return "clamp((%s - 6)*0.03*(0.4 + 1.2*%s) - 0.15*%s, 0, 0.8)" % (AGE, CLIM, M)


def variables_rows():
    rows = [
        ["$cond_km", "range", "km", "Estado del vehiculo", 0, 0, 600000, "Kilometraje total",
         "Kilometros recorridos por el coche. Determina el desgaste de todas las piezas.", {"stepDis": 1000}],
        ["$cond_age", "range", "anos", "Estado del vehiculo", 0, 0, 40, "Antiguedad",
         "Anos de uso: envejecimiento de gomas, juntas, bateria, oxido...", {"stepDis": 0.5}],
        ["$cond_maint", "range", "%", "Estado del vehiculo", 85, 0, 100, "Calidad de mantenimiento",
         "0 = nunca revisado; 50 = mantenimiento irregular; 100 = revisiones oficiales a tiempo.", {"stepDis": 1}],
        ["$cond_climate", "range", "%", "Estado del vehiculo", 30, 0, 100, "Clima / corrosion",
         "0 = clima seco; 100 = costa o carreteras con sal (oxida bajos, escape y muelles).", {"stepDis": 1}],
        ["$cond_city", "range", "%", "Estado del vehiculo", 50, 0, 100, "Uso urbano",
         "Porcentaje de trayectos cortos/urbanos (castiga embrague, frenos, turbo y EGR).", {"stepDis": 1}],
    ]
    for comp, (title, _) in COMPONENTS.items():
        rows.append([_ADJ[comp], "range", "%", "Estado del vehiculo", 0, -100, 100, "Ajuste: " + title,
                     "Corrige el estado calculado. +100 = pieza nueva; -100 = destrozada; 0 = segun km/anos.",
                     {"stepDis": 5, "subCategory": "Ajustes por componente"}])
    rows.append(["$cond_failures", "range", "", "Estado del vehiculo", 1, 0, 1, "Averias aleatorias",
                 "1 = activadas (probabilidad segun el estado de cada pieza); 0 = desactivadas.",
                 {"stepDis": 1, "subCategory": "Simulacion"}])
    rows.append(["$cond_progressive", "range", "", "Estado del vehiculo", 1, 0, 1, "Desgaste progresivo",
                 "1 = las piezas se siguen desgastando mientras conduces (embrague, frenos, neumaticos...).",
                 {"stepDis": 1, "subCategory": "Simulacion"}])
    rows.append(["$cond_wearrate", "range", "x", "Estado del vehiculo", 1, 0, 200, "Acelerador de desgaste",
                 "Multiplica el desgaste progresivo (1 = real; 100 = un viaje corto equivale a miles de km).",
                 {"stepDis": 1, "subCategory": "Simulacion"}])
    return rows


def controller_params():
    """Parametros que recibe el controlador Lua (valores ya evaluados por JBeam)."""
    p = {"name": "matrixCondition", "km": "$cond_km", "age": "$cond_age", "maint": "$cond_maint",
         "climate": "$cond_climate", "city": "$cond_city", "failures": "$cond_failures",
         "progressive": "$cond_progressive", "wearRate": "$cond_wearrate", "rust": expr(rust())}
    for comp in COMPONENTS:
        p["h_" + comp] = expr(h(comp))
    return p
