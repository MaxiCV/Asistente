---
name: Nexo
description: Lectura editorial académica para conversar con la colección y revisar evidencia.
colors:
  action: '#285c49'
  action-hover: '#173e35'
  button-hover: rgb(28, 64, 51)
  ink: '#263a33'
  muted: '#52665a'
  paper: '#e9efeb'
  surface: '#ffffff'
  line: '#cbd8d0'
  control-line: '#a7bdae'
  selected: '#dcebe1'
  rail: '#173e35'
  rail-text: '#f6faf7'
  rail-muted: '#c2d6ca'
  error: '#a62f29'
typography:
  display:
    fontFamily: Georgia, "Times New Roman", serif
    fontSize: 38px
    fontWeight: 400
    lineHeight: 1.2
    letterSpacing: -0.025em
  headline:
    fontFamily: Georgia, "Times New Roman", serif
    fontSize: 34px
    fontWeight: 400
    lineHeight: 1.25
    letterSpacing: -0.025em
  title:
    fontFamily: Georgia, "Times New Roman", serif
    fontSize: 23px
    fontWeight: 400
    lineHeight: 1.4
  body:
    fontFamily: '"Segoe UI", Arial, sans-serif'
    fontSize: 1rem
    fontWeight: 400
    lineHeight: 1.5
  reading:
    fontFamily: '"Segoe UI", Arial, sans-serif'
    fontSize: 1rem
    fontWeight: 400
    lineHeight: 1.8
  button:
    fontFamily: '"Segoe UI", Arial, sans-serif'
    fontSize: 0.875rem
    fontWeight: 600
    lineHeight: 1.75
  label:
    fontFamily: '"Segoe UI", Arial, sans-serif'
    fontSize: 14px
    fontWeight: 600
    lineHeight: 1.5
rounded:
  citation: 3px
  tag: 4px
  control: 6px
  reading: 12px
spacing:
  '8': 8px
  '12': 12px
  '16': 16px
  '20': 20px
  '24': 24px
  '28': 28px
  '32': 32px
  '48': 48px
components:
  button-primary:
    backgroundColor: '{colors.action}'
    textColor: '{colors.surface}'
    typography: '{typography.button}'
    rounded: '{rounded.control}'
    padding: 6px 18px
  button-primary-hover:
    backgroundColor: '{colors.button-hover}'
  button-outlined:
    backgroundColor: transparent
    textColor: '{colors.action}'
    typography: '{typography.button}'
    rounded: '{rounded.control}'
    padding: 5px 18px
  button-text:
    backgroundColor: transparent
    textColor: '{colors.action}'
    typography: '{typography.button}'
    rounded: '{rounded.control}'
    padding: 6px 18px
  input:
    backgroundColor: '{colors.surface}'
    textColor: '{colors.ink}'
    rounded: '{rounded.control}'
    padding: 11px 12px
  navigation-selected:
    backgroundColor: '{colors.selected}'
    textColor: '{colors.rail}'
    rounded: '{rounded.control}'
    padding: 14px
  filter-chip:
    backgroundColor: '{colors.paper}'
    textColor: '{colors.ink}'
    rounded: '{rounded.control}'
    padding: 8px 10px
  reading-card:
    backgroundColor: '{colors.surface}'
    textColor: '{colors.ink}'
    rounded: '{rounded.reading}'
    padding: 28px
  composer:
    backgroundColor: '{colors.surface}'
    textColor: '{colors.ink}'
    rounded: '{rounded.reading}'
    padding: 24px
  citation:
    backgroundColor: '{colors.selected}'
    textColor: '{colors.action}'
    rounded: '{rounded.citation}'
    padding: 2px 4px
---

# Design System: Nexo

## Overview

**Creative North Star: "Sala de lectura académica"**

Verde bosque para orientarse, fondo salvia continuo y blanco para escribir y leer. Nexo conserva la dirección editorial, académica y sobria del sketch elegido, con una jerarquía que facilita revisar preguntas, respuestas y fuentes.

La serif distingue los títulos; la sans mantiene claros el cuerpo y los controles. Las referencias numeradas conectan la lectura con la ficha original. La identidad utiliza el símbolo vectorial de libro y conexiones e iconos de trazo, sin imágenes decorativas.

**Key Characteristics:**

- Verde bosque, salvia y blanco.
- Georgia para títulos; Segoe UI para texto y controles.
- Superficies de lectura planas y espacios amplios.
- Evidencia identificada con texto y referencias.
- Navegación adaptable y foco visible.

## Colors

La paleta se basa en verdes desaturados, papel salvia y blanco. El frontmatter es la referencia normativa.

### Primary

El verde de acción identifica botones, enlaces y referencias. Bosque profundo sirve al rail y al hover de enlaces. El hover de botones contenidos es el tono oscuro calculado por MUI, registrado por separado. Salvia seleccionada identifica navegación activa, preguntas y citas.

### Neutral

Tinta verde sostiene el contenido; tinta secundaria, los metadatos. Papel salvia y blanco de lectura separan el entorno de las superficies de trabajo. El separador suave organiza contenido; el borde de control delimita entradas. Texto claro y salvia de navegación conservan contraste en el rail.

El rojo identifica validación fallida. Los niveles de evidencia usan tratamientos propios verdes, ocres y oliva, siempre acompañados de texto; no son acentos decorativos.

## Typography

**Display Font:** Georgia, con Times New Roman y serif como alternativas.
**Body Font:** Segoe UI, con Arial y sans-serif como alternativas.

