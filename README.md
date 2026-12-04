# Hyundai Matrix (FC, 2001-2010) para BeamNG.drive 0.40

Mod del **Hyundai Matrix 1.5 CRDi** (versión principal: 1.5 CRDi 16v VGT D4FA de
102 CV, GLS Full de 2006) con todas las mecánicas que se vendieron, piezas
intercambiables al estilo de los coches de serie de BeamNG y un **sistema de
estado/desgaste** configurable por kilómetros, años, mantenimiento, clima y uso.

Todo el mod (JBeam, configuraciones, mallas 3D, materiales y miniaturas) lo genera
un generador paramétrico en Python a partir de una única ficha de datos reales
(`tools/matrixgen/spec.py`), con un validador que comprueba el ensamblado de cada
configuración sin necesidad de abrir el juego.

![3/4 delantera](docs/img/matrix_34_delantera.png)

| | |
|---|---|
| ![trasera](docs/img/matrix_34_trasera.png) | ![interior](docs/img/matrix_interior_conductor.png) |
| ![lateral](docs/img/matrix_lateral.png) | ![mecánica](docs/img/matrix_mecanica.png) |

> **Estado del modelo 3D:** las mallas actuales son *proxies* paramétricos
> generados por código (carrocería con las cotas y la silueta reales, interior,
> mecánica y ruedas). Encajan con los nodos JBeam, se deforman y se rompen como en un
> coche de serie y tienen todos los nombres y materiales definitivos, pero **no
> alcanzan el nivel artístico de los coches de BeamNG** (no hay texturas ni modelado
> a mano). Están pensadas para sustituirse por un modelo hecho en Blender sin tocar el
> JBeam: ver [docs/MODELADO_3D.md](docs/MODELADO_3D.md).

## Instalación

1. Descarga o genera `dist/hyundai_matrix.zip` (ver *Regenerar el mod*).
2. Copia el zip **sin descomprimir** en la carpeta `mods` de tu carpeta de usuario
   de BeamNG.drive (desde el launcher: *Manage User Folder → Open in Explorer*).
3. En el juego: *Vehicles → Hyundai Matrix*. Las configuraciones aparecen como
   versiones del modelo.
4. (Opcional) Añade la app de interfaz **"Hyundai Matrix – Estado"** desde
   *UI Apps* para ver kilómetros, estado de cada componente, nivel de aceite y averías.

## Configuraciones incluidas

| Archivo | Versión | Notas |
|---|---|---|
| `15crdi_gls_full` (por defecto) | 1.5 CRDi 16v GLS Full (2006), 102 CV, 235 Nm | Manual M5CF2, llantas 15", ABS, discos traseros |
| `15crdi_gl` | 1.5 CRDi GL (2006) | Acero 14" con tapacubos, interior GL, sin barras ni antinieblas |
| `15crdi_gls_used` | GLS usado: 210.000 km, 18 años | Mantenimiento irregular, neumáticos a medio uso |
| `15crdi_gls_beater` | GLS muy castigado: 340.000 km, 20 años | Clima costero, casi sin mantenimiento, neumáticos viejos |
| `15crdi_gls_winter` | GLS con neumáticos de invierno | 195/55 R15 3PMSF nuevos |
| `15crdi_gls_stage1` | GLS reprogramado Stage 1 | +20 % de par, filtro y suspensión deportivos |
| `15crdi_82_gl` | 1.5 CRDi D3EA 3 cilindros, 82 CV (2003) | Primera serie, tambores traseros, sin ABS |
| `15crdi_110_gls` | 1.5 CRDi VGT 110 CV (2009) | Última evolución del D4FA |
| `16_gls` / `16_gls_at` | 1.6 G4ED 103 CV, manual / automático A4AF3 | |
| `18_gls` / `18_gls_at` | 1.8 G4GB 122 CV, manual / automático F4A42 | Llantas 6Jx15, 205/55 R15 |

