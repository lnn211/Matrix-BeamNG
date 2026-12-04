# Modelado 3D, materiales y cómo sustituir las mallas proxy

## Estado actual

Las mallas se generan por código (`tools/matrixgen/bodymesh.py`, `mechmesh.py`,
`intmesh.py`) y se exportan a tres COLLADA:

| Archivo | Mallas | Triángulos | Contenido |
|---|---|---|---|
| `hyundai_matrix_body.dae` | 52 | ~68.400 | Carrocería, cierres, cristales, ópticas, paragolpes, accesorios |
| `hyundai_matrix_mechanical.dae` | 65 | ~13.300 | Motores, caja, refrigeración, escape, depósito, suspensión, frenos, llantas, neumáticos |
| `hyundai_matrix_interior.dae` | 28 | ~6.000 | Salpicadero, cuadro, consola, volante, agujas, pedales, palancas, asientos, guarnecidos |

La **carrocería** sale de una superficie paramétrica (`geometry.py`): 21 secciones
transversales medidas sobre la foto lateral ortográfica y las cotas oficiales, con 9
puntos de control por sección interpolados (PCHIP). Cada panel (capó, puertas, aletas,
portón, paragolpes...) se recorta de esa superficie con las líneas de corte reales y
se asigna al grupo de nodos de su pieza, así que se deforma y se desprende con ella.
Las ópticas, rejilla, logotipo, tiras, matrículas y pilotos son *overlays* proyectados
sobre la superficie.

Son **proxies**: proporciones, cortes y posiciones correctas, sin texturas ni el
detalle de un modelo hecho a mano. Para llegar al nivel de los coches de serie hay que
modelar en Blender respetando lo que se indica abajo; **no hace falta tocar el JBeam**.

## Convenciones que debe respetar un modelo nuevo

1. **Ejes y unidades**: metros, Z arriba, +X a la izquierda del coche, +Y hacia atrás
   (exportar COLLADA con *Z up* y transformaciones aplicadas). Origen: centro del eje
   delantero a nivel del suelo.
2. **Nombres de objeto** = nombres de malla de la tabla siguiente (el JBeam los busca
   por nombre). No terminar nombres en cifras (Torque los interpreta como niveles de
   detalle): por eso `matrix_hubcap_14in` y `matrix_tire_195_55_15_mesh`.
3. **Flexbodies** (piezas que se deforman): modeladas en su posición real en el coche.
   Cada vértice se ata a los nodos más cercanos de los grupos indicados.
4. **Props** (piezas animadas) modeladas con el **pivote en el origen**:
   - volante (`matrix_steeringwheel*`): aro en el plano XZ, cara hacia +Y (conductor);
     el JBeam lo inclina 25° (`baseRotationGlobal`) y lo coloca en el centro del volante;
   - agujas (`matrix_needle_*`): en el plano XZ apuntando a +Z (la de temperatura a −Z),
     giran sobre su eje Y; el cuadro se inclina 20°;
   - pedales (`matrix_pedal_*`): eje de giro en el origen, colgando hacia −Z; giran
     sobre X (−18° pisado);
   - palancas (`matrix_shifter_*`) y freno de mano (`matrix_handbrake`, gira +24° sobre X).
5. **Ruedas y neumáticos**: centrados en el origen con el eje en X y la **cara exterior
   hacia +X**; el JBeam los coloca en cada buje y gira 180° los derechos.
6. **Luces (`SPOTLIGHT`)**: se orientan con `baseRotationGlobal` (coordenadas del coche), no
   con `baseRotation`, que usa el triángulo de nodos de cada pieza y cambia de quiralidad
   entre el lado izquierdo y el derecho. El haz sale por el eje +Y del prop (convención de
   Torque3D): `{0,0,0}` apunta hacia atrás (pilotos) y `z: 180` hacia delante (faros); `x`
   negativo lo inclina hacia el suelo. Convención deducida de la primera prueba en el juego
   (un piloto orientado con `baseRotation` proyectaba la luz de freno hacia delante).
7. **Materiales**: usar exactamente los nombres de la tabla de materiales (los usan el
   glowMap, los deformGroups y los materialOverride de los acabados).

## Mallas y grupos de nodos

### Carrocería (`hyundai_matrix_body.dae`)

