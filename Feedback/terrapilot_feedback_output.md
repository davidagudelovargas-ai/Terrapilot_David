Considera que esto está **basado únicamente en el texto del documento enlazado**. No agrego criterios externos.

## A. Conteo de extracción 🔎

**Criterio usado:** conté como “respuesta clave” cada recomendación, requisito, funcionalidad, herramienta, prompt o criterio de evaluación diferenciado, no cada repetición.

| Pasada | Resultado |
|---|---:|
| Primera pasada lineal | **38 respuestas clave** |
| Segunda pasada temática | +9 |
| Tercera pasada cruzada por pregunta | +5 |
| Cuarta pasada | +0 |
| **Total final** | **52 respuestas clave** |

---

# 1. ¿Cómo puede el agente recordar y aplicar modificaciones basándose en interacciones previas?

- Debe guardar el **estado previo del diseño**: contexto del sitio, geometría, restricciones, evaluaciones y outputs. Ese runtime state permite continuar desde la última condición de diseño, no empezar desde cero. fileciteturn0file1L2298-L2307  
- La memoria debe vivir en el **state**, no solo en el prompt. Cuando preguntaron dónde guardar el estado anterior, la respuesta fue directa: “should be in state”. fileciteturn0file1L2283-L2288  
- Cada herramienta debe devolver resultados al **shared state / shape context memory**, para que el siguiente nodo use lo ya calculado. fileciteturn0file1L1056-L1061  
- Si el usuario pide “haz un brazo más grande”, el agente no debe regenerar todo: debe recordar placement, árboles y forma anterior, y aplicar solo la modificación. fileciteturn0file1L1927-L1944  
- El grafo debe tener condicionales tipo: **si ya hay edificio generado → no generar otro → manipular el existente**. fileciteturn0file1L1943-L1944  
- Debe registrar un **historial de versiones** para volver a posiciones, niveles u opciones anteriores. fileciteturn0file1L2673-L2678  
- También recomiendan tener una **decision tree/history** que registre decisiones, evaluación y conversación entre usuario y copilot. fileciteturn0file1L2689-L2694  

---

# 2. Prompts que debes construir para que el agente “se dispare”

Estos son prompts concretos derivados del feedback, no inventados fuera del documento:

| Prompt / intención | Qué debería activar |
|---|---|
| “Tengo una forma fija, encuentra el mejor lugar para esa forma.” | Placement optimizer |
| “Tengo una ubicación fija, dame la mejor forma para ese lugar.” | Shape selection / retrieval |
| “Quiero una casa con dos patios.” | Shape manipulation + courtyard logic |
| “Quiero un patio para BBQ y otro patio más calmado.” | Semantic courtyard differentiation |
| “Me gusta una forma tipo L, pero no cabe en el sitio.” | Deformación de forma para constraints |
| “No me gusta una L, dame otra forma.” | Shape reselection |
| “Quiero una forma asimétrica.” | Wing/arm manipulation |
| “Quiero que uno de los brazos sea más grande que el otro.” | Extend wing / resize wing |
| “Prefiero que el living room esté en el brazo derecho.” | Program-to-geometry reasoning |
| “Quiero un patio orientado al este y una fachada larga hacia la calle norte.” | High-level intent → patio + facade orientation |
| “Mi edificio tendrá muchos visitantes.” | Accessibility reasoning: bus stop / entrance proximity |
| “Quiero el edificio cerca de la vía del norte pero lejos de edificios vecinos.” | Context-aware placement / heatmap |
| “Esto se siente pequeño para mi programa.” | Area increase / proportional manipulation |
| “Aumenta el área en 30%.” | Area manipulation |
| “Quiero un edificio comercial / mixed-use con buen acceso, privacidad y vistas.” | Program + performance criteria |
| “Fit as many buildings as possible in the site.” | Multi-building route, aunque recomiendan no priorizarlo ahora |
| “I only want one building.” | Single-boundary / single-building workflow |

Fuentes: el feedback propone fijar forma o ubicación y resolver la otra variable fileciteturn0file1L67-L75, insiste en patios y preferencias semánticas fileciteturn0file1L79-L87, plantea prompts de un edificio, muchos edificios y un solo edificio fileciteturn0file1L637-L646, pide manipulación de brazos/asimetría fileciteturn0file1L1900-L1917, y da explícitamente el caso del patio este + fachada norte fileciteturn0file1L2873-L2890.

---

# 3. Herramientas recomendadas para generar en el agente

## Core tools