Masas resultantes (validador) frente a las oficiales: 1.5 CRDi 1305/1305 kg,
1.6 1251/1248 kg, 1.6 AT 1272/1269 kg, 1.8 1278/1283 kg, 1.8 AT 1305/1310 kg;
reparto en el eje delantero 60-62 %.

## Qué se puede configurar (menú *Parts* y *Tuning*)

- **Motor**: D4FA 102 CV, D4FA 110 CV, D3EA 82 CV (3 cil.), G4ED 1.6, G4GB 1.8, con
  sus soportes, turbo VGT + intercooler (diésel), admisión (serie / filtro colmatado
  / deportivo), centralita (serie / Stage 1 / modo de emergencia), radiador, batería,
  escape (4 variantes) y 5 sonidos alternativos.
- **Transmisión**: manual M5CF2 (diésel), M5BF2 (gasolina), automáticas A4AF3 y
  F4A42, con relaciones y grupo editables en *Tuning*.
- **Suspensión y dirección**: McPherson delantera y *dual link* trasera con muelles,
  amortiguadores y estabilizadoras de serie, deportivos o reforzados (el desgaste se
  regula con el estado del vehículo); geometría (convergencia, caída, avance) según el
  manual de taller; dirección asistida o sin asistencia; frenos (disco ventilado
  delantero de serie o deportivo, disco o tambor trasero, con o sin ABS).
- **Ruedas**: acero 14" con tapacubos, aleación 15" (5,5J y 6J); neumáticos en 4
  medidas × 5 tipos (OEM, premium, económico, invierno, 4 estaciones) con **presión,
  profundidad de dibujo y antigüedad** (goma endurecida/"cristalizada").
- **Carrocería**: puertas, capó, portón, aletas, paragolpes, faros, pilotos,
  espejos, molduras, guarnecidos de puerta, cristales, limpias, barras de techo,
  spoiler, antinieblas, matrículas, faldillas... todos desmontables, con bisagras y
  cierres que se rompen, cristales que se agrietan y luces que se funden al golpearlas.
- **Interior**: acabados GL y GLS (tapicería y consola), salpicadero con cuadro de
  instrumentos central (agujas animadas), testigos, volante de 4 radios (piel en GLS),
  pedales, palanca, freno de mano, asientos y banqueta 60/40.
- **Estado del vehículo**: kilometraje (0-600.000 km), antigüedad (0-40 años),
  calidad de mantenimiento, clima/corrosión, % de uso urbano, ajuste manual de cada
  componente (pieza nueva ↔ destrozada), averías aleatorias, desgaste progresivo
  mientras conduces y acelerador de desgaste. Detalle en
  [docs/DETERIORO.md](docs/DETERIORO.md).

## Regenerar el mod

Requisitos: Python 3.8+ con `numpy` y `Pillow`.

```bash
python3 tools/build.py            # genera mod/ (JBeam, .pc, .dae, materiales) y lo valida
python3 tools/build.py --render   # además: vistas de control en docs/img y miniaturas .jpg
python3 tools/build.py --zip      # además: dist/hyundai_matrix.zip listo para BeamNG
python3 tools/build.py --no-art   # conserva .dae y materiales existentes (modelo hecho a mano)
```

El proceso equilibra la masa del monocasco para clavar el peso y el reparto reales,
escribe 12 configuraciones y valida cada una (sintaxis, ranuras, nodos, vigas,
grupos, mallas, materiales, variables, expresiones y estabilidad de todos los modos de
vibración); además ensaya la suspensión y la carrocería con choques virtuales. Debe
terminar con `Errores: 0  Avisos: 0`.

## Estructura del repositorio

```
mod/                              contenido del zip (raíz del mod)
  vehicles/hyundai_matrix/        JBeam, .pc, info*.json, .dae, main.materials.json, miniaturas
  lua/vehicle/controller/         matrixCondition.lua (desgaste progresivo, aceite, averías)
  ui/modules/apps/HyundaiMatrixCondition/   app de estado del vehículo
tools/build.py                    generador + validador + render + zip
tools/matrixgen/                  módulos del generador (ver docs/ARQUITECTURA.md)
docs/                             documentación técnica e imágenes
```

