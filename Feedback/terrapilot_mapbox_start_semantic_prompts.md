# TerraPilot - 10 Mapbox start prompts for semantic testing

Objetivo: probar prompts de arranque usando el boundary/polyline dibujado en Mapbox, sin asumir un lote fijo tipo 30x30m.

Regla: todos los prompts parten del `current drawn Mapbox boundary` y deben generar escenarios iniciales adaptados al poligono actual.

## Lista de 10 prompts de arranque

| # | Prompt recomendado para ejecutar | Version en espanol | Necesidad que testea |
|---:|---|---|---|
| 1 | `Using the current drawn Mapbox boundary, generate a mixed-use building with public access on the most visible edge, private residential wings, and a protected internal courtyard.` | Usando el boundary actual dibujado en Mapbox, genera un edificio mixed-use con acceso publico en el borde mas visible, alas residenciales privadas y un patio interior protegido. | Programa mixto, jerarquia publico/privado, courtyard y lectura de borde urbano. |
| 2 | `Using the current Mapbox polyline, create a compact building that preserves as much open space as possible while keeping good daylight and clear circulation.` | Usando la polyline actual de Mapbox, crea un edificio compacto que conserve el mayor espacio abierto posible, con buena luz natural y circulacion clara. | Compacidad, open space, daylight y circulacion. |
| 3 | `From the drawn Mapbox boundary, propose a cultural center with a generous public plaza, a long civic facade, and secondary wings for workshops and classrooms.` | Desde el boundary dibujado en Mapbox, propone un centro cultural con una plaza publica generosa, una fachada civica larga y alas secundarias para talleres y aulas. | Edificio civico, plaza, fachada principal y organizacion por wings. |
| 4 | `Use the current Mapbox site boundary to design a quiet residential scheme with shared courtyards, privacy from surrounding edges, and a soft transition to the street.` | Usa el boundary actual de Mapbox para disenar un conjunto residencial tranquilo con patios compartidos, privacidad hacia los bordes y una transicion suave hacia la calle. | Vivienda, privacidad, bordes, patios y relacion con calle. |
| 5 | `Generate three initial massing options inside the drawn Mapbox boundary for an educational building with flexible classrooms, shaded outdoor learning spaces, and a clear main entrance.` | Genera tres opciones iniciales de masa dentro del boundary dibujado en Mapbox para un edificio educativo con aulas flexibles, espacios exteriores sombreados y una entrada principal clara. | Escenarios multiples, programa educativo, sombra, entrada y flexibilidad. |
| 6 | `Using the current drawn boundary, create a healthcare or community-care building with a calm internal garden, short circulation paths, and separated public and service access.` | Usando el boundary actual dibujado, crea un edificio de salud o cuidado comunitario con jardin interior tranquilo, recorridos cortos y accesos publico y de servicio separados. | Circulacion eficiente, separacion de accesos, garden/courtyard y programa sensible. |
| 7 | `Based on the current Mapbox boundary, generate a climate-responsive building that maximizes daylight, creates shaded patios, and avoids an overly rigid bar shape.` | Basado en el boundary actual de Mapbox, genera un edificio climatico que maximice luz natural, cree patios sombreados y evite una barra demasiado rigida. | Daylight, shade, patios y anti-bar morphology. |
| 8 | `Use the drawn Mapbox polyline to propose a commercial ground-floor building with an active street frontage, back-of-house service areas, and upper flexible office wings.` | Usa la polyline dibujada en Mapbox para proponer un edificio comercial en primer piso con fachada activa hacia la calle, areas de servicio posteriores y alas superiores flexibles de oficinas. | Active frontage, comercio, servicio/back-of-house y oficinas. |
| 9 | `From the current drawn site, create a student housing massing with social spaces near the entrance, quieter rooms away from the public edge, and one shared courtyard.` | Desde el sitio dibujado actual, crea una volumetria de student housing con espacios sociales cerca de la entrada, habitaciones tranquilas lejos del borde publico y un patio compartido. | Zoning social/privado, vivienda colectiva, entrance logic y courtyard. |
| 10 | `Using the current Mapbox boundary and any available urban context, generate a market hall with high visitor flow, clear entrances, service access, and a covered public courtyard.` | Usando el boundary actual de Mapbox y cualquier contexto urbano disponible, genera un mercado con alto flujo de visitantes, entradas claras, acceso de servicio y un patio publico cubierto. | Flujo de visitantes, accesibilidad, servicio, espacio publico cubierto. |

## Orden recomendado para testear

1. Probar primero el prompt 2: es el mas balanceado y no depende de contexto urbano especifico.
2. Probar despues el prompt 1: fuerza programa mixto, courtyard y publico/privado.
3. Probar despues el prompt 5: verifica si genera varias opciones iniciales.
4. Probar el prompt 10 si quieres tensionar accesibilidad, entradas y servicio.

## Frase para explicar el cambio respecto a la demo anterior

English:

> Now the prompt does not define the site size. The site comes from the drawn Mapbox boundary, and the agent must adapt the footprint, program logic and metrics to that polygon.

Espanol:

> Ahora el prompt no define el tamano del lote. El sitio viene del boundary dibujado en Mapbox, y el agente debe adaptar la huella, la logica programatica y las metricas a ese poligono.
