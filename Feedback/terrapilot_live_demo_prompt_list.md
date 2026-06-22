# TerraPilot - bilingual live demo prompt list

Objetivo: tener prompts listos para probar TerraPilot en vivo, especialmente si los profesores piden cambiar cosas sobre el output existente.

Recomendacion practica:

- Para ejecutar en la app durante la demo, usar primero los prompts en English porque son los mas estables en el parser actual.
- Usar la version en Spanish para explicar el sentido arquitectonico del prompt.
- En la version actual, varios comandos directos en Spanish como pisos, lote y coverage todavia no se reconocen bien. Los prompts semanticos en Spanish de patios, alas, area y fachadas si funcionan mejor.
- Si un prompt semanticamente complejo no responde como esperas, volver a un prompt directo de geometria: shape, floors, coverage, courtyard, wing o area.

## 1. Secuencia segura para abrir la demo

| Orden | English prompt | Prompt en espanol | Que demuestra |
|---:|---|---|---|
| 1 | `Build a 2-storey building on a 30x30m site` | `Construye un edificio de 2 pisos en un lote de 30x30m` | Crea sitio, edificio base, metricas y massing 3D. |
| 2 | `Make it 3 floors` | `Hazlo de 3 pisos` | Cambia floors/altura sin rehacer todo. |
| 3 | `Use only 50% site coverage` | `Usa solo 50% de ocupacion del lote` | Ajusta footprint segun constraint cuantitativo. |
| 4 | `Add a courtyard` | `Agrega un patio` | Cambia la tipologia hacia courtyard. |
| 5 | `Show fewer control points` | `Muestra menos puntos de control` | Simplifica handles para edicion. |
| 6 | `Show every angle point` | `Muestra todos los puntos de esquina` | Vuelve a mostrar puntos geometricos principales. |

## 2. Cambios directos sobre el output existente

Estos prompts son los mas utiles si los profesores dicen: "ok, ahora cambiale esto".

| Intencion | English prompt | Prompt en espanol | Resultado esperado |
|---|---|---|---|
| Cambiar pisos | `Make it 3 floors` | `Hazlo de 3 pisos` | Aumenta pisos y actualiza GFA/height. |
| Bajar pisos | `Make it 1 floor` | `Hazlo de 1 piso` | Reduce pisos y actualiza metricas. |
| Cambiar sitio | `Change the site to an L-shaped plot` | `Cambia el lote a una forma en L` | Cambia site shape y reajusta el edificio. |
| Reducir huella | `Make the footprint smaller` | `Haz la huella mas pequena` | Reduce footprint. |
| Controlar ocupacion | `Use only 50% site coverage` | `Usa solo 50% de ocupacion del lote` | Ajusta footprint a porcentaje de lote. |
| Crear patio | `Add a courtyard` | `Agrega un patio interior` | Cambia a forma con courtyard. |
| Cambiar a L | `Change the building to an L shape` | `Cambia el edificio a una forma en L` | Cambia tipologia a L. |
| Cambiar a H | `Make the plan H-shaped` | `Haz la planta en forma de H` | Cambia tipologia a H. |
| Cambiar a courtyard | `Change to a courtyard shape` | `Cambia a una forma con patio central` | Cambia tipologia a O/courtyard. |
| Simplificar forma | `Simplify the building shape` | `Simplifica la forma del edificio` | Reduce complejidad de la huella. |
| Hacer mas compleja | `Make the shape more complex` | `Haz la forma mas compleja` | Aumenta articulacion. |
| Agregar ala | `Add a side wing` | `Agrega un ala lateral` | Agrega extension lateral. |
| Articular planta | `Make the plan more articulated` | `Haz la planta mas articulada` | Cambia hacia forma mas compleja. |
| Rotar | `Rotate the house 30 degrees` | `Rota la casa 30 grados` | Rota el edificio. |
| Editar esquina | `Pull the north-east corner outward` | `Jala la esquina nororiental hacia afuera` | Mueve una esquina especifica. |
| Editar vertice | `Move vertex 2 to the left` | `Mueve el vertice 2 hacia la izquierda` | Edita un vertice por indice. |
| Mostrar handles | `Show all control points` | `Muestra todos los puntos de control` | Muestra todos los puntos editables. |

## 3. Prompts semanticos para demostrar inteligencia arquitectonica

Estos son los prompts mas importantes conceptualmente porque no son solo comandos mecanicos. Expresan design intent.

