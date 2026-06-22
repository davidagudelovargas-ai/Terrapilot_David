# TerraPilot - complex two-pass prompt list

Objetivo: probar la herramienta con una forma compleja y modificaciones complejas, usando maximo dos pasadas por escenario.

Regla de demo: cada escenario tiene solo:

1. Pasada 1: crear una condicion compleja.
2. Pasada 2: modificar el output existente con una instruccion mas exigente.

Recomendacion: ejecutar en English si quieres estabilidad. Usar Spanish para explicar o para demostrar prompts semanticos verificados.

## Escenario A - courtyard + fachada + memoria

Este es el escenario mas recomendable para mostrar design intent.

| Pasada | English prompt | Prompt en espanol | Que pone a prueba |
|---:|---|---|---|
| 1 | `I want an east-facing patio and a long facade facing the north street` | `Quiero un patio orientado al este y una fachada larga que de a la calle norte` | Crea una forma con courtyard, orientacion y fachada principal. |
| 2 | `Keep the previous placement, make the right wing bigger for the living room, and preserve the east-facing patio` | `Manten la ubicacion anterior, haz el ala derecha mas grande para la sala y conserva el patio orientado al este` | Memoria, wing edit, programa y preservacion del patio. |

Que debes mirar:

- Que no regenere todo desde cero.
- Que mantenga site/placement.
- Que cambie la geometria del wing.
- Que actualice footprint area, GFA o metricas.
- Que el mensaje mencione intent/wing/edit o state preservation.

## Escenario B - forma no-barra + criterios + area/wing

Este escenario prueba seleccion de forma por criterios y luego una modificacion fuerte.

| Pasada | English prompt | Prompt en espanol | Que pone a prueba |
|---:|---|---|---|
| 1 | `I need a compact building on a 30x30m site, but it should not feel as a simple bar. Choose a better footprint for daylight, access, and future program flexibility` | `Necesito un edificio compacto en un lote de 30x30m, pero no debe sentirse como una barra simple. Elige una mejor huella para luz natural, acceso y flexibilidad futura del programa` | Seleccion de footprint por criterios: daylight, access, flexibility, non-bar. |
| 2 | `Make the east wing bigger and increase the area by 30%` | `Haz el ala este mas grande y aumenta el area en 30%` | Multi-intent prompt: wing resize + area pressure. |

Que debes mirar:

- Que la forma inicial no sea una barra simple.
- Que el segundo prompt no cambie de sitio.
- Que aumente o reajuste el wing este.
- Que las metricas cambien despues de la modificacion.

## Escenario C - Spanish semantic stress test

Este es bueno si quieres mostrar que puede leer intencion en espanol.

| Pasada | Prompt en espanol | English meaning | Que pone a prueba |
|---:|---|---|---|
| 1 | `Quiero un patio orientado al este y una fachada larga que de a la calle norte` | `I want an east-facing patio and a long facade facing the north street` | Patio + fachada + orientacion. |
| 2 | `La sala deberia estar en el ala derecha y esa ala necesita mas area` | `The living room should be on the right wing and that wing needs more area` | Programa a geometria: living room -> right wing -> mas area. |

Que debes mirar:

- Que entienda `sala` como living room.
- Que entienda `ala derecha` como right/east wing.
- Que no pierda el patio anterior.

## Escenario D - forma compleja + fachada estrecha

Este escenario fuerza edicion de fachada/edge.

| Pasada | English prompt | Prompt en espanol | Que pone a prueba |
|---:|---|---|---|
| 1 | `I want an east-facing patio and a long facade facing the north street` | `Quiero un patio orientado al este y una fachada larga que de a la calle norte` | Base compleja con patio y orientacion. |
| 2 | `This facade is too narrow; make it longer without changing the courtyard` | `Esta fachada esta muy estrecha; hazla mas larga sin cambiar el patio` | Facade/edge manipulation + preservacion de courtyard. |

Que debes mirar:

- Que identifique fachada/edge como target.
- Que la modificacion sea local.
- Que no elimine el void/courtyard.

## Escenario E - constraint/autofit con cambio agresivo

Este escenario es mas arriesgado, pero bueno si preguntan por validacion geometrica.

| Pasada | English prompt | Prompt en espanol | Que pone a prueba |
|---:|---|---|---|
| 1 | `Build a 2-storey building on a 30x10m site` | `Construye un edificio de 2 pisos en un lote de 30x10m` | Sitio estrecho para forzar restricciones. |
| 2 | `Rotate the building 45 degrees` | `Rota el edificio 45 grados` | Site fit, autofit proposal y confirmacion. |

Si aparece propuesta:

| Follow-up | English prompt | Prompt en espanol |
|---|---|---|
| Aceptar | `Apply it` | `Aplicalo` |
| Cancelar | `Cancel` | `Cancela` |

Que debes mirar:

- Que no aplique una geometria invalida directamente.
- Que conserve la geometria existente antes de confirmar.
- Que proponga una alternativa fitted.

## Mis dos mejores opciones para demo en vivo

### Opcion 1 - mas arquitectonica

1. `I want an east-facing patio and a long facade facing the north street`
2. `Keep the previous placement, make the right wing bigger for the living room, and preserve the east-facing patio`

### Opcion 2 - mas tecnica / evaluativa

1. `I need a compact building on a 30x30m site, but it should not feel as a simple bar. Choose a better footprint for daylight, access, and future program flexibility`
2. `Make the east wing bigger and increase the area by 30%`

## Frase para explicar el objetivo

English:

> In two prompts, I am testing whether TerraPilot can generate a complex architectural condition, then modify the existing output without losing memory, constraints, metrics or design intent.

Espanol:

> En dos prompts, estoy probando si TerraPilot puede generar una condicion arquitectonica compleja y luego modificar el output existente sin perder memoria, constraints, metricas ni intencion de diseno.
