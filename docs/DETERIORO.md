# Estado del vehículo y deterioro

El Matrix puede aparecer **nuevo o con cualquier historial** y seguir desgastándose
mientras se conduce. El sistema tiene tres capas:

1. **Variables de configuración** (menú *Tuning → Estado del vehículo* y
   *Neumáticos*), guardadas en cada `.pc`.
2. **Expresiones JBeam** que convierten esas variables en una *salud* `h` ∈ [0,02, 1]
   (1 = nuevo) por componente y la aplican a los parámetros físicos al cargar el coche.
3. **Controlador Lua** `matrixCondition` que continúa el desgaste en tiempo real,
   gestiona el aceite, los testigos y las averías, y publica todo para la app de UI.

## 1. Variables

| Variable | Rango (defecto) | Significado |
|---|---|---|
| `$cond_km` | 0-600.000 km (0) | Kilometraje total |
| `$cond_age` | 0-40 años (0) | Antigüedad: gomas, juntas, batería, óxido |
| `$cond_maint` | 0-100 % (85) | 0 = nunca revisado, 50 = irregular, 100 = revisiones oficiales |
| `$cond_climate` | 0-100 % (30) | 0 = clima seco; 100 = costa o carreteras con sal |
| `$cond_city` | 0-100 % (50) | Proporción de trayectos cortos/urbanos |
| `$adj_<componente>` | -100…+100 % (0) | Ajuste manual: +100 = pieza recién sustituida, -100 = destrozada |
| `$cond_failures` | 0/1 (1) | Averías aleatorias según el estado |
| `$cond_progressive` | 0/1 (1) | Desgaste mientras se conduce |
| `$cond_wearrate` | 0-200 × (1) | Acelerador del desgaste progresivo (1 = real) |
| `$tirepressure_F/R` | 10-50 psi (30,5) | Presión en frío |
| `$tiretread_F/R` | 0,5 mm-nuevo | Profundidad del dibujo (nuevo 7,5-9 mm según tipo) |
| `$tireage_F/R` | 0-20 años (0) | Antigüedad del neumático (endurecimiento / cristalizado) |

## 2. Salud de cada componente

Con `M` = mantenimiento (0-1), `C` = clima, `U` = uso urbano, `A` = años y
`km_ef = km × (1,35 − 0,7·M)` (el mal mantenimiento envejece más rápido):

| Componente | Expresión base (antes del ajuste y del límite [0,02, 1]) |
|---|---|
| Motor | `1 − km_ef/420.000 − 0,004·A` |
| Turbo VGT | `1 − km_ef·(0,8+0,4·U)/280.000 − 0,004·A` |
| Inyección common rail | `1 − km_ef·(0,9+0,2·U)/260.000 − 0,003·A` |
| Embrague | `1 − km·(0,7+0,8·U)/190.000` |
| Caja de cambios | `1 − km_ef/360.000 − 0,003·A` |
| Refrigeración | `1 − km_ef/320.000 − 0,012·A` |
| Soportes de motor | `1 − km/320.000 − 0,018·A` |
| Amortiguadores | `1 − km·(1+0,3·(1−M))/160.000 − 0,010·A` |
| Muelles | `1 − km/520.000 − A·(0,006+0,006·C)` |
| Silentblocks y rótulas | `1 − km/260.000 − 0,014·A` |
| Dirección | `1 − km_ef/320.000 − 0,005·A` |
| Frenos | `1 − (1−M)·min(1, km/60.000)·0,85 − 0,004·A` (sin mantenimiento las pastillas no se cambian) |
| Escape | `1 − A·(0,025+0,03·C) − km/600.000` |
| Batería | `1 − ((A mod 6)/7)·(1,25 − 0,6·M)` (se renueva cada ~6 años) |
| Óxido estructural | `clamp((A−6)·0,03·(0,4+1,2·C) − 0,15·M, 0, 0,8)` |

## 3. Efectos físicos al cargar el coche (JBeam)

