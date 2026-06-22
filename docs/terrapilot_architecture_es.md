# TerraPilot - Arquitectura y logica del agente

Este documento explica como esta construida tu herramienta TerraPilot en el estado actual del proyecto. No depende del nombre de la carpeta raiz; describe como funciona la app real dentro de este repo.

## 1. Que hace TerraPilot

TerraPilot es una herramienta de diseno computacional para arquitectura. La app permite:

- Dibujar un lote en Mapbox.
- Escribir un prompt de diseno.
- Generar varias opciones de huella arquitectonica.
- Seleccionar una opcion.
- Refinarla con lenguaje natural.
- Ver el resultado en mapa, planta 2D, modelo 3D y JSON.
- Revisar metricas como area, GFA, FSR, site coverage, open space, perimetro y altura.
- Ver evidencia del agente: que entendio, que tool uso, que candidatos evaluo y que decision tomo.

La herramienta convierte una intencion de usuario en parametros geometricos, genera una huella 2D, calcula metricas y valida si la geometria cabe dentro del sitio.

## 2. System Architecture

Flujo principal:

```text
Usuario
  -> React UI
  -> FastAPI backend
  -> parser semantico
  -> LangGraph StateGraph
  -> shape_library_loader
  -> architectural_shape_library
  -> site checker + metrics
  -> DesignState JSON
  -> UI: Mapbox, 2D, 3D, JSON, Metrics
```

Diagrama:

```mermaid
flowchart TD
    A["User prompt"] --> B["React / Vite UI"]
    B --> C["FastAPI backend"]
    C --> D["parse_prompt"]
    D --> E["semantic intent or semantic_frame"]
    E --> F["LangGraph StateGraph"]
    F --> G["shape_library_loader"]
    G --> H["architectural_shape_library"]
    H --> I["boundary, voids, wing_zones, control_points, shape_graph"]
    I --> J["site_checker + metrics"]
    J --> K["FrontendDesignState JSON"]
    K --> L["Mapbox / Konva / Three.js / MetricsPanel"]
```

## 3. Stack de la herramienta

Backend:

- Python.
- FastAPI para la API.
- Pydantic para validar el estado y los requests.
- LangGraph para orquestar el agente.
- Cloudflare Workers AI como LLM provider configurado.
- Libreria geometrica propia para generar huellas tipo `I, L, T, U, H, X, Y, Z, O, C, E, F, V, K, S`.

Frontend:

- React.
- Vite.
- TypeScript.
- Mapbox GL y Mapbox Draw para dibujar el sitio.
- Konva / react-konva para edicion 2D.
- Three.js / React Three Fiber / Drei para massing 3D.

Archivos activos importantes:

- `backend/main.py`: API principal.
- `backend/agent.py`: agente, LangGraph, loops, decision y site gatekeeper.
- `backend/parser.py`: clasificacion inicial del prompt.
- `backend/semantic.py`: logica semantica rule-based y entrada al LLM.
- `backend/llm_semantic.py`: conexion Cloudflare LLM.
- `backend/schema.py`: estructura del estado.
- `backend/site_checker.py`: validacion del footprint contra el site boundary.
- `backend/tools/architectural_shape_library.py`: generador geometrico.
- `backend/tools/architectural_shape_adapter.py`: adapta la libreria a JSON para la UI.
- `terrapilot-konva-agent/src/App.tsx`: UI principal.
- `terrapilot-konva-agent/src/components/MetricsPanel.tsx`: metricas y evidencia.
- `terrapilot-konva-agent/src/components/AgentAuditPanel.tsx`: audit trail del agente.

Nota importante: `docs/langgraph_design.md` y el `graph.py` de la raiz describen un prototipo anterior. El flujo activo actual esta en `backend/agent.py`.

## 4. State Graph real

El LangGraph activo tiene estos nodos:

```text
START
  -> reason_node
  -> plan_node
  -> tool_node
  -> evaluate_node
      -> commit_node
      -> replan_node -> tool_node
      -> clarify_node
  -> END
```

Responsabilidad de cada nodo:

- `reason_node`: interpreta el prompt con `parse_prompt`.
- `plan_node`: crea un plan. En modo escenarios crea candidatos con estrategias como `balanced`, `open_space` y `compact`.
- `tool_node`: ejecuta la tool geometrica, principalmente `shape_library_loader`.
- `evaluate_node`: evalua cada candidato con criterios como site fit, coverage, constructibility e intent match.
- `replan_node`: intenta una nueva ronda si la primera opcion no es suficientemente buena.
- `commit_node`: acepta el mejor resultado y devuelve el estado final.
- `clarify_node`: responde que necesita una aclaracion si no encuentra una solucion viable.

El resultado guarda una traza como:

```text
reason_node -> plan_node -> tool_node -> evaluate_node -> commit_node
```

Esta traza aparece en el `AgentAuditPanel`.

