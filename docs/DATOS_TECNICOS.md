# Datos técnicos del Hyundai Matrix (FC) usados en el mod

Todos los valores viven en `tools/matrixgen/spec.py`; esta página los resume con su
fuente. **[E]** = estimado (no publicado o sin fuente fiable), explicado en cada caso.

## Fuentes

| Clave | Fuente |
|---|---|
| [AD] | auto-data.net, fichas 13860 (1.5 CRDi 102 CV), 13861 (1.5 CRDi 82 CV), 13862 (1.6), 13864 (1.8): <https://www.auto-data.net/en/hyundai-matrix-1.5-16v-crdi-102hp-13860>, <https://www.auto-data.net/en/hyundai-matrix-1.5-crdi-82hp-13861> |
| [KM] | km77.com, Hyundai Matrix 2005 (GLS / GLS Full, todas las motorizaciones): <https://www.km77.com/coches/hyundai/matrix/2005/estandar/gls-full/datos> |
| [US] | ultimatespecs.com, Matrix 2006 y 2008: <https://www.ultimatespecs.com/car-specs/Hyundai/M14614/Matrix-2006>, <https://www.ultimatespecs.com/car-specs/Hyundai/M14609/Matrix-2008> |
| [MT] | Manual de taller Hyundai Matrix 2001-2010 (tablas 1.1, 1.2, 2.3, 2.8, 3.1, 3.2, 3.5, 3.7, 3.19, 4.1, 4.2, 5.1, 6.1): <https://www.hyundaibook.ru/en/other/Matrix_g/main/specs>, <https://www.hyundaibook.ru/en/other/Matrix_g/transmission/specs/tablica-3-5-tehnicheskie-harakteristiki-mehanicheskoy-korobki-peredach>, <https://www.hyundaibook.ru/en/other/Matrix_g/transmission/automatic> |
| [PH] | Medición sobre la foto lateral ortográfica de km77 (misma carrocería 2005-2008), corregida de perspectiva y escalada con la batalla. |
| [BNG] | Documentación oficial de BeamNG (formato JBeam, materiales v1.5, controladores): <https://documentation.beamng.com/modding/vehicle/> |

## Dimensiones y pesos

| Dato | Valor | Fuente |
|---|---|---|
| Longitud / anchura / altura | 4025 / 1740 / 1635 mm (1685 con barras) | [AD][KM][US] |
| Batalla / vías del. y tras. | 2600 / 1485 / 1485 mm | [AD][KM] |
| Voladizo delantero / trasero | 778 / 647 mm | [PH] |
| Diámetro de giro | 10,4 m | [KM] |
| Depósito | 55 L | [AD][KM] |
| Peso en orden de marcha | 1.5 CRDi 102 CV 1305 kg; 1.6 1248 kg (AT 1269); 1.8 1283 kg; 82 CV 1323 kg | [KM][US][AD] |
| Peso 1.8 automático | 1310 kg | [E] 1.8 manual + 27 kg de la F4A42 |
| Reparto en el eje delantero | 61,5 % diésel, 60 % gasolina | [E] típico de tracción delantera con motor transversal |
| MMA | 1840 kg | [AD] |
| Cx / área frontal | 0,33 / 2,32 m² | [E] valores habituales de monovolúmenes compactos de la época |

El 1.5 CRDi 110 CV (2008-2010) aparece con 1370 kg en [KM][US]; el mod usa la misma
estructura que el de 102 CV (1305 kg), porque esa cifra parece incluir conductor.

## Motores