**Character:** Títulos editoriales de peso regular y controles sobrios. Se conserva la pareja de fuentes del sistema aprobada en el sketch para este modo Operate.

### Hierarchy

- **Display:** título de conversación; pasa a (34px) bajo (1100px) y a (30px) bajo (700px).
- **Headline:** título de búsqueda; pasa a (30px) en móvil.
- **Title:** títulos documentales; pasan a (22px) en móvil. El título de ficha usa (28px), o (24px) en móvil.
- **Body / Reading:** cuerpo base y lectura de mayor interlineado. Introducciones limitadas a (65ch); respuestas, extractos y fichas a (75ch).
- **Button / Label:** acciones y etiquetas seminegritas sin mayúsculas forzadas. Toolbar y envío usan variantes de (13px).
- **Metadata:** tamaños auxiliares de (12–14px).
- **Composer:** entrada de (18px) e interlineado (1.55); (16px) en móvil.

La marca usa Georgia (36px), o (28px) en la cabecera móvil. Contadores y cantidades usan números tabulares. Los tamaños cambian por cortes fijos, sin escala fluida.

**The Dos voces Rule.** Georgia pertenece a los títulos de lectura y la marca; Segoe UI al cuerpo, los controles y los metadatos.

## Layout

El escritorio utiliza un rail de (238px), márgenes principales de (48px) y barra contextual de al menos (94px). La conversación se centra en (780px) de ancho máximo, con separación superior de (58px). La búsqueda combina filtros de (216px), resultados flexibles y separación de (28px).

- A (1100px): rail de (212px), márgenes de (28px), filtros de (184px) y separación de (20px).
- A (800px): navegación en cabecera estática, dos botones horizontales y márgenes de (24px).
- A (700px): márgenes de (20px), búsqueda en una columna, filtros en dos columnas y notas de conversación apiladas.
- A (400px): márgenes de (16px), filtros de conversación en una columna y envío a todo el ancho.
- Bajo el corte MUI de (600px), la ficha ocupa la pantalla completa. En escritorio su ancho máximo es (900px).

Botones y campos principales tienen altura mínima de (44px); navegación de escritorio (52px), búsqueda de escritorio (60px), acción de búsqueda móvil (48px) y chips (40px). Las citas permanecen en línea. La escala de espacios recoge valores repetidos, sin imponer una cuadrícula rígida.

## Elevation & Depth

Blanco sobre salvia, cambios tonales y divisores establecen profundidad. Botones, compositor, respuestas y resultados no tienen sombras. La ficha conserva elevación (24) y fondo oscurecido de MUI; su sombra exacta está en el sidecar. Alertas, Snackbar y esqueletos conservan los comportamientos de biblioteca.

**The Plano al descansar Rule.** Compositor, respuestas y resultados permanecen sin sombra; la ficha modal conserva la elevación de MUI.

## Shapes

Superficies de lectura y compositor usan radio reading; campos y botones, control. Etiquetas y citas usan radios menores. Bordes y divisores tienen (1px). La ficha pierde el redondeo en pantalla completa.

Los iconos SVG usan una vista de (24 × 24), trazo (1.6), uniones y extremos redondeados. El tamaño habitual es (20px), con variantes contextuales. La marca es un libro abierto con puntos conectados. No hay rásteres de envío.

## Components

### Buttons

Acciones contenidas verdes, delineadas de borde fino y auxiliares de texto. El tema desactiva la elevación. MUI aporta transiciones de color de (250ms). El foco global usa contorno de (2px) y separación de (4px); sobre el rail utiliza salvia clara. El envío tiene colores deshabilitados propios y estados de carga textuales.

### Chips

Filtros aplicados con fondo salvia, borde fino, radio control e icono SVG de cierre; el hover pasa a la superficie seleccionada. Las etiquetas de evidencia usan texto de (12px), radio tag y estados semánticos acompañados por palabras.

### Cards / Containers

Las respuestas usan blanco, radio reading y padding del token reading-card; los resultados usan (24px 28px). Las filas documentales se separan por líneas. Las preguntas usan salvia seleccionada, margen izquierdo del (10%) y padding de (18px 24px); en móvil el margen baja al (5%).

### Inputs / Fields

Campos blancos con tinta principal y borde de control. Hover oscurece el borde; error usa rojo. El compositor integra etiqueta, textarea sin borde propio y una fila inferior separada. Su textarea conserva redimensionado vertical, mínimo de (115px) y foco separado (2px). Los filtros usan revelado progresivo mediante details.

### Navigation

El rail agrupa marca, destinos y contexto. El destino activo tiene fondo salvia y peso (600); hover utiliza un verde intermedio. A (800px) se convierte en cabecera con botones horizontales de igual ancho.

### References & Reading View

Marcadores numerados de tamaño relativo (.9em) conectan la respuesta con la ficha de fuente. Su fondo seleccionado cambia al separador suave en hover. La lista de fuentes conserva títulos subrayados y procedencia secundaria.

La ficha aparece en (180ms) y sale en (120ms). Movimiento reducido fija ambas duraciones en (0ms); CSS desactiva también animaciones y transiciones. No hay entrada coreografiada de página.

## Do's and Don'ts

### Do:

- Do conservar Georgia y Segoe UI del sketch aprobado.
- Do expresar los estados con texto además de color.
- Do mantener referencias activables, foco visible y controles accesibles en móvil.
- Do respetar la preferencia de movimiento reducido.

### Don't:

- Don't usar la serif en controles o metadatos.
- Don't añadir sombras a superficies de lectura ordinarias.
- Don't reemplazar iconos SVG de trazo por caracteres tipográficos.