| Malla | Grupo(s) de nodos |
|---|---|
| `matrix_body`, `matrix_body_trim`, `matrix_underbody`, `matrix_wheelhouses`, `matrix_enginebay`, `matrix_doorhandles_body`, `matrix_roofrails`, `matrix_windshield`, `matrix_wipers_F`, `matrix_quarterglass_L/R` | `matrix_body` |
| `matrix_hood` | `matrix_hood` |
| `matrix_fender_L/R` | `matrix_fender_L/R` |
| `matrix_door_XX`, `matrix_doorglass_XX`, `matrix_doorpanel_XX`, `matrix_molding_XX` (XX = FL, FR, RL, RR) | `matrix_door_XX` |
| `matrix_mirror_L/R`, `matrix_mirrorglass_L/R` | `matrix_mirror_L/R` |
| `matrix_tailgate`, `matrix_tailgateglass`, `matrix_spoiler`, `matrix_wiper_R`, `matrix_plate_R` | `matrix_tailgate` |
| `matrix_bumper_F`, `matrix_foglights`, `matrix_plate_F` | `matrix_bumper_F` |
| `matrix_grille` | `matrix_bumper_F`, `matrix_body` |
| `matrix_bumper_R`, `matrix_rearfog` | `matrix_bumper_R` |
| `matrix_mudflaps` | `matrix_body`, `matrix_bumper_R` |
| `matrix_headlight_L/R`, `matrix_headlightlens_L/R` | `matrix_headlight_L/R` |
| `matrix_taillight_L/R` | `matrix_taillight_L/R` |

### Mecánica (`hyundai_matrix_mechanical.dae`)

| Malla | Grupo(s) de nodos |
|---|---|
| `matrix_engine_d4fa/d3ea/g4ed/g4gb`, `matrix_enginebaycover`, `matrix_turbo` | `matrix_engine` |
| `matrix_airbox` / `matrix_airbox_sport` | `matrix_engine` (+ `matrix_body`) |
| `matrix_gearbox_manual/auto` | `matrix_transmission`, `matrix_engine` |
| `matrix_halfshaft_FL/FR` | `matrix_transmission`, `wheelhub_FL/FR` |
| `matrix_enginemounts` | `matrix_enginemounts`, `matrix_body` |
| `matrix_radiator`, `matrix_radfan` | `matrix_radiator` |
| `matrix_intercooler` | `matrix_radiator`, `matrix_bumper_F`, `matrix_body` |
| `matrix_battery` | `matrix_battery`, `matrix_body` |
| `matrix_exhaust` / `matrix_fueltank` | `matrix_exhaust` / `matrix_fueltank` |
| `matrix_subframe_F/R`, `matrix_steeringrack` | `matrix_subframe_F/R` |
| `matrix_arm_FL/FR`, `matrix_links_RL/RR`, `matrix_tierod_FL/FR` | subchasis + `matrix_hub_XX` |
| `matrix_knuckle_XX`, `matrix_strutbody_XX`, `matrix_caliper_XX`, `matrix_backplate_RL/RR` | `matrix_hub_XX` |
| `matrix_spring_XX`, `matrix_strutrod_XX` | `matrix_hub_XX`, `matrix_strut_XX` |
| `matrix_swaybar_F/R` | `matrix_swaybar_F/R`, subchasis |
| `matrix_brakedisc_XX`, `matrix_drum_RL/RR` | `wheel_XX` |
| `matrix_wheel_14_steel`, `matrix_wheel_15_alloy` | `wheel_XX`, `wheelhub_XX` (con `pos`/`rot`) |
| `matrix_hubcap_14in` | `hubcap_XX` |
| `matrix_tire_<medida>_mesh` | `wheel_XX`, `tire_XX` |

### Interior (`hyundai_matrix_interior.dae`)

| Malla | Uso |
|---|---|
| `matrix_dashboard`, `matrix_centerconsole` | flexbody `matrix_dash`, `matrix_body` |
| `matrix_gaugepod`, `matrix_gauges`, `matrix_telltales`, `matrix_steeringcolumn` | flexbody `matrix_dash` |
| `matrix_seat_FL/FR/R` | flexbody `matrix_seat_FL/FR/R` |
| `matrix_carpet`, `matrix_headliner`, `matrix_pillartrim`, `matrix_rearviewmirror`, `matrix_sunvisors`, `matrix_trunktrim`, `matrix_cargocover` | flexbody `matrix_body` |
| `matrix_steeringwheel`, `matrix_steeringwheel_leather` | prop `steering` |
| `matrix_needle_speedo/tacho/fuel/temp` | props `wheelspeed`, `rpmTacho`, `fuel`, `watertemp` |
| `matrix_pedal_throttle/brake/clutch` | props `throttle`, `brake`, `clutch` |
| `matrix_shifter_manual/auto`, `matrix_handbrake` | props fijos / `parkingbrake` |

## Materiales (`main.materials.json`, formato v1.5)