| Motor | Cil. / cc | Diám. × carrera | Comp. | Potencia | Par | 0-100 / Vmáx | Fuente |
|---|---|---|---|---|---|---|---|
| D4FA 1.5 CRDi 16v VGT (2005-08) | 4 / 1493 | 75 × 84,5 mm | 17,8 | 102 CV (75 kW) a 4000 | 235 Nm 1900-2500 | 14,3 s / 164 km/h | [AD][KM][US] |
| D4FA 1.5 CRDi VGT (2008-10) | 4 / 1493 | 75 × 84,5 mm | 17,8 | 110 CV (81 kW) a 4000 | 235 Nm 1900-2750 | 13,9 s / 170 km/h | [KM][US] |
| D3EA 1.5 CRDi (2001-05) | 3 / 1493 | 83 × 92 mm | 17,7 | 82 CV (60 kW) a 4000 | 187 Nm 1900-2750 | 14,0 s / 157 km/h | [AD][MT] |
| G4ED 1.6 16v Alpha II | 4 / 1599 | 76,5 × 87 mm | 10,0 | 103 CV (76 kW) a 5800 | 141 Nm a 4500 | 12,7 s / 170 km/h | [AD][KM][MT] |
| G4GB 1.8 16v Beta II | 4 / 1795 | 82 × 85 mm | 10,0 | 122 CV (90 kW) a 6000 | 162 Nm a 4500 | 11,3 s / 184 km/h | [AD][KM][MT] |

- **Curvas de par** completas: [E], construidas para pasar por los puntos publicados
  (par máximo y su régimen, potencia máxima y su régimen) con la forma típica de cada
  tecnología. En los diésel, la parte atmosférica se obtiene dividiendo por la
  sobrealimentación (curva de presión del turbo VGT [E], ~1,15 bar de 2000 a 3500 rpm)
  y el turbo de BeamNG aporta el resto.
- Ralentí, aceite y refrigerante: [MT] (aceite 5,3 L D4FA, 4,8 L D3EA, 3,3 L G4ED,
  4,0 L G4GB). Consumo máximo de aceite admitido 1 L/1500 km (1 L/1000 km en uso
  severo) [MT 1.2], usado por el controlador de desgaste.
- Masas de motor: [E] (D4FA 145 kg con accesorios, D3EA 150, G4ED 100, G4GB 126),
  ajustadas para que cada versión dé su peso oficial.

## Transmisiones

| Caja | Relaciones 1ª-5ª | MA | Grupo | Fuente |
|---|---|---|---|---|
| M5CF2 manual (diésel) | 3,615 / 1,950 / 1,250 / 0,900 / 0,698 | 3,583 | 3,952 | [E] deducidas de los desarrollos de [KM] |
| M5BF2 manual (gasolina) | 3,615 / 2,053 / 1,393 / 1,061 / 0,837 | 3,250 | 4,059 | [MT 3.5]; grupo [E] |
| A4AF3 automática (1.6) | 2,846 / 1,581 / 1,000 / 0,685 | 2,176 | 4,381 | [MT 3.7] |
| F4A42 automática (1.8) | 2,842 / 1,529 / 1,000 / 0,712 | 2,480 | 4,345 | [MT 3.7] |

El manual da un grupo de 3,650 para la M5BF2 que **no cuadra** con los desarrollos
publicados por km77; con 4,059 (valor habitual de Hyundai) y el radio de rodadura de
los neumáticos (0,97 × radio estático) los desarrollos coinciden con km77 a ±0,1 km/h:

| Versión | Modelo (km/h a 1000 rpm, 1ª-5ª) | km77 |
|---|---|---|
| 1.5 CRDi 102 CV (195/55 R15) | 7,6 / 14,1 / 22,0 / 30,6 / 39,5 | 7,6 / 14,1 / 22,0 / 30,6 / 39,4 |
| 1.6 (195/55 R15) | 7,4 / 13,1 / 19,3 / 25,3 / 32,0 | 7,4 / 13,1 / 19,3 / 25,3 / 32,1 |
| 1.8 (205/55 R15) | 7,6 / 13,3 / 19,6 / 25,7 / 32,6 | 7,6 / 13,3 / 19,6 / 25,8 / 32,7 |

Embrague gasolina 215 × 145 mm [MT 3.1/3.2]; diésel 225 × 150 mm [E] (par 235 Nm).
Par máximo admisible de cada caja [E]: M5BF2 190 Nm, M5CF2 260 Nm, A4AF3 170 Nm,
F4A42 220 Nm (la caja se daña por encima, p. ej. con la reprogramación).

