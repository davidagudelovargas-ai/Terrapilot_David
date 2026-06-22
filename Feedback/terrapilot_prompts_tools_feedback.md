# TerraPilot — Prompts, patrones de lenguaje y activación de herramientas

**Fuente:** documento de Google Docs `Feedback studio`  
**Documento analizado:** `https://docs.google.com/document/d/16YXppBMtjwVOkq-ren6eUVbSd88T-X3fiv09ERtGO1I/edit?usp=sharing`  
**Base de trabajo:** únicamente el texto del documento enlazado.  
**Criterio:** no se añaden prompts externos. Las frases se mantienen como aparecen en el feedback o se normalizan mínimamente cuando la transcripción contiene errores evidentes.

---

## 0. Conteo de extracción

| Pasada | Resultado |
|---|---:|
| Primera pasada lineal | 54 respuestas clave |
| Segunda pasada sección por sección | +12 respuestas clave |
| Tercera pasada temática por prompts / tools / acciones | +7 respuestas clave |
| Cuarta pasada completa | +0 respuestas clave |
| **Total final** | **73 respuestas clave** |

---

## 1. Respuestas clave extraídas del documento

### 1.1. Principio general de activación del agente

1. El workflow empieza con un **user prompt**; el LLM entiende el objetivo de diseño, llama herramientas, evalúa outputs, guarda memoria y controla el proceso de decisión hasta el resultado final.  
   **Evidencia:** líneas 1052–1061.

2. El agente no debe ser solo un generador automático de forma final; debe apoyar decisiones arquitectónicas mediante evaluación, razonamiento e iteración.  
   **Evidencia:** líneas 1052–1057.

3. El prompt debe activar un flujo que separa capas: lectura de contexto, generación de forma, lectura/verificación de restricciones, evaluación y output final.  
   **Evidencia:** líneas 1060–1061.

4. Cada herramienta recibe un estado de entrada y devuelve información actualizada al **shape context memory**.  
   **Evidencia:** líneas 1056–1061.

5. El agente debe decidir qué hacer leyendo el **current state** y actualizando el workflow con la siguiente acción.  
   **Evidencia:** líneas 1136–1137.

6. El sistema debe tener un **central reason node** que decide si debe evaluar, optimizar, explicar, visualizar o revisar restricciones.  
   **Evidencia:** líneas 1092–1093.

7. El agente debe funcionar con ciclos: pensar, actuar, revisar y volver a pensar.  
   **Evidencia:** líneas 1092–1093.

8. El flujo no debe ser una pipeline fija; debe estar controlado dinámicamente por el reasoning node.  
   **Evidencia:** líneas 973–982.

9. Después de cada herramienta, el sistema debe volver al reasoning node para decidir el siguiente paso.  
   **Evidencia:** líneas 973–982.

10. El agente debe guardar contexto, geometría, restricciones, evaluación y outputs entre iteraciones.  
    **Evidencia:** líneas 2298–2307.

---

### 1.2. Prompts que activan selección de forma

11. Prompt: **“Tengo una forma fija / fixed shape / fixed outline. Encuentra el mejor lugar para esa forma.”**  
    **Activa:** búsqueda de mejor placement para una forma dada.  
    **Evidencia:** líneas 67–71.

12. Prompt: **“Tengo una ubicación específica en el sitio. Dame la mejor forma para ese lugar.”**  
    **Activa:** selección de forma condicionada por localización fija.  
    **Evidencia:** líneas 67–71.

13. Prompt: **“No me gusta una L, dame otra forma.”**  
    **Activa:** reselección de typology / cambio de shape candidate.  
    **Evidencia:** líneas 1316–1325.

14. Prompt: **“Quiero una L-shape / H-shape / T-shape / X-shape.”**  
    **Activa:** shape generator desde biblioteca o catálogo de formas.  
    **Evidencia:** líneas 1411–1413.

15. Prompt: **“Estoy intentando hacer un edificio H / commercial building.”**  
    **Activa:** generación de opciones optimizadas para esa forma solicitada.  
    **Evidencia:** líneas 2665–2671.

16. Prompt: **“Estoy planeando construir un edificio comercial aquí.”**  
    **Activa:** el shape generator corre varias formas y sugiere las más optimizadas, sin que el usuario especifique tipología.  
    **Evidencia:** líneas 2665–2671.

17. Prompt: **“Commercial / residential / mixed-use building.”**  
    **Activa:** decisión de forma según programa y requerimientos.  
    **Evidencia:** líneas 2207–2213 y 2665–2671.

18. Prompt: **“Mixed-use building with flexible space, good access, privacy, and views.”**  
    **Activa:** lectura de programa + prioridades de acceso, privacidad y vistas.  
    **Evidencia:** líneas 2207–2213.

19. Prompt: **“I only want one building.”**  
    **Activa:** ruta de una sola masa / una sola boundary.  
    **Evidencia:** líneas 641–646.

20. Prompt: **“Fit as many buildings as possible in the site.”**  
    **Activa:** posible ruta multi-building, aunque el feedback recomienda mantenerlo simple al inicio.  
    **Evidencia:** líneas 641–646.

---

### 1.3. Prompts que activan manipulación de forma

21. Prompt: **“Quiero manipular esta forma.”**  
    **Activa:** shape manipulation tool.  
    **Evidencia:** líneas 613–618.