| Herramienta | Estado según feedback |
|---|---|
| **Shape selection / shape retrieval** | Recomendada. El LLM debería elegir entre formas o catálogos, no generarlas ciegamente. |
| **Shape manipulation tool** | Es el núcleo del proyecto. |
| **Move building** | Útil, pero no como botón expuesto; debe activarse por intención. |
| **Rotate building** | Útil como operación concreta. |
| **Mirror / flip** | Recomendada como operación separada. |
| **Extend arm / stretch wing** | Recomendada para modificar tipologías. |
| **Carve / courtyard tool** | Recomendada para patios y vacíos. |
| **Constraint checker** | Necesario, pero varias restricciones deben integrarse dentro de cada operación. |
| **Scoring / evaluation function** | Necesaria para explicar por qué una opción es buena o mala. |
| **Optimization / genetic algorithm / brute-force grid search** | Recomendada para explorar solución antes de que el LLM navegue opciones. |
| **Planner / re-planner node** | Recomendado para planificar, ejecutar, evaluar y repetir. |
| **Runtime state / memory manager** | Obligatorio para no perder historia. |

Los profesores recomiendan mantener **una operación por herramienta** al inicio: no meter rotate + mirror + stretch en una sola tool, porque el agente debe aplicar, evaluar, y luego decidir la siguiente operación. fileciteturn0file1L653-L670  

## No trataría como tool principal

- **Site boundary reader**: debería ser parte de la inicialización del agente, no una herramienta central. fileciteturn0file1L473-L486  
- **Context reader general**: también debería ejecutarse al inicializar el sitio y guardar roads, trees, buildings, entrances, etc. en contexto. fileciteturn0file1L489-L546  
- **OpenStreetMap / Google Maps import**: útil, pero lo clasificaron como side quest, no core del studio. fileciteturn0file1L2423-L2428  

---

# 4. Funcionalidades recomendadas por los profesores

- Manipular la forma, no solo seleccionarla. fileciteturn0file1L75-L87  
- Deformar formas según obstáculos, árboles, restricciones regulatorias y preferencias semánticas. fileciteturn0file1L75-L83  
- Trabajar con **back-and-forth iteration** entre usuario y agente. fileciteturn0file1L87-L91  
- Usar un **genetic algorithm** o búsqueda sistemática para generar solución espacial y luego dejar al LLM navegar/explicar/modificar. fileciteturn0file1L717-L734  
- Crear un **heatmap de mejores posiciones** según preferencias del usuario. fileciteturn0file1L2430-L2436  
- Enriquecer los puntos de la grilla con contexto: distancia a vía, árboles, sol, bus stop, accesibilidad, etc. fileciteturn0file1L1891-L1896  
- Hacer el agente capaz de entender prompts de alto nivel, no solo comandos mecánicos. fileciteturn0file1L2749-L2755  
- Reducir UI y botones; priorizar lógica útil. fileciteturn0file1L2993-L2998  
- Mostrar parámetros de input además de scores de output para entender qué está optimizando el algoritmo. fileciteturn0file1L2933-L2946  
- Mejorar la optimización con más objetivos: accesibilidad, sunlight, privacy, views. fileciteturn0file1L2954-L2974  
- Tener historial de versiones y permitir volver a estados anteriores. fileciteturn0file1L2187-L2189  

---

# 5. ¿Qué funciones de área recomiendan?

Sí aparecen funciones de área, pero **no como el centro del proyecto**.

## Recomendadas o mencionadas

- **Site area**: el boundary reader calcula área del sitio. fileciteturn0file1L497-L498  
- **Footprint area**: recomiendan guardarla como atributo dentro del JSON, no como JSON separado. fileciteturn0file1L605-L610  
- **Coverage ratio / GSA / ROS area**: se menciona como métrica para saber cuánto ocupa la forma dentro del sitio. fileciteturn0file1L46-L51  
- **Area requirement checker**: fue propuesto por el grupo, pero el profesor cuestiona si eso es realmente una tool o parte de las reglas/checklist del agente. fileciteturn0file1L673-L690  
- **Usable area**: aparece como criterio de evaluación junto con solar access, circulation, vegetation preservation, etc. fileciteturn0file1L1088-L1093  
- **Aumentar área en 30%**: aparece como ejemplo de manipulación semántica, no como simple escala directa. fileciteturn0file1L2434-L2439  

**Conclusión:** usa área como **métrica y restricción**, no como “gran herramienta independiente”. Mejor: `calculate_footprint_area`, `check_area_requirement`, `calculate_coverage_ratio`, `increase_area_preserving_constraints`.

---

# 6. ¿Cómo implementar ciclos de prueba y refinamiento?