## 5. Tools reales

### `shape_library_loader`

Es la tool geometrica principal. Recibe parametros como:

```text
area
building_type
building_depth
shape_ratio
height_m
floors
location_xy
rotation_degrees
wing_parameters
control_point_edits
```

Devuelve:

```text
boundary
voids
wing_zones
height_summary
control_points
editable_edges
semantic_profile
shape_graph
option_catalog
object_hierarchy
parameters
```

### `check_site_fit`

Valida si la huella esta dentro del sitio. Revisa:

- Vertices fuera del poligono.
- Cruces entre footprint y site boundary.
- Self-crossings del footprint.
- Tolerancia: `0.01 m`.

### Cloudflare LLM semantic frame

El LLM no dibuja geometria. Su funcion es traducir prompts complejos a un JSON semantico con operaciones permitidas.

Ejemplo de operaciones permitidas:

```text
shape_selection
shape_reselection
resize_wing
area_adjustment
orientation_alignment
courtyard_creation
courtyard_orientation
extend_facade
adjust_footprint_preserve_gfa
place_access_point
prioritize_directional_views
reselect_shape_with_constraints
set_building_program
set_height_category
```

El backend es quien aplica la geometria y revisa si es segura.

## 6. Como la intencion se convierte en JSON y geometria

Ejemplo:

```text
Make the east wing 30% bigger.
```

El parser lo convierte en:

```json
{
  "command_type": "semantic_manipulation",
  "action": "resize_wing",
  "intent_family": "wing_manipulation",
  "targets": {
    "wing": "east",
    "resolved_wing": "east"
  },
  "factor": 1.3
}
```

Luego el agente crea o modifica un `ShapeGenerateRequest`. Ese request se envia a `shape_library_loader`. La libreria genera la geometria y el backend la convierte en `FrontendDesignState`.

El `FrontendDesignState` contiene:

- `site`: lote.
- `building`: footprint, pisos, tipo, control points.
- `metrics`: areas y relaciones.
- `backend`: parametros internos y datos crudos.
- `reasoning`: explicacion del agente.
- `constraints`: restricciones.
- `ui`: estado visual.
- `history`: historial de operaciones.
- `iteration`: numero de iteracion.

## 7. Que contiene el shape_graph

El `shape_graph` no es el LangGraph. Es un grafo semantico de la forma arquitectonica.

Contiene:

- Nodo principal del edificio.
- Nodos de alas, por ejemplo `east`, `west`, `north`, `south`, `core`.
- Nodos de vacios o patios.
- Relaciones como `has_wing` y `contains_void`.
- Control points.
- Editable edges.
- Semantic handles.
- Manipulation affordances.
- Performance priorities.
- State memory contract.

Su funcion es que el sistema pueda editar partes nombradas sin adivinar vertices.

Ejemplo conceptual:

```text
building
  -> has_wing -> east wing
  -> has_wing -> west wing
  -> contains_void -> central_void
```

## 8. Memory State

La memoria de tu herramienta esta dentro del estado JSON:

```text
state.backend.semantic_memory
```

No es una vector database. Es una memoria simple, local al estado de diseno actual.

Guarda:

```text
last_intent_family
last_action
target_elements
operation_sequence
semantic_frame
evaluation
pending_autofit
```

Sirve para que el agente entienda follow-ups como:

```text
hazlo mas grande
try another option
apply it
cancel
```

El caso mas importante es `pending_autofit`. Si una operacion se sale del lote, TerraPilot no la aplica directamente. Propone una version ajustada y espera confirmacion.

## 9. Arbol de decision

Arbol simplificado:

```text
Prompt del usuario
  |
  |-- Hay pending_autofit?
  |     |-- "apply it" -> aplicar alternativa ajustada
  |     |-- "cancel" -> cancelar y conservar estado anterior
  |
  |-- Es prompt semantico complejo?
  |     |-- Si -> semantic_manipulation
  |           |-- rule-based semantic.py
  |           |-- o Cloudflare LLM semantic frame
  |
  |-- Es nuevo diseno?
  |     |-- generate new design
  |
  |-- Es cambio de UI?
  |     |-- cambiar control point mode
  |
  |-- Es cambio de sitio?
  |     |-- resize_site / change_site_shape
  |
  |-- Es restriccion?
  |     |-- set_coverage / set_fsr / preserve_gfa
  |
  |-- Es cambio geometrico simple?
        |-- change_floors / rotate / scale_footprint / change_shape / edit_control_point
```

## 10. Como funciona el backend

Rutas principales:

- `GET /api/health`: revisa si el backend esta vivo.
- `POST /api/shape/generate`: genera una forma directamente.
- `POST /api/shape/edit-control-point`: edita control points.
- `POST /api/agent/scenarios`: genera 3 escenarios iniciales desde un sitio dibujado.
- `POST /api/agent/chat`: refina un escenario o diseno existente.