22. Prompt: **“Quiero que la forma no sea tan rígida.”**  
    **Activa:** deformación / morphing de shape.  
    **Evidencia:** líneas 75–87.

23. Prompt: **“Hay árboles que no quiero cortar.”**  
    **Activa:** manipulación de forma para evitar árboles.  
    **Evidencia:** líneas 75–83.

24. Prompt: **“Hay restricciones regulatorias; la L perfecta no cabe.”**  
    **Activa:** deformación de forma para cumplir restricciones.  
    **Evidencia:** líneas 75–83.

25. Prompt: **“Quiero una forma tipo L, pero no cabe en el sitio.”**  
    **Activa:** morphing de la forma base para acomodar la necesidad.  
    **Evidencia:** líneas 79–87.

26. Prompt: **“Quiero una casa con dos patios.”**  
    **Activa:** carving / courtyard logic / shape manipulation semántica.  
    **Evidencia:** líneas 82–87.

27. Prompt: **“Quiero un patio para BBQ y otro patio más calmado.”**  
    **Activa:** diferenciación semántica de patios.  
    **Evidencia:** líneas 82–87.

28. Prompt: **“Quiero una forma asimétrica.”**  
    **Activa:** modificación de proporciones de wings / arms.  
    **Evidencia:** líneas 1899–1917.

29. Prompt: **“Quiero que un brazo sea más grande que el otro.”**  
    **Activa:** resize / stretch wing.  
    **Evidencia:** líneas 1907–1917.

30. Prompt: **“Quiero poner más área en el lado derecho de la casa.”**  
    **Activa:** aumento de área localizado en el right leg / right wing.  
    **Evidencia:** líneas 1899–1904.

31. Prompt: **“Prefiero que el living room esté en el right wing.”**  
    **Activa:** razonamiento programa → geometría; el LLM debe inferir que el right wing necesita ser más grande.  
    **Evidencia:** líneas 2111–2114.

32. Prompt: **“The patch is too narrow.”**  
    **Activa:** identificar edge/facade específico y alargarlo.  
    **Evidencia:** líneas 2099–2104.

33. Prompt: **“Make one wing bigger than the other.”**  
    **Activa:** wing-size manipulation.  
    **Evidencia:** líneas 2354–2364.

34. Prompt: **“Reduce the wing size by 5% / 0.5%.”**  
    **Activa:** reducción paramétrica de wing.  
    **Evidencia:** líneas 2358–2367.

35. Prompt: **“This building looks too small / this feels like it is not enough for my program.”**  
    **Activa:** aumento de área o escala decidida por el agente, no necesariamente `scale up` directo.  
    **Evidencia:** líneas 2430–2439.

36. Prompt: **“Increase the area by 30%.”**  
    **Activa:** aumento de área con decisión autónoma sobre cómo modificar la forma.  
    **Evidencia:** líneas 2434–2439.

37. Prompt: **“Make one leg larger than the other.”**  
    **Activa:** manipulación de una pierna/wing.  
    **Evidencia:** líneas 2438–2439.

38. Prompt: **“Having a patio.”**  
    **Activa:** carve / courtyard creation.  
    **Evidencia:** líneas 2438–2439.

39. Prompt: **“Carving out the chunk.”**  
    **Activa:** operación de vaciado / carve.  
    **Evidencia:** líneas 2438–2439.

40. Prompt: **“Make this edge larger.”**  
    **Activa:** manipulación de edge específico, no de todo el wing.  
    **Evidencia:** líneas 2470–2479.

---

### 1.4. Prompts que activan move / rotate / mirror / flip

41. Prompt: **“Move the building 5 meters north.”**  
    **Activa:** move building tool por comando directo.  
    **Evidencia:** líneas 1843–1852.

42. Prompt: **“Move the building left by two meters.”**  
    **Activa:** move building tool con distancia explícita.  
    **Evidencia:** líneas 1871–1880.

43. Prompt: **“Move the building closer to the road.”**  
    **Activa:** move tool + lectura de road context.  
    **Evidencia:** líneas 1859–1884.

44. Prompt: **“The building is too far away from the road.”**  
    **Activa:** move tool para acercar la masa a la vía.  
    **Evidencia:** líneas 1879–1888.

45. Prompt: **“I want my building to be close to these trees.”**  
    **Activa:** placement cercano a árboles, usando información semántica de grid/contexto.  
    **Evidencia:** líneas 1663–1696.

46. Prompt: **“I want to place my building where there is a lot of sunlight.”**  
    **Activa:** selección de puntos con más horas de sol.  
    **Evidencia:** líneas 1691–1704.

47. Prompt: **“I still want it mirrored.”**  
    **Activa:** mirror tool + reevaluación + explicación del cambio de score.  
    **Evidencia:** líneas 729–734.

48. Prompt: **“Rotate 30 degrees.”**  
    **Activa:** rotate tool / rotate command.  
    **Evidencia:** líneas 3105–3110.

49. Prompt: **“Move / rotate / scale.”**  
    **Activa:** manipulación básica, pero el feedback dice que no debe exponerse como botones principales.  
    **Evidencia:** líneas 2677–2678 y 2749–2755.