| Intencion arquitectonica | English prompt | Prompt en espanol | Que deberia activar |
|---|---|---|---|
| Patio orientado | `I want an east-facing patio` | `Quiero un patio orientado al este` | Crea/adapta forma con patio orientado. |
| Patio + fachada | `I want an east-facing patio and a long facade facing the north street` | `Quiero un patio orientado al este y una fachada larga que de a la calle norte` | Patio + fachada larga + orientacion. |
| Programa en un ala | `The living room should be on the right wing` | `La sala deberia estar en el ala derecha` | Interpreta programa y modifica right wing. |
| Asimetria | `Make one wing bigger than the other` | `Haz que un ala sea mas grande que la otra` | Manipula wings/asimetria. |
| Ala este | `Make the east wing bigger` | `Haz el ala este mas grande` | Agranda wing este. |
| Ala derecha | `Make the right wing bigger` | `Haz el ala derecha mas grande` | Agranda wing derecho/este. |
| Memoria | `Keep the previous placement but make the right wing bigger` | `Manten la ubicacion anterior pero haz el ala derecha mas grande` | Conserva placement y cambia solo el wing. |
| Fachada estrecha | `This facade is too narrow` | `Esta fachada esta muy estrecha` | Extiende una fachada/edge. |
| Area | `Increase the area by 30%` | `Aumenta el area en 30%` | Aumenta footprint area. |
| Follow-up | `Make it bigger` | `Hazlo mas grande` | Usa memoria del ultimo target. |
| Cambiar opcion | `I do not like this L shape, give me another option` | `No me gusta esta forma en L, dame otra opcion` | Re-seleccion de tipologia. |
| Forma menos rigida | `This L shape feels too rigid. Adjust it into a more flexible footprint.` | `Esta forma en L se siente muy rigida. Ajustala hacia una huella mas flexible.` | Refinamiento semantico. |

## 4. Prompts en espanol verificados para ejecutar

Estos son los prompts en Spanish que conviene probar si quieres mostrar que la herramienta tambien entiende instrucciones en espanol.

| Prompt en espanol | Resultado esperado |
|---|---|
| `Agrega un patio` | Activa manipulacion semantica de courtyard. |
| `Quiero un patio orientado al este` | Activa patio orientado al este. |
| `Quiero un patio orientado al este y una fachada larga que de a la calle norte` | Activa patio + orientacion de fachada. |
| `La sala deberia estar en el ala derecha` | Activa asignacion de programa al right wing. |
| `Haz el ala derecha mas grande` | Activa resize del right wing. |
| `Esta fachada esta muy estrecha` | Activa extension de fachada/edge. |
| `Aumenta el area en 30%` | Activa aumento de area. |
| `Hazlo mas grande` | Funciona como follow-up si ya existe memoria de una accion anterior. |
| `No me gusta esta forma en L, dame otra opcion` | Activa reseleccion/seleccion de forma alternativa. |

Nota: para generar desde cero, cambiar pisos, cambiar lote o controlar coverage, usa la version en English durante la demo.

## 5. Secuencia recomendada si preguntan por memoria

Usar esta para demostrar que el agente trabaja sobre el estado anterior y no empieza desde cero.

| Orden | English prompt | Prompt en espanol |
|---:|---|---|
| 1 | `Build a 2-storey building on a 30x30m site` | `Construye un edificio de 2 pisos en un lote de 30x30m` |
| 2 | `I want an east-facing patio and a long facade facing the north street` | `Quiero un patio orientado al este y una fachada larga que de a la calle norte` |
| 3 | `The living room should be on the right wing` | `La sala deberia estar en el ala derecha` |
| 4 | `Keep the previous placement but make the right wing bigger` | `Manten la ubicacion anterior pero haz el ala derecha mas grande` |
| 5 | `Increase the area by 30%` | `Aumenta el area en 30%` |
| 6 | `Apply it` | `Aplicalo` |

Frase para presentar:

> Here the agent is not starting from scratch. It preserves the site, previous placement, floors, style and design memory, then applies a specific transformation over the existing output.

Version en espanol:

> Aqui el agente no empieza desde cero. Conserva el sitio, la ubicacion anterior, los pisos, el estilo y la memoria del diseno, y aplica una transformacion especifica sobre el output existente.

## 6. Secuencia recomendada si preguntan por constraints/autofit

Usar esta para mostrar que el sistema no acepta ciegamente una geometria invalida.

| Orden | English prompt | Prompt en espanol |
|---:|---|---|
| 1 | `Build a 2-storey building on a 30x10m site` | `Construye un edificio de 2 pisos en un lote de 30x10m` |
| 2 | `Rotate the building 45 degrees` | `Rota el edificio 45 grados` |
| 3 | `Apply it` | `Aplicalo` |
| 4 | `Build a 2-storey building on a 10x10m site` | `Construye un edificio de 2 pisos en un lote de 10x10m` |
| 5 | `Increase the area by 1000%` | `Aumenta el area en 1000%` |
| 6 | `Apply it` / `Cancel` | `Aplicalo` / `Cancela` |

Frase para presentar:

> If the requested change does not fit inside the site, TerraPilot keeps the current geometry and proposes a fitted alternative before applying it.

Version en espanol:

> Si el cambio solicitado no cabe dentro del lote, TerraPilot conserva la geometria actual y propone una alternativa ajustada antes de aplicarla.

## 7. Prompts para evaluacion o seleccion por criterios

Estos son buenos para mostrar reasoning, aunque pueden depender mas del backend/LLM y del estado disponible.

| English prompt | Prompt en espanol | Que prueba |
|---|---|---|
| `I need a compact building on a 30x30m site, but it should not feel as a simple bar. Choose a better footprint for daylight, access, and future program flexibility.` | `Necesito un edificio compacto en un lote de 30x30m, pero no debe sentirse como una barra simple. Elige una huella mejor para luz natural, acceso y flexibilidad futura del programa.` | Selecciona forma por criterios. |
| `Choose a better footprint for daylight, access, and program flexibility.` | `Elige una mejor huella para luz natural, acceso y flexibilidad del programa.` | Decision por criterios. |
| `Make this L shape better for daylight and access.` | `Mejora esta forma en L para luz natural y acceso.` | Mejora por performance. |
| `This building feels too small for my program.` | `Este edificio se siente muy pequeno para mi programa.` | Aumento de area por necesidad programatica. |

## 8. Prompts de rescate durante la demo

| Situacion | English prompt | Prompt en espanol |
|---|---|---|
| Aceptar propuesta | `Apply it` | `Aplicalo` |
| Cancelar propuesta | `Cancel` | `Cancela` |
| Reiniciar | `Start over` | `Empieza de nuevo` |
| No hay diseno activo | `Build a 2-storey building on a 30x30m site` | `Construye un edificio de 2 pisos en un lote de 30x30m` |
| Handles confusos | `Show fewer control points` | `Muestra menos puntos de control` |
| Mostrar control geometrico | `Show every angle point` | `Muestra todos los puntos de esquina` |
| Volver a prueba simple | `Change the building to an L shape` | `Cambia el edificio a una forma en L` |
| Cambiar rapido a patio | `Add a courtyard` | `Agrega un patio` |

## 9. Prompts que evitaria como primera prueba en vivo

Estos son conceptualmente buenos, pero el demo actual puede no tener suficiente contexto urbano cargado como roads, trees, bus stops, sunlight o vecinos.

| English prompt | Prompt en espanol | Riesgo |
|---|---|---|
| `Move the building closer to the bus stop` | `Acerca el edificio al paradero de bus` | Puede no existir bus stop en el estado. |
| `Avoid cutting the trees` | `Evita cortar los arboles` | Puede no haber trees cargados. |
| `Place the building where there is more sunlight` | `Ubica el edificio donde haya mas luz solar` | Puede no haber solar analysis real. |
| `Open more public space` | `Libera mas espacio publico` | Requiere criterio urbano mas claro. |
| `Improve privacy from neighboring buildings` | `Mejora la privacidad frente a edificios vecinos` | Puede no haber vecinos cargados. |
| `Optimize views` | `Optimiza las vistas` | Puede no haber view targets cargados. |

Frase de salida:

> These prompts are part of the intended next stage. For today's live demo, we are focusing on shape manipulation, memory, constraints and metrics.

Version en espanol:

> Estos prompts hacen parte de la siguiente etapa. Para la demo de hoy nos enfocamos en manipulacion de forma, memoria, constraints y metricas.

## 10. Mini-guion para explicar la demo

English:

> This prompt tests whether the agent can read the current state, preserve the existing design, modify only the requested element, update metrics, and check whether the geometry still fits inside the site.

Espanol:

> Este prompt prueba si el agente puede leer el estado actual, conservar el diseno existente, modificar solo el elemento pedido, actualizar metricas y revisar si la geometria todavia cabe dentro del lote.

English:

> The goal is not to replace Grasshopper controls with chat commands. The goal is to express architectural intent, and let the agent translate that intent into geometric operations, evaluation and memory.

Espanol:

> El objetivo no es reemplazar controles de Grasshopper por comandos de chat. El objetivo es expresar intencion arquitectonica y dejar que el agente traduzca esa intencion en operaciones geometricas, evaluacion y memoria.

## 11. English pack

| English term | Spanish meaning |
|---|---|
| current state | estado actual |
| existing output | output existente / resultado existente |
| footprint | huella |
| wing | ala / brazo |
| courtyard | patio |
| facade orientation | orientacion de fachada |
| site coverage | ocupacion del lote |
| autofit | ajuste automatico para que quepa |
| preserve placement | conservar ubicacion |
| semantic manipulation | manipulacion por intencion |
| constraint checker | verificador de restricciones |
| metrics | metricas |
