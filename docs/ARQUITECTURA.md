# Arquitectura del mod

## 1. Generador en lugar de JBeam escrito a mano

Todo lo que hay en `mod/vehicles/hyundai_matrix/` se **genera**: no se edita a mano.
El flujo es:

```
spec.py (datos reales) ──► módulos de piezas ──► .jbeam + .pc + info*.json
                    └────► módulos de mallas ──► .dae + main.materials.json + miniaturas
                                        └──────► validate.py (ensambla y comprueba cada .pc)
```

| Módulo (`tools/matrixgen/`) | Contenido |
|---|---|
| `spec.py` | Única fuente de verdad: cotas, masas, motores, cajas, suspensión, frenos, neumáticos (con fuentes). |
| `geometry.py` | Superficie paramétrica de la carrocería (21 secciones medidas sobre fotos, 9 puntos de control por sección). |
| `builder.py` | Tablas de nodos/vigas/triángulos con modificadores de ámbito que se restablecen siempre al cerrar la tabla. |
| `jbeamio.py` | Escritura y lectura (parser tolerante como el de BeamNG) de JBeam. |
| `body.py` | Monocasco: suelo, estribos, pilares, pasos de rueda, techo, torpedo, largueros, torretas, frente y trasera. |
| `closures.py` | Puertas, capó, portón y aletas con bisagras/cierres rompibles. |
| `exterior.py` | Paragolpes, ópticas (luces SPOTLIGHT), glowMap, cristales, espejos, molduras, limpias, accesorios. |
| `suspension.py` | McPherson delantera, *dual link* trasera, dirección, frenos, ABS, muelles, amortiguadores, barras. |
| `wheels.py` | Llantas y neumáticos (4 medidas × 5 tipos) con presión, dibujo y antigüedad. |
| `powertrain.py` | Motores, turbo, admisión, ECU, sonido, radiador, batería, depósito, escape, cajas y semiejes. |
| `interior.py` | Salpicadero, agujas, volante, pedales, asientos, guarnecidos y cámaras interiores. |
| `condition.py` | Modelo de estado/desgaste (variables y expresiones de salud por componente). |
| `vehicle.py` | Pieza principal, ranuras de primer nivel, refNodes, cámaras, controladores, flexbodies del monocasco. |
| `stiffen.py`, `rigidify.py` | Análisis modal de la celosía y rigidización automática de carrocería y paneles (ver §6). |
| `configs.py` | 12 configuraciones `.pc`, pinturas e `info*.json`. |
| `bodymesh.py`, `mechmesh.py`, `intmesh.py` | Mallas proxy de carrocería, mecánica e interior. |
| `materials.py`, `dae.py` | Materiales PBR v1.5 y exportador COLLADA. |
| `validate.py`, `preview.py`, `render.py` | Validador, ensamblado de vista previa y rasterizador para las imágenes de control. |

`tools/build.py` encadena todo, equilibra la masa del monocasco (factores delante /
detrás) para clavar el peso y el reparto reales y valida las 12 configuraciones.

## 2. Árbol de piezas (configuración por defecto)

`[core]` = ranura obligatoria (no se puede dejar vacía). Entre paréntesis, número de
piezas disponibles para esa ranura.

```
hyundai_matrix_body
  - matrix_condition -> matrix_condition [core]          estado del vehículo (variables + controlador Lua)
  - matrix_ABS -> matrix_ABS (2)
  - matrix_engine -> matrix_engine_d4fa_102 (5) [core]
    - matrix_enginemounts [core]
    - matrix_enginesound_diesel -> _a (3) [core]
    - matrix_turbo_d4fa_102
    - matrix_intake_diesel (3)                           serie / colmatado / deportivo
    - matrix_ecu_d4fa_102 -> _stock (3) [core]           serie / Stage 1 / modo emergencia
    - matrix_transmission_diesel -> matrix_transmission_m5cf2 [core]
    - matrix_radiator (2)
    - matrix_exhaust -> matrix_exhaust_diesel (4)
  - matrix_battery
  - matrix_fueltank
  - matrix_suspension_F [core]
    - matrix_brake_F (2), matrix_wheel_F (3) -> matrix_tire_F_15 (15), matrix_wheeldata_F [core],
      matrix_spring_F (4), matrix_shock_F (3), matrix_swaybar_F (3), matrix_steering (2)
  - matrix_suspension_R [core]
    - matrix_brake_R (2), matrix_wheel_R (3) -> matrix_tire_R_15 (15), matrix_wheeldata_R [core],
      matrix_spring_R (3), matrix_shock_R (3), matrix_swaybar_R (3)
  - matrix_hood -> matrix_hood_latch
  - matrix_fender_L / _R
  - matrix_bumper_F -> matrix_foglight, matrix_licenseplate_F, matrix_grille
  - matrix_headlight_L / _R
  - matrix_bumper_R -> matrix_rearfog, matrix_towhitch (vacía: para mods)
  - matrix_taillight_L / _R
  - matrix_door_FL / FR / RL / RR -> doorglass, doorpanel, molding, mirror (delanteras)
  - matrix_tailgate -> tailgateglass, wiper_R, spoiler, licenseplate_R
  - matrix_windshield -> matrix_wipers_F
  - matrix_quarterglass, matrix_roofrails, matrix_mudflaps (vacía por defecto)
  - matrix_interior -> matrix_interior_gls (2)
    - matrix_dash [core], matrix_steeringwheel (2), matrix_pedals [core],
      matrix_seat_FL / FR / R, matrix_cargocover
  - matrix_mod (vacía: punto de anclaje para mods de terceros)
```