50. Prompt: **“Face the site / face the bus stop / face the entrance.”**  
    **Activa:** orientación contextual de building.  
    **Evidencia:** líneas 2741–2755 y 2861–2866.

---

### 1.5. Prompts de contexto urbano / site-aware behavior

51. Prompt: **“My building will have a lot of visitors every day.”**  
    **Activa:** accesibilidad; el agente debe acercar el edificio al bus stop o entrance.  
    **Evidencia:** líneas 2749–2755.

52. Prompt: **“I want the building next to the road in the north but away from buildings around the site.”**  
    **Activa:** heatmap de mejores posiciones según relación vial y distancia a edificios vecinos.  
    **Evidencia:** líneas 2430–2436.

53. Prompt: **“Is there anything particular around the site that I should pay attention to?”**  
    **Activa:** pregunta del agente para capturar contexto opcional que modifica el comportamiento.  
    **Evidencia:** líneas 2239–2240.

54. Prompt: **“I want green areas / access point / commercial neighborhood / access entry.”**  
    **Activa:** lectura de contexto cardinal o preferencias del entorno.  
    **Evidencia:** líneas 2207–2213 y 2231–2240.

55. Prompt: **“Close to the train station / nearest metro / nearest bus.”**  
    **Activa:** contextualización de edges/corners del sitio con datos urbanos.  
    **Evidencia:** líneas 2741–2747.

56. Prompt: **“Improve daylight.”**  
    **Activa:** acción de diseño para mejorar iluminación natural.  
    **Evidencia:** líneas 3093–3098.

57. Prompt: **“Open more public space.”**  
    **Activa:** ajuste de masa para liberar espacio público.  
    **Evidencia:** líneas 3093–3098.

58. Prompt: **“Adjust the mass to respond better to urban context.”**  
    **Activa:** ajuste de forma según contexto urbano.  
    **Evidencia:** líneas 3093–3098.

59. Prompt: **“I want an east-facing patio and a long facade facing the north street.”**  
    **Activa:** razonamiento de intención → patio orientado + fachada larga hacia calle norte.  
    **Evidencia:** líneas 2873–2890.

60. Prompt: **“I want the patio in the north facade next to the street.”**  
    **Activa:** manipulación de forma de alto nivel, no move manual.  
    **Evidencia:** líneas 2985–2990.

---

### 1.6. Prompts / patrones que activan evaluación y optimización

61. Prompt: **“Evaluate the options.”**  
    **Activa:** evaluación por criterios como solar access, usable area, circulation quality y vegetation preservation.  
    **Evidencia:** líneas 1088–1093.

62. Prompt: **“Why is this option better?”**  
    **Activa:** explicación de suitability según criterios de evaluación.  
    **Evidencia:** líneas 1088–1093.

63. Prompt: **“Compare these options.”**  
    **Activa:** comparación de scores y opciones.  
    **Evidencia:** líneas 2685–2698.

64. Prompt: **“Optimize this shape.”**  
    **Activa:** optimizer para producir varias opciones optimizadas desde una forma modificada.  
    **Evidencia:** líneas 2677–2686.

65. Prompt: **“Show the best optimized shapes.”**  
    **Activa:** generación de 4 o 5 opciones optimizadas.  
    **Evidencia:** líneas 2677–2686.

66. Prompt: **“I select option four.”**  
    **Activa:** selección de opción, registro en history y avance a refine / select / start over.  
    **Evidencia:** líneas 2330–2335.

67. Prompt: **“Refine.”**  
    **Activa:** continuación del ciclo de refinamiento.  
    **Evidencia:** líneas 2330–2335.

68. Prompt: **“Start over.”**  
    **Activa:** reinicio de proceso.  
    **Evidencia:** líneas 2330–2335.

69. Prompt: **“Select an option.”**  
    **Activa:** selection step dentro del workflow.  
    **Evidencia:** líneas 2330–2335.

70. Prompt: **“Make the score consider accessibility, sunlight and privacy.”**  
    **Activa:** multi-objective optimization con más objetivos.  
    **Evidencia:** líneas 2969–2974.

71. Prompt: **“Show the input parameters, not just the score.”**  
    **Activa:** visualización de parámetros de input como X/Y coordinate o wing ratio.  
    **Evidencia:** líneas 2933–2939.

72. Prompt: **“Show objective weights.”**  
    **Activa:** mostrar pesos de objetivos como good view y avoid blocking view.  
    **Evidencia:** líneas 2953–2962.

73. Prompt: **“Record success rate, runtime comparison and failure.”**  
    **Activa:** benchmark/logging de prompts, tools, iteraciones y fallos.  
    **Evidencia:** líneas 2495–2508.

---

## 2. ¿Cuáles son los prompts o frases clave que activan diferentes herramientas o funcionalidades?

### 2.1. Tabla directa: frase clave → herramienta / funcionalidad