| Salud | Efectos |
|---|---|
| Motor | Par (−16 % al límite), fricción estática y dinámica (+35 %/+30 %), rendimiento de combustión, ralentí irregular, humo, umbrales de daño de junta de culata, segmentos y bielas, par máximo admisible |
| Inyección (diésel) | Par (−6 %), ralentí irregular, humo |
| Turbo | Presión de soplado (wastegate −20 %), potencia de escape disponible, fricción y silbido, temperatura de daño |
| Refrigeración | Eficacia del radiador (hasta −55 %), temperatura del termostato y del electroventilador, umbral de daño térmico del bloque |
| Embrague / caja | Temperaturas admisibles del embrague, holgura del pedal, fricción de la caja y del diferencial, umbral de daño de los piñones |
| Soportes de motor | Rigidez y amortiguación de los soportes (el motor se mueve y golpea) |
| Amortiguadores | Amortiguación en compresión (hasta −65 %) y, sobre todo, en extensión (hasta −85 %): el coche rebota y flota |
| Muelles | Rigidez y hundimiento (altura de marcha hasta −16 mm) |
| Silentblocks | Rigidez (hasta −65 %) y amortiguación de los anclajes de brazos y subchasis, y de los apoyos de las estabilizadoras (−30 %): holguras y convergencia que varía al frenar y acelerar |
| Dirección | Rigidez de la cremallera (holgura en el volante) |
| Frenos | Par de frenada (−28 % al límite), chirridos y cristalizado de pastillas |
| Escape | Silenciado y ganancia de sonido (escape ruidoso), resistencia de los soportes |
| Batería | Velocidad del motor de arranque |
| Óxido | Bajos, estribos y largueros traseros: −15 % rigidez y −50 % de resistencia a la deformación por unidad de óxido (un coche viejo de costa se arruga más en un choque) |
| Neumáticos | Dibujo: agarre en mojado/tierra/nieve (`treadCoef`, hasta −70 %) y rigidez de la banda (en seco un neumático gastado agarra un pelo más); antigüedad (desde los 4 años, máximo a los 16): hasta −25 % de agarre estático, −30 % deslizante, menos agarre sin carga y goma más dura; presión: rigidez de flanco y huella |

## 4. Desgaste en tiempo real (controlador Lua)

`mod/lua/vehicle/controller/matrixCondition.lua` (controlador auxiliar, todo acceso a
funciones del juego protegido con `pcall`/comprobaciones de tipo):

- **Cuentakilómetros**: km iniciales + km recorridos (`electrics.values.matrix_km`).
- **Motor**: desgaste según régimen (por encima del 85 % del corte), carga con el
  motor frío, sobretemperatura y falta de aceite.
- **Embrague**: energía disipada al patinar (vida útil ≈ 1,2 GJ); reduce la capacidad
  de par cuando se gasta durante la sesión.
- **Frenos**: energía cinética disipada (vida de pastillas ≈ 6 GJ).
- **Resto** (turbo, inyectores, caja, amortiguadores, silentblocks, muelles,
  dirección, refrigeración, soportes): proporcional a los km recorridos con las mismas
  vidas útiles que las expresiones JBeam.
- **Aceite**: nivel inicial según el mantenimiento (62-100 %); consumo de 0,05 L/1000 km
  (nuevo) a ~0,9 L/1000 km (motor destrozado), más con carga. Testigo por debajo del
  55 %; sin aceite el motor pierde par y, con las averías activadas, **se gripa**.
- **Testigos**: calentadores (diésel, más tiempo con el motor frío y la batería
  débil), aceite y avería del motor (`matrix_glowplug`, `matrix_oilwarn`, `matrix_cel`).
- **Averías aleatorias** (si `$cond_failures` = 1): turbo roto (−45 % de par),
  inyector atascado (−18 %), fuga de refrigerante, sincronizador de 2ª gastado y
  embrague patinando; la probabilidad crece con la potencia 4-5 del desgaste.

Los efectos del desgaste en tiempo real sobre **par del motor y embrague** son
inmediatos. El resto de componentes acumulan su desgaste en el controlador (se ve en
la app y en `getState()`), pero sus parámetros físicos se fijan al cargar el coche:
para notar unos amortiguadores más gastados tras muchos km hay que subir `$cond_km`
en *Tuning* (o usar `$cond_wearrate` y volver a cargar).

La tecla de reparación (R) arregla los daños de choque pero **conserva el desgaste**.

### API de consola (vehículo activo)

```lua
controller.getControllerSafe("matrixCondition").getState()   -- km, aceite, salud y averías
controller.getControllerSafe("matrixCondition").addOil(2)    -- rellenar 2 L (sin argumento: lleno)
controller.getControllerSafe("matrixCondition").repairAll()  -- taller: todo nuevo
```

## 5. App de UI

*Hyundai Matrix – Estado* (`ui/modules/apps/HyundaiMatrixCondition`): kilometraje,
km del viaje, antigüedad, nivel de aceite, óxido, barra de salud de los 15
componentes (verde → rojo) y lista de averías activas.

## 6. Escenarios de ejemplo

| Configuración | Variables |
|---|---|
| `15crdi_gls_used` | 210.000 km, 18 años, mantenimiento 55 %, clima 30 %, uso urbano 55 %, neumáticos de 6 años con 4,5-5 mm |
| `15crdi_gls_beater` | 340.000 km, 20 años, mantenimiento 20 %, clima 65 %, embrague −15 %, neumáticos de 12 años con 2,2-2,6 mm a 27 psi |

Cualquier otra combinación se crea en *Tuning* y se guarda como configuración propia.