179 piezas y 95 tipos de ranura en total. La ranura de transmisión depende del
motor (`matrix_transmission_diesel`, `_g4ed`, `_g4gb`), de modo que cada motor solo
admite las cajas que se montaron con él; igual con turbo, ECU, admisión y sonido.

## 3. Sistema de coordenadas y nombres de nodos

BeamNG: **+X = izquierda, +Y = hacia atrás, +Z = arriba**. Origen: X = 0 plano de
simetría, Y = 0 eje delantero, Z = 0 suelo. El conductor va a la izquierda (+X).

Sufijos: sin sufijo = centro, `l`/`ll` = izquierda (interior/exterior), `r`/`rr` =
derecha. La función `builder.mirror_name` genera el simétrico.

| Prefijo | Zona | Prefijo | Zona |
|---|---|---|---|
| `fl` | suelo (7 estaciones en Y) | `sl` | estribos |
| `pa`, `pb`, `pc`, `pd`, `pe`, `pq` | pilares A, B, C, D, marcos | `wh` | pasos de rueda traseros |
| `rf` | techo | `bh` | torpedo / mampara |
| `fr`, `fu` | largueros delanteros inferior / superior | `ap` | faldones (aprons) |
| `st` | torreta McPherson | `rs` | travesaño del radiador |
| `rr`, `re` | largueros y panel trasero | `e1..e7` | motor |
| `tra*` | caja de cambios | `fh*`, `fs*`, `fx*`, `fw*` | suspensión / buje delantero |
| `rh*`, `rq*`, `rb*` | suspensión trasera | `dsh*` | traviesa del salpicadero |
| `bfx*`, `brx*` | paragolpes | `sf*`, `sr*` | asientos |

## 4. Reglas que sigue el generador (y que debe seguir quien lo amplíe)

1. **Los modificadores de ámbito se restablecen** al final de cada tabla
   (`BeamTable.end()`, `NodeTable.end()`), porque en JBeam se arrastran de una pieza a
   la siguiente.
2. **Nada de `$+`/`$*` sobre claves con expresiones** ni que dependan del orden de
   carga: cada pieza escribe valores completos.
3. **Todos los valores sensibles al desgaste** se escriben como expresión de
   `condition.h(componente)` (salud 0..1), así que cualquier pieza nueva puede
   envejecer con el mismo menú.
4. **Las cotas salen de `spec.py`/`geometry.py`**: si se corrige un dato, se regenera.
5. **Masa**: las piezas llevan su masa real repartida en sus nodos; el monocasco se
   escala al final para cuadrar peso y reparto (no tocar masas sueltas para "ajustar").

## 5. Añadir piezas o mods

### Desde un mod externo (sin tocar este repositorio)

Crea un `.jbeam` propio en `vehicles/hyundai_matrix/` (en tu mod) con piezas cuyo
`slotType` sea una de las ranuras existentes. Ejemplos:

```json
{
  "matrix_towhitch_detachable": {
    "information": {"authors": "Tu nombre", "name": "Bola de remolque desmontable", "value": 180},
    "slotType": "matrix_towhitch",
    "nodes": [["id", "posX", "posY", "posZ"],
              {"nodeWeight": 3, "group": "matrix_towhitch"},
              ["th1", 0.0, 3.30, 0.42]],
    "beams": [["id1:", "id2:"], ["th1", "rr3l"], ["th1", "rr3r"], ["th1", "re1"]]
  }
}
```