| Frase clave del usuario | Herramienta / funcionalidad activada | Condición concreta |
|---|---|---|
| “Fixed shape / fixed outline” | Placement optimizer | Buscar mejor ubicación para una forma dada |
| “Specific location in the site” | Shape selector | Buscar mejor forma para una ubicación fija |
| “I don’t like an L” | Shape reselection | Cambiar typology |
| “L-shape / H-shape / T-shape / X-shape” | Shape generator / shape library | Generar o recuperar tipología específica |
| “Commercial building here” | Shape suggestion | Evaluar varias formas si no se especifica shape |
| “Mixed-use building with flexible space, good access, privacy, and views” | Program + priority parser | Activar acceso, privacidad y vistas |
| “Only one building” | Single-building route | Mantener una sola boundary |
| “Fit as many buildings as possible” | Multi-building route | Ruta posible, no prioritaria |
| “Two patios” | Courtyard / carve tool | Crear o deformar patios |
| “BBQ patio + calm patio” | Semantic courtyard logic | Diferenciar patios por uso |
| “The L does not fit” | Morphing / deformation | Ajustar forma para caber |
| “Avoid trees” | Obstacle-aware manipulation | No cortar árboles |
| “Regulatory constraints” | Constraint-aware manipulation | Deformar por norma |
| “One arm bigger” | Wing resize | Agrandar brazo |
| “Asymmetric shape” | Wing ratio manipulation | Romper simetría |
| “Living room on right wing” | Program-to-geometry reasoning | Agrandar wing derecho |
| “Patch too narrow” | Edge manipulation | Alargar edge específico |
| “Move 5m north” | Move tool | Comando directo |
| “Move closer to road” | Context-aware move | Requiere road context |
| “Too far from road” | Move tool | Acercar a vía |
| “Close to trees” | Contextual placement | Selección por distancia a árboles |
| “Where there is a lot of sunlight” | Solar placement | Selección por horas de sol |
| “Still want it mirrored” | Mirror tool + rescore | Aplicar mirror y reevaluar |
| “Rotate 30 degrees” | Rotate tool | Rotación explícita |
| “A lot of visitors every day” | Accessibility placement | Cerca de bus stop / entrance |
| “East-facing patio + long facade facing north street” | High-level shape intent | Patio + fachada + orientación |
| “Increase area by 30%” | Area manipulation | Aumentar área con criterio |
| “This feels too small” | Area / mass adjustment | Interpretar necesidad programática |
| “Optimize this shape” | Optimizer | Generar opciones optimizadas |
| “Refine” | Iterative refinement | Continuar ciclo |
| “Start over” | Reset workflow | Reiniciar |
| “Select option four” | Selection + history | Guardar preferencia |
| “Show objective weights” | Optimization explainability | Mostrar pesos |
| “Show input parameters” | Optimization diagnostics | Mostrar X/Y, wing ratio, etc. |
| “Record success rate / runtime / failure” | Benchmark tool | Log de pruebas |

---

## 3. ¿Cómo debo formular solicitudes para que el agente use una herramienta específica?

### 3.1. Para activar selección de forma

Formula con una de estas estructuras:

- **“Tengo una forma fija: [forma]. Encuentra el mejor lugar.”**
- **“Tengo una ubicación fija: [zona del sitio]. Encuentra la mejor forma.”**
- **“Quiero un edificio [L/H/T/X/U/comercial/residencial/mixed-use].”**
- **“No me gusta esta forma; dame otra.”**

**Herramientas activadas:** shape selector, shape generator, shape retrieval, placement optimizer.  
**Evidencia:** líneas 67–71, 1316–1325, 2665–2671.

---

### 3.2. Para activar manipulación de forma

Formula con intención espacial, no con operación mecánica:

- **“Quiero que un brazo sea más grande.”**
- **“La forma se siente demasiado simétrica.”**
- **“Quiero que el living room esté en el wing derecho.”**
- **“Este patio debería mirar al este.”**
- **“La fachada larga debe mirar a la calle norte.”**
- **“Esta parte es muy estrecha.”**
- **“Necesito más área para el programa.”**

**Herramientas activadas:** wing resize, edge manipulation, carve, courtyard, semantic shape manipulation.  
**Evidencia:** líneas 1900–1917, 2079–2114, 2434–2439, 2873–2890.

---

### 3.3. Para activar move / rotate / mirror

Formula con acción explícita o con problema contextual:

- **Explícito:** “Move the building 5 meters north.”
- **Explícito:** “Rotate 30 degrees.”
- **Explícito:** “Mirror it.”
- **Contextual:** “The building is too far away from the road.”
- **Contextual:** “I want it closer to the bus stop.”
- **Contextual:** “A lot of visitors will come every day.”

**Herramientas activadas:** move, rotate, mirror, orientation, accessibility placement.  
**Evidencia:** líneas 1843–1884, 2749–2755, 3105–3110.

---

### 3.4. Para activar evaluación

Formula pidiendo comparación, explicación o rendimiento:

- **“Evaluate this option.”**
- **“Compare these options.”**
- **“Why is this option better?”**
- **“Show me the score.”**
- **“Show the input parameters, not just the score.”**
- **“Show the objective weights.”**

**Herramientas activadas:** scoring function, evaluation report, multi-objective comparison.  
**Evidencia:** líneas 1088–1093, 2685–2718, 2933–2962.

---

### 3.5. Para activar refinamiento iterativo

Formula como continuidad de una decisión anterior:

- **“Refine this option.”**
- **“Keep this placement, but make one wing bigger.”**
- **“I like this option, but it is too far from the road.”**
- **“I want to keep the trees as they are.”**
- **“Go back to the previous version.”**

**Herramientas activadas:** memory/state, history, versioning, manipulate existing building instead of regenerating.  
**Evidencia:** líneas 1927–1944, 2187–2188, 2673–2694.