- Usa un loop: **generar → evaluar → modificar → volver a evaluar → decidir → reportar / pedir input humano**. fileciteturn0file1L1452-L1456  
- El agente debe tener un **planner / re-planner**: planifica, ejecuta, revisa si el plan se completó y decide el siguiente paso. fileciteturn0file1L1300-L1309  
- Cada operación debe guardar resultados en state y regresar al nodo de razonamiento para decidir el próximo paso. fileciteturn0file1L973-L982  
- Para búsqueda de forma/posición, recomiendan GA o brute-force grid: probar combinaciones, puntuar, conservar mejores opciones y navegar ese espacio con el LLM. fileciteturn0file1L889-L895  
- También se menciona benchmark: registrar prompts, éxito, runtime, fallos, número de iteraciones, árboles y gráficos comparativos. fileciteturn0file1L2495-L2508  

---

# 7. Requisitos específicos sobre manipulación de forma y memoria

## Forma

- La forma no puede quedarse como una letra rígida: debe deformarse según sitio, obstáculos, árboles, normativas y preferencias personales. fileciteturn0file1L75-L83  
- Deben ir “deep” en manipulación: carving, courtyard, orientación, vecinos, slope. fileciteturn0file1L613-L618  
- Para la siguiente etapa, les pidieron enfocarse casi solo en **shape manipulation con LLM back-and-forth**. fileciteturn0file1L2059-L2076  
- Recomiendan una representación más rica: graph, edges con nombre, wings, thickness, facade length, etc., para que el LLM sepa qué parte modificar. fileciteturn0file1L2079-L2104  
- El ejemplo mínimo recomendado fue trabajar una sola U-shape y manipularla semánticamente. fileciteturn0file1L2111-L2114  

## Memoria

- El agente debe recordar prompt anterior, placement anterior, árboles y geometría previa. fileciteturn0file1L1927-L1940  
- Debe tener state relationship y moverse entre state nodes. fileciteturn0file1L2051-L2056  
- El runtime state debe preservar contexto, constraints, geometría, evaluación y outputs en cada iteración. fileciteturn0file1L2298-L2307  

---

# 8. Rol del usuario al interactuar con la IA

- El usuario no debe operar como si estuviera usando Grasshopper con botones de move/rotate/scale. Eso lo puede hacer manualmente con drag. fileciteturn0file1L2749-L2755  
- El usuario debe expresar **intenciones de diseño**: accesibilidad, privacidad, vistas, programa, patios, relación con calle, etc.  
- El agente debe interpretar esas intenciones y decidir qué herramienta activar. fileciteturn0file1L2801-L2807  
- El usuario entra cuando el agente está confundido, cuando hay empate entre opciones o cuando se requiere aprobación. fileciteturn0file1L2837-L2858  
- Mantener human-in-the-loop es importante porque si se elimina al humano, se pierde parte del interés de la herramienta como sistema de diseño. fileciteturn0file1L949-L958  

**Síntesis:** el usuario guía con intención arquitectónica; el agente traduce esa intención en operaciones geométricas, evaluación y memoria.

---

# 9. ¿Qué requiere afinación y por qué probar con perímetros más complejos?

## Requiere afinación

- **Agent graph**: aún se percibe como catálogo de tools, no como workflow de pensamiento arquitectónico. fileciteturn0file1L1240-L1246  
- **Core logic antes que UI**: el feedback es claro: no seguir con UI hasta resolver utilidad, razonamiento y lógica central. fileciteturn0file1L2993-L2998  
- **Optimization score**: si varias opciones tienen el mismo score, el score no está explicando nada útil. fileciteturn0file1L2697-L2718  
- **Objetivos de optimización**: no solo views; deben entrar accesibilidad, sunlight, privacy y otros objetivos concurrentes. fileciteturn0file1L2954-L2974  
- **Semantic grid/context**: cada punto del sitio debe tener información contextual para que el agente sepa por qué mover/ubicar. fileciteturn0file1L1891-L1896  
- **Representación de forma**: vertices sueltos no bastan; se necesita graph/edges/wings/facades nombradas. fileciteturn0file1L2079-L2104  

## Por qué probar perímetros más complejos

- Porque si el sitio es demasiado simple, el agente puede parecer que funciona aunque solo esté rotando o ubicando aleatoriamente.  
- El feedback insiste en que la forma debe adaptarse a **obstáculos, árboles, restricciones, setbacks, vecinos y contexto**. Eso solo se prueba bien con perímetros menos regulares. fileciteturn0file1L75-L83  
- También piden evitar depender de OpenStreetMap/UI y usar un **fake site** con árboles y boundary claro para concentrarse en la lógica. fileciteturn0file1L2423-L2428  

---

## Next step

Arquitecto, tu siguiente entrega debería probar **un solo prompt fuerte**:

> “I want an east-facing patio and a long facade facing the north street.”

Y demostrar 4 cosas: **estado previo guardado → forma inicial → manipulación semántica → evaluación comparativa con scores y parámetros de input**.