## Documentación

- [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md): árbol de piezas, ranuras, nodos,
  convenciones y cómo añadir piezas o mods de terceros.
- [docs/DATOS_TECNICOS.md](docs/DATOS_TECNICOS.md): datos reales usados, con fuentes y
  qué es estimado.
- [docs/DETERIORO.md](docs/DETERIORO.md): modelo de estado y desgaste.
- [docs/MODELADO_3D.md](docs/MODELADO_3D.md): mallas, materiales y cómo sustituir los
  proxies por un modelo definitivo.

## Limitaciones conocidas

- **Pruebas en el juego.** Se desarrolla fuera de BeamNG. La primera prueba en
  BeamNG 0.40.3 mostró inestabilidad al aparecer (nodos ligeros con amortiguación o
  rigidez excesivas), palieres sin conectar, termodinámica desactivada y 12 mallas mal
  ancladas. Todo está corregido y el validador comprueba ahora esos cuatro puntos sin el
  juego. La segunda prueba (vídeo) mostró neumáticos dañados al aparecer en los coches con
  ruedas viejas, cristales que se rompían solos y una luz de freno apuntando hacia
  delante; también está corregido. La tercera prueba mostró el coche sin ruedas: la
  estructura de las ruedas estaba al borde de la estabilidad, se rompía al aparecer y el
  juego ocultaba sus mallas; ahora usa los valores del ejemplo oficial. La cuarta prueba
  mostró una chapa "de tela": la carrocería tenía 88 Nm/grado de rigidez a torsión (un coche
  real tiene más de 10.000) y el capó, el portón, las aletas y los paragolpes eran de una
  sola capa sin refuerzos; además el cierre del capó no lo sujetaba en vertical y el del
  portón no lo sujetaba hacia fuera. Se rigidizó la carrocería y los paneles llevan un
  bastidor interior. La quinta prueba mostró vibraciones en la suspensión trasera, el escape
  y los paragolpes, y un coche casi indeformable en los choques, con una suspensión
  delantera indestructible. El validador miraba la estabilidad nodo a nodo y no veía nodos
  ligeros que vibran unos contra otros; ahora analiza los modos de todo el coche, y todas
  las versiones quedan con margen. Las resistencias de la carrocería y de las suspensiones se
  han calibrado con ensayos virtuales (choques frontal, trasero, de puerta y de techo, y
  cargas en las ruedas), y la torsión de la carrocería es de ~11.400 Nm/grado (ver
  [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md), §6). El comportamiento dinámico (sensación
  de suspensión y neumáticos, sonido) sigue necesitando pruebas en el juego.
- **Modelo 3D proxy**: sin texturas ni detalle de modelado a mano (ver arriba).
- Las puertas, el capó y el portón no se abren desde el menú (sus cierres son vigas que
  solo se rompen en un golpe); el marco de las ventanillas es algo más flexible que el
  real (primer modo 8,6-10 Hz).
- Los ensayos de choque son virtuales y aproximados (sin las colisiones del coche consigo
  mismo); sirven para que se deforme como un coche real y no como un bloque o un papel, no
  para predecir resultados de EuroNCAP.
- Datos no publicados por Hyundai se han **estimado** y están marcados como tales en
  `spec.py` y en [docs/DATOS_TECNICOS.md](docs/DATOS_TECNICOS.md) (p. ej. relaciones
  exactas de la M5CF2, Cx, rigideces de muelles, curva de sobrealimentación).
- Los sonidos usan muestras genéricas de BeamNG (no grabaciones del D4FA).

Hyundai y Matrix son marcas de Hyundai Motor Company. Mod no oficial, sin relación
con Hyundai ni con BeamNG GmbH.