---

## 4. ¿Qué patrones de lenguaje debe buscar el agente para decidir qué herramienta ejecutar?

### 4.1. Patrón: forma fija

**Palabras/frases:**  
- fixed shape  
- fixed outline  
- L-shape / H-shape / T-shape / X-shape / U-shape  
- specific shape  
- this shape  

**Acción:** buscar ubicación, evaluar fit, optimizar placement.  
**Evidencia:** líneas 67–71, 1411–1413, 2665–2671.

---

### 4.2. Patrón: ubicación fija

**Palabras/frases:**  
- specific location  
- here  
- in this part of the site  
- close to [road/tree/bus stop]  
- facing [street/entrance]  

**Acción:** seleccionar forma o mover/orientar la masa.  
**Evidencia:** líneas 67–71, 2741–2755.

---

### 4.3. Patrón: desagrado o preferencia del usuario

**Palabras/frases:**  
- I don’t like  
- I prefer  
- I still want  
- I want  
- this feels  
- too small  
- too narrow  
- not enough for my program  

**Acción:** manipulación semántica, refinamiento, re-score, posible selección de otra opción.  
**Evidencia:** líneas 842–858, 1927–1944, 2434–2459.

---

### 4.4. Patrón: programa arquitectónico

**Palabras/frases:**  
- living room  
- commercial  
- residential  
- mixed-use  
- public space  
- visitors  
- program  
- flexible space  

**Acción:** traducir programa a geometría y criterios de evaluación.  
**Evidencia:** líneas 2111–2114, 2207–2213, 2749–2755, 3093–3098.

---

### 4.5. Patrón: orientación y relación urbana

**Palabras/frases:**  
- east-facing  
- north street  
- facing the entrance  
- facing the bus stop  
- closer to road  
- away from buildings  
- urban context  

**Acción:** orientación, placement, heatmap, contexto urbano.  
**Evidencia:** líneas 2430–2436, 2741–2755, 2873–2890.

---

### 4.6. Patrón: restricciones físicas

**Palabras/frases:**  
- trees  
- obstacles  
- regulatory constraints  
- setback  
- site boundary  
- flood plane  
- fire risk  
- wildfire  
- slope  
- noise  
- vegetation preservation  

**Acción:** constraint checking + manipulación para evitar conflictos.  
**Evidencia:** líneas 75–91, 673–702, 1088–1093.

---

### 4.7. Patrón: operación geométrica directa

**Palabras/frases:**  
- move  
- rotate  
- mirror  
- flip  
- scale  
- stretch  
- reduce  
- increase  
- carve  

**Acción:** ejecutar herramienta geométrica concreta, pero luego evaluar resultado.  
**Evidencia:** líneas 621–670, 729–734, 1827–1884, 2438–2439.

---

### 4.8. Patrón: optimización / evaluación

**Palabras/frases:**  
- optimize  
- best option  
- score  
- compare  
- evaluate  
- objective  
- weight  
- view  
- sunlight  
- privacy  
- accessibility  

**Acción:** scoring, multi-objective optimization, ranking, explicación.  
**Evidencia:** líneas 31–39, 717–734, 2913–2974.

---

### 4.9. Patrón: incertidumbre

**Palabras/frases:**  
- if confused  
- needs clarification  
- user input  
- approval  
- human decision  
- equally good options  

**Acción:** human pause / ask human / request clarification.  
**Evidencia:** líneas 1104–1105, 2837–2858, 3017–3030.

---

## 5. Ejemplos de prompts que disparan cada herramienta

### 5.1. `site_context_initializer`

**Prompts / condiciones:**

- “Tengo este sitio.”
- “Este es el boundary.”
- “Lee el contexto del sitio.”
- “Hay roads, trees, neighboring buildings, entrances.”
- “Usa OpenStreetMap / latitud y longitud / address.”

**Dispara:** procesamiento inicial del sitio, extracción de categorías y almacenamiento en contexto.  
**Nota:** el feedback dice que esto debería ser inicialización, no herramienta central.  
**Evidencia:** líneas 473–546, 577–590.

---

### 5.2. `shape_selector`

**Prompts:**

- “Dame la mejor forma para esta ubicación.”
- “No quiero una L.”
- “Quiero un edificio comercial sin especificar forma.”
- “Elige entre L, H, T, X, Z, O.”

**Dispara:** selección de tipología desde catálogo o dataset.  
**Evidencia:** líneas 23–31, 67–71, 846–858, 2665–2671.

---

### 5.3. `shape_generator`

**Prompts:**

- “Create a U-shaped building four floors, 40 meter long.”
- “Generate an L-shaped building.”
- “Generate an H-shaped building.”
- “Generate a shape based on these coordinates.”

**Dispara:** generación de forma base.  
**Evidencia:** líneas 1068–1073, 2322–2327.

---

### 5.4. `shape_retriever_from_catalog`

**Prompts:**

- “Use the best L-shape combination.”
- “Analyze different L-shape combinations.”
- “Retrieve the one that best fits the site.”
- “Use pre-generated shapes with KPI scores.”

**Dispara:** búsqueda en dataset/catálogo de formas ya generadas y evaluadas.  
**Evidencia:** líneas 2374–2383.

---

### 5.5. `shape_manipulator`