Flujo de escenarios:

```text
site_geojson + prompt
  -> _site_from_geojson
  -> LangGraph mode = scenarios
  -> 3 candidatos
  -> score por candidato
  -> selecciona active_scenario_id
```

Flujo de chat:

```text
prompt + current_state
  -> parse_prompt
  -> si es semantico, entra a LangGraph mode = semantic
  -> si es simple, se procesa directo en run_agent
  -> site checker
  -> response con state actualizado
```

## 11. Loops existentes

Hay tres tipos de loops:

### Loop de LangGraph

Evalua candidatos y puede hacer `replan`.

```text
plan -> tool -> evaluate -> replan -> tool -> evaluate
```

### Loop de auto-fit

Si una operacion sale del lote, busca una version que quepa:

- Rotacion: prueba rotaciones parciales.
- Area: usa busqueda entre area anterior y area solicitada.
- Control point edit: reduce el movimiento hasta que quepa.

### Loop de interaccion humana

Si hay propuesta de auto-fit:

```text
TerraPilot propone ajuste
  -> usuario dice "apply it"
  -> se aplica candidato guardado
```

o:

```text
usuario dice "cancel"
  -> conserva estado anterior
```

## 12. Semantica existente

La semantica esta construida en dos capas:

### Capa rule-based

Esta en `backend/semantic.py`. Usa palabras clave, patrones y reglas.

Reconoce intenciones como:

- `courtyard_facade_orientation`
- `wing_manipulation`
- `facade_edge_manipulation`
- `shape_selection_by_criteria`
- `shape_reselection`
- `area_proportion`
- `architectural_tool_router`
- `follow_up`

### Capa LLM

Si el prompt es mas abierto y el provider esta activo, TerraPilot llama a Cloudflare. El LLM devuelve un `semantic_frame`.

El backend valida:

- Que sea JSON valido.
- Que tenga operaciones permitidas.
- Que no invente coordenadas.
- Que conserve sitio, pisos, estilo y altura salvo que el usuario pida otra cosa.

## 13. Limitaciones

Limitaciones actuales:

- La semantica rule-based necesita frases claras.
- Algunas direcciones pueden confundirse si una frase mezcla patio, fachada y calle en una sola oracion.
- No hay validacion normativa completa.
- No hay estructura real, costos, evacuacion, asoleacion o simulacion ambiental.
- El 3D es massing por extrusion, no BIM.
- El score es heuristico, no una optimizacion avanzada.
- El LLM solo planifica operaciones; no genera geometria directamente.

Mejor practica para prompts:

```text
Patio facing east. Long facade facing north.
```

es mejor que:

```text
I want an east-facing patio with the long facade to the north street.
```

## 14. Como ampliar la herramienta

Para agregar una nueva capacidad:

1. Agregar la nueva operacion a `ALLOWED_OPERATIONS` en `backend/llm_semantic.py`.
2. Agregar reglas de reconocimiento en `backend/semantic.py`.
3. Agregar como se aplica la operacion en `backend/agent.py`.
4. Si requiere nueva geometria, ampliar `architectural_shape_library.py`.
5. Agregar datos al `semantic_profile` o `shape_graph`.
6. Mostrar evidencia en `MetricsPanel` o `AgentAuditPanel`.
7. Crear tests en `backend/tests`.

Ejemplo:

```text
Nueva capacidad: align entrance to main street
```

Se podria convertir en:

```json
{
  "type": "place_access_point",
  "direction": "north",
  "access_type": "pedestrian"
}
```

## 15. Prompts optimos de prueba

Para generar escenarios:

```text
Generate 3 compact housing options with daylight and open space.
```

```text
Quiero 3 alternativas con patio y buena fachada urbana.
```

Para editar un escenario seleccionado:

```text
Make the east wing 30% bigger.
```

```text
Create a 2-storey courtyard building on a 30x30m site. Patio facing east. Long facade facing north.
```

```text
Reduce the footprint by 20% and preserve GFA.
```

```text
Avoid a simple bar and select a shape with daylight, access, and program flexibility for a 30x30m site.
```

```text
Rotate the building 45 degrees.
```

Para auto-fit:

```text
apply it
```

```text
cancel
```

## 16. Vocabulario tecnico clave

- `StateGraph`: grafo de ejecucion del agente.
- `node`: paso dentro del grafo.
- `tool`: funcion que hace una accion concreta.
- `semantic_frame`: JSON que describe la intencion arquitectonica.
- `DesignState`: estado completo del diseno.
- `FrontendDesignState`: estado enviado a la UI.
- `shape_graph`: grafo interno de partes de la geometria.
- `site_fit`: validacion de si la huella cabe en el sitio.
- `pending_autofit`: alternativa guardada esperando confirmacion.
- `candidate`: opcion generada por el agente.
- `score`: valor usado para escoger una opcion.