Sin texturas propias: factores PBR (color base, metálico, rugosidad, opacidad) y
emisivos en **nits**, como recomienda la documentación de BeamNG. Reglas de la guía
oficial de materiales de vehículos que se siguen:

- **Metálico 0 o 1**, sin valores intermedios: metal desnudo (cromo, aluminio, discos,
  escape) = 1; metal pintado y plásticos (muelles, brazos, pinzas, llantas de acero) = 0;
  las pinturas y plásticos plateados llevan 1 con rugosidad alta. Los cristales usan 0,75
  como en los ejemplos oficiales.
- **Pintura**: `metallicFactor` y `clearCoatFactor` a 1 para que pasen los valores de la
  pintura elegida (por defecto valen 0 y anularían metalizado y barniz).
- **Cristales en dos capas**: la exterior (`matrix_glass`, una cara) refleja el entorno; la
  interior (mallas `<cristal>_int`, material `matrix_glass_int` con `BlackSkyCubemap` y
  opacidad 0,062) evita que desde el habitáculo el cristal parezca un velo blanco. Al
  romperse, las dos capas pasan a `matrix_glass_dmg`.
- Las mallas de una sola capa deben tener las normales hacia fuera (`meshcheck.py` lo
  comprueba en cada generación); una cara girada se ilumina y refleja al revés.

| Material | Uso |
|---|---|
| `matrix_paint` | Chapa: paleta común `/vehicles/common/nullcolormaskR.color.png` → toma la pintura 1 elegida (color, metalizado, barniz) |
| `matrix_trim_black`, `matrix_trim_grey`, `matrix_grille`, `matrix_rubber`, `matrix_underbody`, `matrix_roofrail`, `matrix_chrome`, `matrix_plate` | Plásticos, gomas, cromados, bajos |
| `matrix_glass`, `matrix_glass_int`, `matrix_glass_dmg`, `matrix_headlight_lens`, `matrix_mirrorglass` | Cristales (translúcidos, `PreMulAlpha`; cara exterior e interior) y su versión rota (deformGroup) |
| `matrix_headlight_reflector(_on, _on_intense)`, `matrix_signal_amber(_on)`, `matrix_taillight(_on, _on_intense)`, `matrix_reverse(_on)` | Ópticas apagadas/encendidas (glowMap): 20.000-40.000 nits faros, 700/4500 nits posición/freno, 5000 nits intermitentes y marcha atrás |
| `matrix_gauges(_on)`, `matrix_gauges_marks`, `matrix_needle`, `matrix_radio_lcd`, `matrix_telltale_green/blue/amber/red`, `matrix_invis` | Instrumentación y testigos |
| `matrix_interior_dark/grey`, `matrix_fabric_gls/gl`, `matrix_trim_silver`, `matrix_leather`, `matrix_gaiter`, `matrix_carpet`, `matrix_headliner` | Interior (`matrix_fabric` y `matrix_trim_center` se sustituyen según el acabado GL/GLS) |
| `matrix_alu`, `matrix_metal`, `matrix_metal_dark`, `matrix_spring`, `matrix_exhaust`, `matrix_brakedisc`, `matrix_caliper`, `matrix_engine_cover`, `matrix_battery_case` | Mecánica |
| `matrix_tire`, `matrix_wheel_steel`, `matrix_wheel_alloy`, `matrix_hubcap` | Ruedas |

Claves del **glowMap** que llevan las mallas: `matrix_headlight_lowbeam`,
`matrix_parklight`, `matrix_signal_F_L/R`, `matrix_signal_R_L/R`,
`matrix_taillight_L_m/R_m`, `matrix_reverse_m`, `matrix_chmsl`, `matrix_foglight_m`,
`matrix_rearfog_m`, `matrix_gauges_face` y `matrix_tell_*` (testigos). Un modelo nuevo
debe usar esos nombres en las caras que se iluminan.

## Flujo recomendado para el modelo definitivo

1. Importar los tres `.dae` en Blender como referencia (escala y posiciones exactas).
2. Modelar cada objeto con el mismo nombre y materiales, con UVs (UV0 para texturas,
   UV1 sin espejo para libreas si se quiere `colorPaletteMapUseUV`).
3. Añadir texturas (`*.color.png`, `*.data.png`, `*.normal.png`) y referenciarlas en
   `main.materials.json` (ampliar `materials.py` con `baseColorMap`, `normalMap`, etc.).
4. Exportar a COLLADA sustituyendo los `.dae` del mod y regenerar/validar con
   `python3 tools/build.py --no-art` (conserva los `.dae` y `main.materials.json`
   hechos a mano; el validador comprueba nombres de malla y materiales).
5. Probar en el juego: deformación (los vértices se atan al grupo indicado), luces y
   agujas.