**Prompts:**

- “I don’t like this shape.”
- “I prefer something that is not there.”
- “Make one arm bigger.”
- “Make the right wing larger.”
- “This part is too narrow.”
- “I want the living room on the right wing.”
- “Make the building less symmetric.”

**Dispara:** manipulación semántica de forma existente.  
**Evidencia:** líneas 842–858, 1900–1917, 2059–2114.

---

### 5.6. `edge_or_wing_editor`

**Prompts:**

- “This edge should be longer.”
- “This facade is too narrow.”
- “Make this edge larger.”
- “Change the angle between the wings.”
- “Reduce this wing size by 5%.”

**Dispara:** edición de edge/wing específico.  
**Evidencia:** líneas 2079–2104, 2354–2367, 2470–2479.

---

### 5.7. `courtyard_or_carve_tool`

**Prompts:**

- “I want two patios.”
- “I want one BBQ patio and one calm patio.”
- “I want an east-facing patio.”
- “I want a patio in the north facade next to the street.”
- “Carve out a chunk.”

**Dispara:** patio/courtyard/carving.  
**Evidencia:** líneas 82–87, 2438–2439, 2873–2890, 2985–2990.

---

### 5.8. `move_building`

**Prompts:**

- “Move the building 5 meters north.”
- “Move the building left by two meters.”
- “Move it closer to the road.”
- “The building is too far from the road.”
- “Move it closer to the bus stop.”

**Dispara:** traslado de la masa.  
**Evidencia:** líneas 1827–1884, 2749–2755.

---

### 5.9. `rotate_building`

**Prompts:**

- “Rotate 30 degrees.”
- “Rotate the building.”
- “Align the building to the preferred edge.”
- “Make the long facade face the north street.”

**Dispara:** rotación/orientación.  
**Evidencia:** líneas 2597–2598, 2873–2890, 3105–3110.

---

### 5.10. `mirror_or_flip_tool`

**Prompts:**

- “Mirror it.”
- “Flip it.”
- “I still want it mirrored.”

**Dispara:** mirror/flip y reevaluación.  
**Evidencia:** líneas 621–670, 729–734.

---

### 5.11. `constraint_checker`

**Prompts / condiciones:**

- “Does it fit inside the site?”
- “Check setback.”
- “Check if it hits trees.”
- “Check adjacency.”
- “Check access.”
- “Check area requirement.”
- “Check existing building.”

**Dispara:** verificación de boundary, setback, obstáculos, árboles, acceso y área.  
**Nota:** el feedback cuestiona si todo debe ser herramienta separada o parte del checklist/reglas.  
**Evidencia:** líneas 673–702, 821–826, 1371–1372.

---

### 5.12. `scoring_function`

**Prompts:**

- “Score this option.”
- “Why is this placement good?”
- “Why is this option bad?”
- “Compare solar access, usable area, circulation, vegetation preservation.”

**Dispara:** evaluación multicriterio y explicación.  
**Evidencia:** líneas 31–39, 729–734, 1088–1093.

---

### 5.13. `optimizer`

**Prompts:**

- “Optimize this shape.”
- “Give me the best optimized shapes.”
- “Find the best position.”
- “Generate several options and compare them.”

**Dispara:** optimización de forma/posición.  
**Evidencia:** líneas 717–734, 830–858, 2677–2686.

---

### 5.14. `genetic_algorithm_or_bruteforce_search`

**Prompts / condiciones:**

- “Search the solution space.”
- “Try many combinations.”
- “Generate possible options and keep the best.”
- “Test all grid points.”
- “Use KPI scores for each shape.”

**Dispara:** GA, brute-force grid o dataset de opciones evaluadas.  
**Evidencia:** líneas 889–926, 2374–2383.

---

### 5.15. `heatmap_generator`

**Prompts:**

- “Highlight the best positions.”
- “I want it next to the north road but away from neighboring buildings.”
- “Show where it fits best according to program and areas.”

**Dispara:** heatmap de ubicación.  
**Evidencia:** líneas 2374–2383, 2430–2436.

---

### 5.16. `memory_state_manager`

**Prompts / condiciones:**

- “Keep the previous placement.”
- “Do not change the trees.”
- “Build from the previous prompt.”
- “Go back to the previous version.”
- “Continue from the latest design condition.”

**Dispara:** memoria, runtime state, history, versioning.  
**Evidencia:** líneas 1927–1944, 2187–2188, 2283–2288, 2298–2307.

---

### 5.17. `planner_replanner_node`

**Prompts / condiciones:**

- Prompt complejo con varios objetivos.
- Resultado inválido.
- Necesidad de revisar constraints.
- Necesidad de pedir input humano.
- Necesidad de decidir siguiente acción.

**Dispara:** plan → execute → evaluate → replan.  
**Evidencia:** líneas 1300–1309, 3013–3030.

---

### 5.18. `human_feedback_node`

**Prompts / condiciones:**

- El agente está confundido.
- Hay dos opciones igualmente buenas.
- Necesita aprobación.
- Necesita decisión humana.
- El usuario expresa preferencia subjetiva.

**Dispara:** human pause / ask human / request clarification.  
**Evidencia:** líneas 1104–1105, 1452–1456, 2837–2858, 3017–3030.

---

### 5.19. `benchmark_logger`