- `matrix_mod`: ranura libre en la pieza principal para cualquier añadido.
- `matrix_towhitch`, `matrix_mudflaps`: ranuras vacías por defecto.
- Nuevas llantas/neumáticos: `slotType` `matrix_wheel_F`/`_R` o `matrix_tire_F_15`...
- Nuevos motores: `slotType` `matrix_engine`, reutilizando los nodos `e1l..e4r` y
  aportando su propia ranura de transmisión.

### Dentro del generador

Añade la pieza en el módulo correspondiente (p. ej. una llanta nueva en
`wheels.WHEELS`), su malla en `mechmesh.py`/`bodymesh.py` y ejecuta
`python3 tools/build.py`. El validador avisará de nodos, grupos, mallas o materiales
que falten.

## 6. Validación

`validate.py` comprueba para la configuración por defecto y cada `.pc`:

- sintaxis JBeam, piezas duplicadas, ranuras y piezas por defecto inexistentes;
- nodos duplicados y referencias a nodos inexistentes (vigas, triángulos, hydros,
  torsionbars, rails, slidenodes, ruedas, props, cámaras, refNodes);
- vigas duplicadas o de longitud nula;
- grupos de flexbody sin nodos, mallas que no existen en los `.dae`;
- materiales no definidos (mallas, deformGroup, materialOverride, glowMap);
- variables no definidas y expresiones `$=` que no den números finitos;
- masa total, centro de gravedad y reparto por ejes;
- **tren motriz** (`check_powertrain`): cada salida del diferencial con su palier y su
  rueda, y los grupos de nodos (`engineGroup`) que exige la termodinámica del motor;
- **anclaje de flexbodies** (`flexcheck.py`): reproduce la búsqueda de nodos de
  BeamNG (nodo de referencia, eje X y eje Y) para cada vértice de cada malla, con los
  nodos de ruedas aproximados. El umbral de ángulo está calibrado con el log real de
  BeamNG 0.40.3 (rechazó mallas con ≤ 22,9°, aceptó todas las de ≥ 35,8°; se exige 35°);
- **estabilidad numérica** (`stability.py`): para cada nodo, rigidez y amortiguación
  direccionales de todas sus vigas, hydros, slidenodes y barras frente a su masa con
  el paso de 2000 Hz. Error por encima de 2 (diverge), aviso por encima de 1,5. Incluye la
  estructura que BeamNG genera en cada rueda (anillos de buje y neumático) sumada a los
  nodos del eje; como referencia, el ejemplo oficial de rueda da ~1,4.

### Rigidez estructural (`stiffen.py` + `rigidify.py`)

Una celosía de nodos y vigas solo trabaja a tracción/compresión: una zona de una sola capa
sin diagonales fuera de su plano es un mecanismo y en el juego se ve y se comporta como
tela. La cuarta prueba en BeamNG mostró justo eso, así que el generador ahora:

- monta la matriz de rigidez lineal de cada pieza y calcula sus modos propios
  (frecuencias) libres o **montada en el coche** (los nodos de otras piezas a los que se
  ancla quedan fijos; los topes `|SUPPORT` cuentan como apoyos precargados y los cierres
  `optional` se incluyen);
- añade, una a una, las vigas que más rigidez aportan a los modos más flojos (cociente de
  Rayleigh) hasta un objetivo, **por parejas simétricas** (izquierda/derecha iguales) y
  solo si los dos nodos siguen siendo estables a 2000 Hz;
- en las piezas de una sola capa (capó, portón, aletas, paragolpes) crea antes una capa
  interior de nodos (el bastidor interior de la pieza real), conservando la masa de la
  pieza: la piel se aligera lo que pesan los nodos nuevos, salvo los nodos de bisagras,
  cierres y soportes, que necesitan su masa para seguir siendo estables;
- en espejos, pilotos y banqueta trasera puede añadir anclajes nuevos a las piezas
  vecinas; copian rigidez, resistencia y grupo de rotura de los existentes, así que la
  pieza se suelta en un golpe igual que antes.

Resultado (se imprime en cada `build.py`): rigidez a torsión de la carrocería de 88 a
~12.700 Nm/grado (un compacto real: 10.000-25.000) y primer modo libre de 28 Hz; capó,
portón, aletas y paragolpes montados de 0-10 Hz a 17-25 Hz; espejos de 6,6 a 26 Hz;
puertas 11-12 Hz (marco de la ventanilla). Las vigas nuevas se escriben al final de cada
pieza con un comentario que indica de dónde salen.