## Suspensión, dirección y frenos

| Dato | Valor | Fuente |
|---|---|---|
| Delantera | McPherson, muelle helicoidal, estabilizadora 22 mm | [MT 4.1]; Ø barra [E] |
| Trasera | Independiente *dual link* con brazo longitudinal, estabilizadora 16 mm | [MT 4.1]; Ø barra [E] |
| Carrera amortiguador del. / tras. | 165,1 / 203,7 mm | [MT 4.1] |
| Fuerza amortiguador del. a 0,3 m/s | extensión 1270 N, compresión 410 N | [MT 4.1] |
| Fuerza amortiguador tras. a 0,3 m/s | extensión 720 N, compresión 320 N | [MT 4.1] |
| Geometría delantera | convergencia 0, caída 0° ± 30', avance 2°47', KPI 12°12', radio de pivotamiento -1,4 mm | [MT 4.2] |
| Geometría trasera | convergencia +3', caída -1° | [MT 4.2] |
| Rigidez de muelles | [E] 26 kN/m delante (23,5 kN/m gasolina) y 26 kN/m detrás: frecuencia propia ~1,3 Hz delante y ~1,5 Hz detrás con la carga estática real | |
| Dirección | cremallera hidráulica, 144 mm de carrera, 3,15 vueltas, 40°01' rueda interior / 33°45' exterior | [MT 5.1] |
| Frenos delanteros | disco ventilado 257 × 24 mm, pinza flotante de 54 mm | [MT 6.1] |
| Frenos traseros | disco 258 × 10 mm (con ABS) o tambor 203 mm (sin ABS) | [MT 6.1] |
| Bomba de freno / servo | 22,22 mm / 5,5:1 sin ABS; 23,81 mm / 6:1 con ABS | [MT 6.1] |
| Neumáticos | 185/65 R14, 195/60 R15, 195/55 R15, 205/55 R15; 210-217 kPa | [MT 4.2][KM] |
| Llantas | 5,5Jx14 acero, 5,5Jx15 y 6Jx15 aleación, 4×114,3 | [MT][KM] |

Comprobación del modelo (`build.py` / `dynamics.py`, a partir de los nodos): eje de
dirección McPherson (rótula inferior → copela) con avance 2,8°, KPI 12,3° y radio de
pivotamiento +2 mm, frente a 2°47', 12°12' y -1,4 mm del manual [MT 4.2].

## Resistencia estructural (choques y suspensión)

| Dato | Valor del mod | Referencia |
|---|---|---|
| Energía de un choque frontal a 56 km/h | 159 kJ (1305 kg) | aplastamiento típico de un compacto de la época: 0,55-0,65 m, fuerza media ~250 kN [E] (ensayos NCAP a 56 km/h contra barrera rígida) |
| Aplastamiento de puerta | 11 / 28 kN a 15 / 30 cm, pico 125 kN | FMVSS 214 (ensayo estático, cilindro de 305 mm): mínimos 10 / 15,6 / 31 kN |
| Aplastamiento de techo | 4,7 veces el peso en 127 mm | FMVSS 216 anterior a 2009: mínimo 1,5 veces; coches de 2001-2006: ~2,5-4 [E] |
| Suspensión: carga en la rueda que dobla la primera pieza | 17-30 kN delante, 19-24 kN detrás | [E] diseño a abuso (bache, bordillo) de 3-5 g con margen; trapecios, bieletas y columnas se doblan en golpes de bordillo, como en el coche real |
| Refuerzos de rigidez de la carrocería | ceden con 4 kN | tutorial oficial de BeamNG: *rigidifier* con `beamDeform` 5000 [BNG] |

## Interior y cotas del habitáculo

Cuadro de instrumentos en posición **central** sobre el salpicadero (velocímetro,
cuentavueltas, combustible y temperatura) con los testigos tras el volante; palanca
de cambios alta en la consola central; banqueta trasera corredera y abatible 60/40.
Posiciones de volante, pedales, asientos y ojos del conductor: [E] coherentes con la
silueta medida [PH] (no hay planos de interior publicados).