**Prompts / condiciones:**

- Cada vez que se corre un prompt.
- Cada vez que se usa una tool.
- Cuando se quiere medir success rate, runtime, failures, iterations, número de árboles, fit inside/outside boundary.

**Dispara:** registro de pruebas y comparación.  
**Evidencia:** líneas 2495–2508.

---

### 5.20. `export_or_output_generator`

**Prompts:**

- “Generate final report.”
- “Load as 3DM.”
- “Load as Revit file.”
- “Show the design evaluation phase.”
- “Show the decision tree.”

**Dispara:** paquete final, exportación o reporte.  
**Evidencia:** líneas 2685–2694, 3017–3030.

---

## 6. Reglas concretas de formulación para el usuario

### Regla 1 — Para operaciones exactas, usa verbos exactos

Usa:

- move
- rotate
- mirror
- flip
- scale
- reduce
- increase
- carve

Ejemplo:

> Move the building 5 meters north.

Resultado esperado: herramienta geométrica directa.  
**Evidencia:** líneas 1843–1852.

---

### Regla 2 — Para diseño arquitectónico, usa intención, no comandos mecánicos

Mejor decir:

> My building will have a lot of visitors every day.

No limitarse a:

> Move it 5 meters to the bus stop.

Resultado esperado: el agente razona accesibilidad y decide acercarse al bus stop o entrada.  
**Evidencia:** líneas 2749–2755.

---

### Regla 3 — Para manipulación semántica, formula problema + preferencia

Ejemplos:

> I don’t like this shape.  
> This feels too small for my program.  
> The living room should be on the right wing.  
> I want an east-facing patio.

Resultado esperado: el agente modifica la geometría existente y guarda historia.  
**Evidencia:** líneas 1927–1944, 2111–2114, 2873–2890.

---

### Regla 4 — Para contexto, menciona relaciones espaciales

Ejemplos:

> Close to the road.  
> Away from neighboring buildings.  
> Near the bus stop.  
> Where there is more sunlight.  
> Facing the north street.

Resultado esperado: placement/orientation usando contexto enriquecido.  
**Evidencia:** líneas 1691–1704, 2430–2436, 2741–2755.

---

### Regla 5 — Para evaluación, pide comparación o explicación

Ejemplos:

> Compare these options.  
> Why is this better?  
> Show objective weights.  
> Show input parameters, not only score.

Resultado esperado: evaluación más legible y no solo ranking.  
**Evidencia:** líneas 2685–2718, 2933–2962.

---

### Regla 6 — Para refinamiento, referencia la versión anterior

Ejemplos:

> Keep the previous placement but make the right wing bigger.  
> Keep the trees as they are.  
> Go back to the previous version.  
> Refine option four.

Resultado esperado: uso de memory/state/history.  
**Evidencia:** líneas 1927–1944, 2187–2188, 2673–2694.

---

## 7. Patrones que NO deberían ser el foco principal según el feedback

1. No depender de botones de UI para move / rotate / flip.  
   **Evidencia:** líneas 2749–2755 y 2801–2818.

2. No hacer que el usuario elija tools manualmente si el agente puede inferirlo.  
   **Evidencia:** líneas 2801–2838.

3. No usar el LLM para todo; para optimización conviene GA, brute-force, dataset o algoritmos más deterministas.  
   **Evidencia:** líneas 889–926.

4. No generar el sitio como core del proyecto; el sitio puede ser fake/random/manual para probar la lógica central.  
   **Evidencia:** líneas 1160–1201 y 2423–2428.

5. No centrar el proyecto en UI antes de resolver la lógica.  
   **Evidencia:** líneas 2993–2998.

6. No resolver todo con un solo MCP tool y un solo node.  
   **Evidencia:** líneas 2051–2056.

7. No dejar la forma como letras rígidas; debe poder manipularse semánticamente.  
   **Evidencia:** líneas 75–87 y 2059–2076.

8. No mostrar solo score; también deben mostrarse input parameters y objective weights.  
   **Evidencia:** líneas 2933–2962.

---

## 8. Respuesta directa a las preguntas del usuario

### Pregunta 1: “¿Podrías indicarme cuáles son los prompts o frases clave que activan tus diferentes herramientas o funcionalidades?”

Sí. Según el documento, las frases clave se agrupan así:

- **Forma fija:** “fixed shape”, “fixed outline”, “L-shape”, “H-shape”, “U-shape”.
- **Ubicación fija:** “specific location”, “here”, “north street”, “close to road”.
- **Manipulación:** “I don’t like”, “I prefer”, “one arm bigger”, “too narrow”, “too small”.
- **Contexto:** “trees”, “road”, “bus stop”, “train station”, “sunlight”, “privacy”, “views”.
- **Evaluación:** “score”, “compare”, “evaluate”, “why is this better”, “objective weights”.
- **Refinamiento:** “refine”, “keep previous placement”, “go back”, “select option”.
- **Human-in-the-loop:** “I’m not sure”, “which one is better”, “ask user”, “approval”.

---

### Pregunta 2: “¿Cómo debo formular mis solicitudes para que utilices una herramienta específica o realices una acción determinada?”

Formula la solicitud en una de estas estructuras:

1. **Para seleccionar forma:**  
   > Tengo este programa y estas prioridades. Dame la forma más adecuada.

2. **Para ubicar una forma:**  
   > Tengo esta forma fija. Encuentra el mejor lugar en el sitio.

3. **Para cambiar de forma:**  
   > No me gusta esta L. Dame otra forma.

4. **Para manipular forma:**  
   > Quiero que el living room esté en el right wing.

5. **Para mover:**  
   > El edificio está muy lejos de la vía. Acércalo.

6. **Para orientar:**  
   > Quiero una fachada larga hacia la calle norte.

7. **Para crear patio:**  
   > Quiero un patio orientado al este.

8. **Para optimizar:**  
   > Genera varias opciones y compáralas por accesibilidad, sunlight, privacy y views.

9. **Para mantener memoria:**  
   > Mantén el placement anterior, pero agranda un brazo.

10. **Para pedir explicación:**  
    > Explica por qué esta opción es mejor o peor.

---

### Pregunta 3: “¿Cuáles son los patrones de lenguaje o las palabras clave que buscas en mis instrucciones para decidir qué herramienta o acción ejecutar?”

Los patrones son:

| Patrón lingüístico | Acción |
|---|---|
| “Quiero / I want” + objetivo espacial | Razonamiento de intención |
| “No me gusta / I don’t like” | Refinamiento o cambio de opción |
| “Prefiero / I prefer” | Ajuste de criterios |
| “Cerca de / close to” | Placement contextual |
| “Lejos de / away from” | Constraint espacial |
| “Facing / oriented / facade” | Orientación |
| “Patio / courtyard / carve” | Carving / patio |
| “Too small / not enough area” | Aumento de área |
| “Too narrow” | Edge / wing manipulation |
| “Move / rotate / mirror / flip” | Operación geométrica directa |
| “Score / compare / evaluate” | Evaluación |
| “Refine / select / start over” | Iteración |
| “Keep previous / go back” | Memory / history |
| “Visitors / access / bus stop” | Accesibilidad |
| “Sunlight / privacy / views” | Multi-objective optimization |

---

### Pregunta 4: “Me gustaría entender mejor cómo activas tus herramientas. ¿Podrías darme ejemplos de los prompts que ‘disparan’ cada una de ellas?”

| Tool / funcionalidad | Prompt que la dispara |
|---|---|
| `shape_selector` | “I don’t like an L, give me another shape.” |
| `shape_generator` | “Create a U-shaped building four floors, 40 meters long.” |
| `shape_retriever_from_catalog` | “Analyze different L-shape combinations and retrieve the best one.” |
| `shape_manipulator` | “I want one arm to be bigger than the other.” |
| `edge_or_wing_editor` | “This edge is too narrow; make it longer.” |
| `courtyard_or_carve_tool` | “I want an east-facing patio.” |
| `move_building` | “Move the building closer to the road.” |
| `rotate_building` | “Rotate it 30 degrees.” |
| `mirror_or_flip_tool` | “I still want it mirrored.” |
| `constraint_checker` | “Check if it fits inside the site and avoids the trees.” |
| `scoring_function` | “Evaluate this option and explain why it is better.” |
| `optimizer` | “Optimize this shape and give me four options.” |
| `genetic_algorithm_or_bruteforce_search` | “Try many combinations and keep the best scored options.” |
| `heatmap_generator` | “Highlight the best positions near the north road and away from buildings.” |
| `memory_state_manager` | “Keep the previous placement but make the right wing bigger.” |
| `planner_replanner_node` | “Plan the steps, execute, evaluate, and replan until it works.” |
| `human_feedback_node` | “Ask me only if two options are equally good or if clarification is needed.” |
| `benchmark_logger` | “Record prompt, tool used, success rate, runtime and failures.” |
| `export_or_output_generator` | “Generate the final report and export the selected option.” |

---

## 9. Conclusión operativa

Según el feedback, el agente debe activarse menos por botones y más por lenguaje de intención.  
La lógica recomendada no es: **usuario elige tool → tool ejecuta**.  
La lógica recomendada es: **usuario expresa intención → planner lee estado → agente decide tool → herramienta modifica/evalúa → estado se actualiza → agente replantea o pide input humano**.

El foco principal debe estar en dos capacidades:

1. **Optimizer / evaluation algorithm** con objetivos claros.
2. **Shape manipulation con higher-level prompts**, especialmente prompts como:
   > I want an east-facing patio and a long facade facing the north street.

**Evidencia principal:** líneas 2873–2890 y 2985–2998.

---

## 10. English pack

| EN | ES |
|---|---|
| trigger | disparar / activar |
| prompt | instrucción / solicitud |
| tool call | llamada a herramienta |
| state | estado |
| runtime state | estado de ejecución |
| memory | memoria |
| refinement | refinamiento |
| shape manipulation | manipulación de forma |
| placement | ubicación / emplazamiento |
| scoring | puntuación / evaluación |
| objective weights | pesos de objetivos |
| human-in-the-loop | humano dentro del ciclo |

**Phrase 1:**  
The agent should infer the tool from the user’s design intent, not from UI buttons.  
El agente debería inferir la herramienta desde la intención de diseño del usuario, no desde botones de interfaz.

**Phrase 2:**  
A useful prompt describes the desired spatial outcome, not only the geometric operation.  
Un prompt útil describe el resultado espacial deseado, no solo la operación geométrica.

