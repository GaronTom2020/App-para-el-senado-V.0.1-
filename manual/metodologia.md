<!--
Contenido de la «Metodología de cálculo». Lo compila manual/construir_metodologia.py con las convenciones de
manual/contenido.md (capítulos con «# », secciones con «## », recuadros con «!!!», figuras con ![pie](capturas/archivo.png)).
El índice de términos (página siguiente al índice general) lo arma el compilador (TERMINOS en construir_metodologia.py).
No lleva cifras de un período: esas van en «Cifras de referencia» (manual/cifras_referencia.md).
-->

# Resumen ejecutivo

El programa lee información pública de `senado.gob.ar` y `hcdn.gob.ar`. Cada dato es **oficial** (se copia tal cual), **derivado** (resulta de aplicar una regla) o **contabilizado** (un total). La regla de cada uno está en los capítulos siguientes.

<div class="ejecutivo" markdown="1">

| Dato | Clase | Fuente oficial | Confiabilidad |
|---|---|---|---|
| Ficha del expediente | Oficial | Ficha del Senado | Alta |
| Situación y caducidad | Derivada | Ficha; Ley 13.640; DR-418/91 | Media a alta |
| Votos y cohesión | Oficial y derivada | Actas de votación y padrón de senadores | Alta |
| Oficialismo y oposición | Criterio del usuario | — | No comparable entre usuarios |
| Contraste con Diputados | Oficial | Buscador de proyectos de Diputados | Media a alta |
| Votaciones y modificaciones del recinto | Derivada | Versión taquigráfica | Media: se verifica en la fuente |
| Expedientes de un tema | Derivada | Buscador avanzado del Senado | Media |
| Asuntos entrados | Oficial | Diario de Asuntos Entrados | Alta |
| Novedades y relacionados | Derivada | Ficha, dictamen y Diputados | Media a alta |
| Reuniones de comisión | Contabilizada | Notas y versiones taquigráficas | Media a alta, con intervalo |

</div>

Los informes no son un registro oficial: cada fila lleva el enlace a la página de donde sale, y ante un trámite oficial el dato se verifica allí. Las cifras de un período se publican aparte, en «Cifras de referencia».


# Cómo funciona el programa

## Qué información usa

El programa lee las páginas y los PDF públicos de `senado.gob.ar` (y de `hcdn.gob.ar`, para el contraste con Diputados), aplica reglas fijas escritas en el código y entrega el resultado en Word, HTML, Excel o CSV. No tiene base de datos propia ni acceso a nada que no esté publicado, y cada fila de un informe lleva el enlace a la página de donde salió. Todo lo que muestra pertenece a una de estas tres clases, y conviene saber cuál es cada una porque no merecen la misma confianza:

<figure>
<svg viewBox="0 0 640 176" width="100%" role="img" aria-label="Clases de información" font-family="Calibri, Arial, sans-serif" font-size="12">
<g stroke="#1A64AB" stroke-width="1.2"><rect x="4" y="6" width="202" height="164" rx="4" fill="#F3FAFE"/><rect x="219" y="6" width="202" height="164" rx="4" fill="#E6EEF9"/><rect x="434" y="6" width="202" height="164" rx="4" fill="#F3FAFE"/></g>
<g fill="#0B3D7C" font-size="14.5" font-weight="700"><text x="16" y="28">Información oficial</text><text x="231" y="28">Información derivada</text><text x="446" y="28">Información contabilizada</text></g>
<g fill="#292F3D">
<text x="16" y="50">El Senado la publica y el</text><text x="16" y="65">programa la copia sin tocarla.</text><text x="16" y="85">Es la más confiable: si hay</text><text x="16" y="100">un error, está en la fuente.</text>
<text x="231" y="50">El Senado no la publica así:</text><text x="231" y="65">el programa la obtiene</text><text x="231" y="80">aplicando una regla a datos</text><text x="231" y="95">oficiales. Es tan buena como</text><text x="231" y="110">la regla.</text>
<text x="446" y="50">Es un total: cuántas unidades</text><text x="446" y="65">hay de algo. Antes de contar</text><text x="446" y="80">hay que fijar qué es una</text><text x="446" y="95">unidad, y ese criterio cambia</text><text x="446" y="110">el resultado.</text></g>
<g fill="#1A64AB" font-style="italic">
<text x="16" y="136">Ejemplo: las comisiones a las</text><text x="16" y="151">que se giró un expediente.</text>
<text x="231" y="136">Ejemplo: «con dictamen», porque</text><text x="231" y="151">la ficha tiene una orden del día.</text>
<text x="446" y="136">Ejemplo: cuatro notas pueden</text><text x="446" y="151">ser una sola reunión.</text></g>
</svg>
<figcaption><b>Figura 1.</b> Las tres clases de información que muestra el programa.</figcaption>
</figure>

La información contabilizada es la más delicada y tiene su propio capítulo.

## Cómo pide los datos

Todo pedido pasa por un único módulo, `cliente.py`. Deja 0,3 segundos entre pedidos y hace como máximo cuatro lecturas a la vez, porque el sitio corta la conexión si se lo apura. Si un pedido falla, espera y reintenta hasta tres veces; un 404 no se reintenta, porque el archivo no va a aparecer por insistir. Lo que se lee bien se guarda en una caché (diez minutos para una ficha, seis horas para un listado, noventa días para la nota de una reunión antigua).

<figure>
<svg viewBox="0 0 640 96" width="100%" role="img" aria-label="Reintentos" font-family="Calibri, Arial, sans-serif" font-size="11">
<defs><marker id="r" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1A64AB"/></marker></defs>
<g stroke="#1A64AB" stroke-width="1.2"><rect x="4" y="12" width="82" height="40" rx="3" fill="#E6EEF9"/><rect x="156" y="12" width="82" height="40" rx="3" fill="#E6EEF9"/><rect x="308" y="12" width="82" height="40" rx="3" fill="#E6EEF9"/><rect x="460" y="12" width="82" height="40" rx="3" fill="#DFF3E6" stroke="#2F8F57"/></g>
<g fill="none" stroke="#1A64AB" stroke-width="1.4" marker-end="url(#r)"><path d="M86,32 H154"/><path d="M238,32 H306"/><path d="M390,32 H458"/></g>
<g fill="#0B3D7C" text-anchor="middle"><text x="45" y="30" font-weight="700">Pedido</text><text x="45" y="44" fill="#B3261E">error 503</text>
<text x="197" y="30" font-weight="700">Reintento 1</text><text x="197" y="44" fill="#B3261E">error</text>
<text x="349" y="30" font-weight="700">Reintento 2</text><text x="349" y="44" fill="#B3261E">error</text>
<text x="501" y="30" font-weight="700">Reintento 3</text><text x="501" y="44" fill="#2F8F57">respuesta</text>
<text x="120" y="26" fill="#5A6478">espera 2 s</text><text x="272" y="26" fill="#5A6478">espera 4 s</text><text x="424" y="26" fill="#5A6478">espera 6 s</text></g>
<text x="4" y="82" fill="#292F3D">Si responde, se guarda. Si falla las tres veces, <tspan font-weight="700">no se guarda nada</tspan> y el informe lo declara: «Resultado incompleto».</text>
</svg>
<figcaption><b>Figura 2.</b> Un pedido que falla se reintenta con esperas crecientes. Los errores nunca entran en la caché.</figcaption>
</figure>


# Cómo se calculan los datos

## Situación, caducidad y vencimientos

### Situación de un expediente

La situación es información derivada: se deduce de la ficha del expediente probando las reglas en orden y quedándose con la primera que se cumple. El orden es: sancionado como ley, aprobado o rechazado por el Senado, votación todavía no registrada, caducado o archivado, en comisión, con dictamen. Ese orden evita que un dato faltante aparente un estado más avanzado.

### Caducidad

Para los proyectos de ley rige la Ley 13.640 y sus modificatorias:

> «Todo proyecto de ley sometido a la consideración del Congreso que no obtenga sanción en una de sus Cámaras durante el año parlamentario en que tuvo entrada en el cuerpo o en el siguiente, se tendrá por caducado. Si obtuvo sanción en alguna de ellas en el término indicado, éste se prorrogará por un año más.» (Ley 13.640, 1949, art. 1)

El programa aplica dos reglas: un proyecto sin sanción caduca al terminar el año siguiente al de su ingreso, y uno con media sanción tiene un año más. Para los demás instrumentos, la ley deja el plazo a cada Cámara. El Senado lo fijó con la resolución DR-418/91:

> «Todo proyecto de decreto, de resolución, de comunicación o de declaración, sometido a la consideración del Honorable Senado, que no obtenga sanción durante el año parlamentario en que se dio cuenta al mismo, o en el siguiente, se tendrá por caducado.» (H. Senado de la Nación, 1991, art. 1)

Es el mismo plazo que el de la ley. Si la ficha del Senado ya trae la fecha de caducidad, el programa usa esa y no la estimada.

### Vencimientos

<div class="junto" markdown="1">

La lista de vencimientos ordena los expedientes por los días que faltan para su caducidad y los colorea según ese plazo:

<figure>
<svg viewBox="0 0 640 92" width="100%" role="img" aria-label="Escala de vencimientos" font-family="Calibri, Arial, sans-serif" font-size="11">
<rect x="20" y="30" width="96" height="22" fill="#B3261E"/><rect x="116" y="30" width="288" height="22" fill="#E8A09A"/><rect x="404" y="30" width="216" height="22" fill="#E6EEF9"/>
<g fill="#fff" font-weight="700" text-anchor="middle"><text x="68" y="45">menos de 15</text></g>
<g fill="#7A1E18" text-anchor="middle"><text x="260" y="45">entre 15 y 60</text></g>
<g fill="#5A6478" text-anchor="middle"><text x="512" y="45">más de 60</text></g>
<g fill="#292F3D" text-anchor="middle"><text x="68" y="68">rojo y negrita</text><text x="260" y="68">rojo</text><text x="512" y="68">sin marca</text></g>
<g stroke="#0B3D7C" stroke-width="1.4"><path d="M64 18V30"/><path d="M233 18V30"/><path d="M523 18V30"/></g>
<g fill="#0B3D7C" text-anchor="middle" font-weight="700"><text x="64" y="14">10 días</text><text x="233" y="14">40 días</text><text x="523" y="14">90 días</text></g>
</svg>
<figcaption><b>Figura 3.</b> Un proyecto que caduca en 10 días sale en rojo y negrita; en 40, en rojo; en 90, sin marca.</figcaption>
</figure>

</div>

## Votaciones y cohesión

De cada acta de votación se toma el voto de cada senador, que figura por su nombre en el PDF, y se lo cruza con el padrón oficial para saber a qué bloque, provincia y partido pertenece. Solo cuentan las votaciones sobre el contenido del expediente: en general, en particular e insistencias.

Con eso se mide qué tan unido votó un grupo. La **cohesión** responde a esta pregunta: de los senadores del grupo que estaban presentes, ¿qué porcentaje votó igual que la mayoría del grupo? En el ejemplo hay un bloque de 10 senadores. Cada cuadrado es un senador y su color indica cómo votó; una persona estuvo ausente, así que los presentes son 9, y la opción más votada tuvo 6 votos.

<figure>
<svg viewBox="0 0 640 126" width="100%" role="img" aria-label="Ejemplo de cohesión" font-family="Calibri, Arial, sans-serif" font-size="12">
<g stroke="#1A64AB" stroke-width="1.2">
<rect x="20" y="14" width="40" height="40" rx="3" fill="#1A64AB"/><rect x="68" y="14" width="40" height="40" rx="3" fill="#1A64AB"/><rect x="116" y="14" width="40" height="40" rx="3" fill="#1A64AB"/>
<rect x="164" y="14" width="40" height="40" rx="3" fill="#1A64AB"/><rect x="212" y="14" width="40" height="40" rx="3" fill="#1A64AB"/><rect x="260" y="14" width="40" height="40" rx="3" fill="#1A64AB"/>
<rect x="320" y="14" width="40" height="40" rx="3" fill="#8FD3F4"/><rect x="368" y="14" width="40" height="40" rx="3" fill="#8FD3F4"/>
<rect x="428" y="14" width="40" height="40" rx="3" fill="#fff"/>
<rect x="488" y="14" width="40" height="40" rx="3" fill="#fff" stroke-dasharray="4 3" stroke="#9AA6B8"/></g>
<g fill="#0B3D7C" text-anchor="middle"><text x="160" y="72">6 a favor (azul oscuro)</text><text x="364" y="72">2 en contra (celeste)</text><text x="448" y="72">1 abstención</text><text x="508" y="86" fill="#5A6478">1 ausente (no cuenta)</text></g>
<text x="20" y="108" fill="#292F3D">Cohesión = opción más votada ÷ presentes = 6 ÷ 9 = <tspan font-weight="700">66,7 %</tspan>. Los otros 3 presentes votaron distinto y se listan aparte.</text>
</svg>
<figcaption><b>Figura 4.</b> Un bloque de 10 senadores.</figcaption>
</figure>

El resultado se lee así: 100 % quiere decir que todos los presentes votaron lo mismo, y cuanto más bajo, más dividido estuvo el grupo. La cuenta paso a paso está en la sección «Ecuaciones y cálculos». Quién es oficialismo y quién oposición lo define el usuario, como se explica a continuación.

### Oficialismo y oposición

El Senado no publica quién es oficialismo u oposición y el programa tampoco lo decide: cada usuario asigna una categoría (Oficialismo, Simpatizante, Oposición dialoguista, Oposición o Sin clasificar) a cada **bloque** y, si hace falta, a senadores sueltos; el ajuste de un senador manda sobre su bloque. Al comienzo solo La Libertad Avanza figura como oficialismo. El informe de votaciones calcula la cohesión de cada categoría con la ecuación (1).
## Contraste con Diputados

En los **proyectos de ley**, el programa consulta además el buscador de Diputados (`hcdn.gob.ar`), porque la ficha del Senado a veces registra tarde la media sanción, el pase o el veto.

**Cómo ubica el proyecto.** Si vino de Diputados, usa el número que da la ficha. Si es del Senado o del Poder Ejecutivo, Diputados le pone su propio número (PE-159/25 figura allí como 0065-S-2025) y nadie publica la equivalencia; entonces busca por el número del Senado escrito al modo de Diputados (S-1234/24 es 1234-S-2024), por orden del día y por número de ley, y **solo acepta un proyecto que coincida con la ficha en una orden del día o en el número de ley**. Si ninguno coincide, no afirma nada.

**Qué compara.** Giros, dictámenes, trámite y número de ley, y los artículos modificados o rechazados cuando el movimiento los nombra. Desde noviembre de 2026 el buscador no informa la cámara de cada movimiento y el programa no la adivina. **Si difieren**, manda la ficha: Diputados solo completa lo que falta, la diferencia se anota en la situación y, si los números de ley no coinciden, no se corrige ninguno y se avisa.
# Cómo se arman los informes

## Informe de sesión

El informe ordena los asuntos del **plan de labor** (el PDF del Plenario de Labor Parlamentaria, en `senado.gob.ar`, o un archivo cargado), resuelve cada orden del día a sus expedientes con la página de la orden del día y lee la ficha de cada uno. Si la sesión ya se hizo, suma la **versión taquigráfica** (VT) que publica la Dirección General de Taquígrafos en la página «busquedaTac»: se busca el enlace de la fecha de la sesión, se baja el PDF y se lo pasa a texto.

### Cómo se ubica cada asunto

El PDF trae un índice numerado y el cuerpo repite los títulos. El programa lo parte en puntos y asigna a cada asunto el que trata alguna de sus órdenes del día; si ninguna coincide, usa el título (al menos dos palabras de cuatro letras o más en común, que sean el 60 % o más de las del título más corto). Si no hay punto, no se inventa ningún dato.

### Cómo se detectan las modificaciones aprobadas en el recinto

<div class="junto" markdown="1">

Las modificaciones se leen del texto con esta regla:

<figure>
<svg viewBox="0 0 640 158" width="100%" role="img" aria-label="Detección de modificaciones" font-family="Calibri, Arial, sans-serif" font-size="11">
<defs><marker id="s" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1A64AB"/></marker></defs>
<g stroke="#1A64AB" stroke-width="1.2"><rect x="4" y="10" width="134" height="46" rx="3" fill="#E6EEF9"/><rect x="171" y="10" width="134" height="46" rx="3" fill="#E6EEF9"/><rect x="338" y="10" width="134" height="46" rx="3" fill="#E6EEF9"/><rect x="505" y="10" width="131" height="46" rx="3" fill="#E6EEF9"/>
<rect x="260" y="98" width="180" height="46" rx="3" fill="#DFF3E6" stroke="#2F8F57"/><rect x="456" y="98" width="180" height="46" rx="3" fill="#FBE9E7" stroke="#B3261E"/></g>
<g fill="none" stroke="#1A64AB" stroke-width="1.4" marker-end="url(#s)"><path d="M138,33 H169"/><path d="M305,33 H336"/><path d="M472,33 H503"/><path d="M570,56 V74 H350 V96"/><path d="M570,74 H546 V96"/></g>
<g fill="#0B3D7C" text-anchor="middle" font-weight="700"><text x="71" y="29">Versión taquigráfica</text><text x="238" y="29">Índice y puntos</text><text x="405" y="29">Punto de cada asunto</text><text x="570" y="29">Textos entre comillas</text></g>
<g fill="#292F3D" text-anchor="middle"><text x="71" y="44">(PDF de la sesión)</text><text x="238" y="44">numerados</text><text x="405" y="44">(por orden del día)</text><text x="570" y="44">de 80 caracteres o más</text>
<text x="350" y="119" font-weight="700">En negrita</text><text x="350" y="133">lo lee el Secretario o se acepta</text><text x="546" y="119" font-weight="700">No aceptadas</text><text x="546" y="133">se listan sin su texto</text></g>
</svg>
<figcaption><b>Figura 5.</b> De la versión taquigráfica a las modificaciones que figuran en negrita.</figcaption>
</figure>

1. Se buscan los textos entre comillas de **80 caracteres o más**, salvo los que siguen a «dice:» (el texto que se reemplaza).
2. Si en el tramo siguiente (hasta 900 caracteres, la próxima cita o el acta de votación) aparece un rechazo («no se acepta»), la propuesta va a **no aceptadas**, sin su texto.
3. Si no, es una **modificación aprobada** cuando la lee el Secretario o cuando la propone un senador y aparece una aceptación («se acepta», «aceptamos»).
4. El artículo sale del comienzo de la cita o del último artículo nombrado antes; si no se puede, figura como «Texto incorporado».

</div>

Cada votación sale de las actas que cita el texto («Acta N° 2»): el resultado que lee el Secretario (afirmativos, negativos, abstenciones) y lo que se votaba. La **versión revisada** no repite el dictamen: muestra solo lo modificado, en negrita, con quién lo leyó o propuso, y enlaza el dictamen para el resto.

Si la VT todavía no está publicada, el informe sale igual con el plan y las fichas y avisa que no trae votaciones ni modificaciones; al generarlo de nuevo se completa. Si no se detecta ninguna modificación, dice que la versión taquigráfica «no registra modificaciones»: es lo que el programa encontró, no una garantía, porque una modificación dicha sin texto entre comillas no se detecta. Antes de usar la versión revisada en un trámite, se verifica en la VT, cuyo enlace figura en el informe.

**Ejemplo.** En el punto de la Orden del Día 413/26, el Secretario lee un artículo de 300 caracteres: entra, «leído por Secretaría». Otra propuesta recibe «no se acepta»: figura solo como no aceptada. «Resultado: afirmativos 60, negativos 2, abstenciones cero… Acta N° 2» da la fila «en general y en particular: 60, 2, 0, acta 2».

## Informe por tema

Un **eje** es un tema guardado con nombre: palabras clave, modo («alguna» o «todas»), exclusiones y, si se quiere, una comisión asociada (con ella se piden al Senado solo los expedientes girados a esa comisión). Hay doce ejes iniciales, como Salud o Ambiente, y cada usuario puede cambiarlos.

### Cómo se decide que un expediente pertenece a un tema

Se busca **solo en el extracto**, la frase con que el Senado describe cada expediente; no se lee el texto del proyecto.

1. **Se le pide al Senado** el buscador avanzado, una vez por año y por palabra (con y sin tildes), y se descarga la planilla completa. Con el modo «todas» se pide solo la palabra más larga.
2. **Se filtra en el programa.** Sin distinguir tildes ni mayúsculas, cada palabra se busca como **comienzo de palabra**. Se aplican años, origen y tipo; se descarta todo extracto con una palabra excluida; y entra el que tenga alguna palabra («alguna») o todas («todas»). Las palabras encontradas quedan marcadas en el informe.

### Límites

- «universidad» encuentra «universidades» pero no «universitaria», por eso cada eje lista las formas que interesan. La eñe se trata como n.
- **Falsos positivos:** una palabra que sirve para otra cosa («penal» encuentra «penalización»). Para eso están las exclusiones.
- **Falsos negativos:** el extracto no usa ninguna palabra del eje, aunque el proyecto sea del tema.

El resultado es una **lista de candidatos para revisar**, no una clasificación definitiva.

<div class="junto" markdown="1">

**Ejemplo.** Eje «Consumo» (palabras «consumidor», «consumidores», «consumo»; se excluyen «consumo problemático», «consumo de sustancias» y «consumo de alcohol»), con cuatro extractos ilustrativos:

<figure>
<svg viewBox="0 0 640 140" width="100%" role="img" aria-label="Ejemplo del eje Consumo" font-family="Calibri, Arial, sans-serif" font-size="11">
<g fill="#0B3D7C" font-weight="700"><text x="6" y="16">Extracto</text><text x="372" y="16">Resultado</text></g>
<path d="M4 22H636" stroke="#9AA6B8"/>
<g fill="#292F3D"><text x="6" y="42">A. «Modifica la ley de defensa del consumidor»</text><text x="6" y="68">B. «Prevención del consumo problemático de sustancias»</text><text x="6" y="94">C. «Declara de interés el consumo de yerba mate»</text><text x="6" y="120">D. «Protege a usuarios de servicios financieros»</text></g>
<g font-weight="700"><text x="372" y="42" fill="#2F8F57">Entra: «consumidor»</text><text x="372" y="68" fill="#B3261E">Afuera: excluido «consumo problemático»</text><text x="372" y="94" fill="#2F8F57">Entra: «consumo» (falso positivo)</text><text x="372" y="120" fill="#B3261E">Afuera: ninguna palabra del eje</text></g>
</svg>
<figcaption><b>Figura 6.</b> Entran 2 de 4: C no es del tema y D, que sí lo es, queda afuera.</figcaption>
</figure>

Con el modo «todas», el eje «Transferencia de inmuebles» exige «transfiere» e «inmueble»: «Transfiérese a título gratuito un inmueble…» entra; «Autoriza la venta de un inmueble» no.

</div>

## Asuntos entrados y Resumen diario

### Asuntos entrados

La fuente es el **Diario de Asuntos Entrados (DAE) digital** del Senado, numerado por período parlamentario («84/2026»). Cada DAE trae, por asunto, la fecha de Mesa de Entradas, el expediente, los giros y el extracto.

**Qué es una novedad.** Cada revisión trae solo los DAE **posteriores al último revisado**, que el programa recuerda. La primera vez se indica una fecha de partida y se leen los DAE hacia atrás hasta pasarla. Hay un tope de 60 DAE por revisión; si se alcanza, se avisa. Los filtros por tipo, origen y palabras se aplican después y no cambian qué DAE se leyó.

**Asuntos «sin DAE».** Algunos tardan en publicarse en un DAE o no se publican (por ejemplo, copias de cortesía de mensajes de la Jefatura de Gabinete). Por eso se consulta también la búsqueda avanzada del año: los expedientes de origen S, PE y CD con número **mayor al último publicado en un DAE** se completan con su ficha y entran con DAE «Sin asignar» (hasta 120 por revisión). Cuando luego aparecen en un DAE, se listan con él.

**Ejemplo.** Si la última revisión llegó al DAE 83/2026 y hoy el último es el 86/2026, se leen el 86, el 85 y el 84. Si el mayor PE publicado en un DAE es el PE-360/26 y la búsqueda avanzada devuelve el PE-361/26, se lee su ficha y entra como «Sin asignar».

### Resumen diario

Es opcional y lo configura cada usuario. Una tarea programada de Windows corre todos los días a la hora elegida, arma el resumen y lo manda por correo, como aviso en pantalla, o ambas cosas. Tiene dos partes con la misma regla que sus informes: las **novedades de la lista de seguimiento** (solo las verdaderas; la «Primera revisión» no se informa) y los **asuntos entrados nuevos**, con los filtros del usuario. Lleva su propio registro de lo ya avisado, separado del de la ventana, así que revisar a mano no hace desaparecer novedades del correo. Los días sin novedades no se envía nada, salvo que el usuario lo pida.

## Lista de seguimiento y expedientes relacionados

La lista guarda los expedientes que el usuario quiere revisar seguido. De cada uno conserva una **foto** de su último estado conocido: situación, giros, órdenes del día, sanción, votaciones, movimientos en Diputados, reuniones, caducidad y relacionados. Al revisar, el programa arma el informe de nuevo y **compara la foto nueva con la anterior**: hay una novedad cuando algo se agregó o cambió (otra situación, un giro o un dictamen nuevo, una votación, un movimiento en Diputados, una reunión). Si falta menos de 60 días para la caducidad, se avisa en cada revisión. La primera revisión no tiene con qué compararse y queda como «Primera revisión». Si un expediente no se puede leer, se dice y se siguen los demás.

Los **expedientes relacionados** son los que se trataron junto con el que se mira. Se reconocen por siete pistas, de la más fuerte a la más débil: la misma orden del día; el dictamen que los «considera» en conjunto; la ficha o Diputados que los registran como tratados en conjunto; el dictamen, la ficha o Diputados que dicen que se los tuvo «a la vista»; la cita en las observaciones de la ficha; el temario de la misma reunión de comisión (si tiene entre dos y ocho expedientes); y la cita en el mensaje del Poder Ejecutivo. Cada relacionado se muestra con su relación más fuerte.

# Cómo se cuentan las reuniones de comisión

## Qué se cuenta como una reunión

Contar reuniones no es lo mismo que contar notas de prensa. El Senado publica una nota por cada comisión y por cada reunión, y a veces varias notas hablan de la misma reunión. Esto pasa sobre todo con las plenarias, que son reuniones de dos o más comisiones: cada comisión publica su propia nota con su propia copia de la versión taquigráfica (VT, el PDF con la transcripción), así que cuatro notas pueden corresponder a una sola reunión. También ocurre lo contrario: una nota puede traer dos VT si ese día hubo dos reuniones, y algunas notas anuncian jornadas o visitas que no son reuniones.

Por eso el programa cuenta las **versiones taquigráficas distintas**. La nota sirve para saber de qué comisión y de qué día es la reunión, y para leer su texto. Las reglas son estas:

1. Notas con la misma VT, o con copias de ella, son una sola reunión.
2. Una plenaria cuenta una vez en el total general y una vez en cada comisión que participó.
3. Dos VT del mismo día con horarios distintos son reuniones distintas.
4. Si una reunión pasa a cuarto intermedio y sigue en la misma VT, es una sola.
5. El video no se usa para identificar la reunión, porque un mismo video puede cubrir varias.
6. Las reuniones de asesores se cuentan aparte, y las jornadas y visitas se listan sin contarlas. Una reunión sin quórum se cuenta y se marca en «Observaciones».

## Ejemplo con tres comisiones

Las comisiones X, Y y Z publican cada una una nota el mismo día. X e Y hicieron una plenaria y cada una subió su copia de la VT; Z se reunió por separado. El programa lee de cada archivo la hora de apertura y la de cierre:

<figure>
<svg viewBox="0 0 640 214" width="100%" role="img" aria-label="Ejemplo de un día" font-family="Calibri, Arial, sans-serif" font-size="11">
<g stroke="#B9C8DE" stroke-width="1"><path d="M120 34V150"/><path d="M245 34V150"/><path d="M370 34V150"/><path d="M495 34V150"/><path d="M620 34V150"/></g>
<g fill="#5A6478" text-anchor="middle"><text x="120" y="28">10:00</text><text x="245" y="28">10:30</text><text x="370" y="28">11:00</text><text x="495" y="28">11:30</text><text x="620" y="28">12:00</text></g>
<g fill="#292F3D"><text x="4" y="58">Nota de X</text><text x="4" y="94">Nota de Y</text><text x="4" y="130">Nota de Z</text></g>
<g stroke="#1A64AB" stroke-width="1"><rect x="128" y="44" width="439" height="22" rx="3" fill="#1A64AB"/><rect x="128" y="80" width="439" height="22" rx="3" fill="#1A64AB"/><rect x="245" y="116" width="375" height="22" rx="3" fill="#27AAE1" stroke="#27AAE1"/></g>
<g fill="#fff" font-weight="700"><text x="138" y="59">VT A · 10:02 a 11:46</text><text x="138" y="95">VT B · 10:02 a 11:46</text><text x="255" y="131">VT C · 10:30 a 12:00</text></g>
<path d="M585 44V102" stroke="#0B3D7C" stroke-width="1.4" fill="none"/><path d="M580 44H585M580 102H585" stroke="#0B3D7C" stroke-width="1.4"/>
<text x="592" y="77" fill="#0B3D7C" font-weight="700">A = B</text>
<text x="4" y="172" fill="#292F3D">A y B abren y cierran en el mismo minuto: son copias de <tspan font-weight="700">una sola plenaria</tspan>. C es otra reunión, aunque se superponga con A y B.</text>
<text x="4" y="192" fill="#0B3D7C" font-weight="700">Total: 2 reuniones. &#160;Por comisión: X 1, Y 1, Z 1 (suman 3, porque la plenaria cuenta en X y en Y).</text>
</svg>
<figcaption><b>Figura 7.</b> Tres notas, tres archivos, dos reuniones.</figcaption>
</figure>

## Cómo se reconocen las copias

Primero se comparan los archivos. Dos VT del mismo día con la misma dirección web, o con la misma huella (un resumen del contenido, calculado con SHA-1, que es igual en archivos idénticos), son el mismo archivo. Para no descargar de más, la huella se calcula sobre los primeros 65.536 bytes y, solo si coinciden, sobre el archivo entero.

En una plenaria los archivos suelen ser distintos aunque la reunión sea la misma. Entonces se compara la hora: la de inicio figura en las dos primeras páginas («a las 10:02…») y la de cierre en las dos últimas («–Son las 11:46.»). Las horas se pasan a minutos con la ecuación (7): A y B abren en el minuto 602 y cierran en el 706, y C abre en el 630. Si el día, el inicio y el cierre coinciden, es la misma reunión.

Una nota sin VT se suma a la reunión con VT del mismo día y comisión. Una plenaria sin VT se une a la reunión de otra comisión solo si se cumplen tres condiciones: su texto nombra a esa comisión, esa comisión tuvo una sola reunión ese día y el encabezado de la VT de destino nombra a todas las comisiones de la plenaria. Si falta alguna, no se une: el programa prefiere dejar una reunión sin confirmar antes que juntar dos que no son la misma.

## Totales y criterio

El total cuenta cada reunión una vez, y cada comisión cuenta las suyas; por eso la suma por comisión da más que el total cuando hay plenarias (la cuenta está en «Ecuaciones y cálculos»). Cada fila del resultado tiene una columna «Criterio» que dice en qué se apoya: la VT es lo más firme; la noticia de la comisión o la unión por texto, algo menos; y una simple convocatoria queda «sin confirmar» y se informa aparte. Las cifras de un período concreto se publican en un documento separado, «Cifras de referencia», porque cambian cada vez que el sitio se actualiza.

![La búsqueda en masa de reuniones de comisión: filtros a la izquierda y resumen con sus conteos a la derecha (datos de ejemplo)](capturas/23_busqueda_en_masa_resultado.png)

# Validación y confiabilidad

## Validación

El conteo de reuniones es el cálculo más delicado y el que más se midió: sus reglas se contrastaron con el sitio real. Estas son las cifras, con su intervalo de confianza del 95 %, es decir, el rango en el que, con ese nivel de seguridad, está el valor verdadero:

<figure>
<svg viewBox="0 0 640 142" width="100%" role="img" aria-label="Intervalos de confianza" font-family="Calibri, Arial, sans-serif" font-size="11">
<g stroke="#B9C8DE"><path d="M200 24V112"/><path d="M290 24V112"/><path d="M380 24V112"/><path d="M470 24V112"/><path d="M560 24V112"/><path d="M620 24V112"/></g>
<g fill="#5A6478" text-anchor="middle"><text x="200" y="18">0 %</text><text x="290" y="18">25 %</text><text x="380" y="18">50 %</text><text x="470" y="18">75 %</text><text x="560" y="18">100 %</text></g>
<g fill="#292F3D"><text x="4" y="52" font-weight="700">VT que eran copias</text><text x="4" y="66" fill="#5A6478">3 de 55 = 5,5 %</text><text x="4" y="100" font-weight="700">Agendadas que figuran</text><text x="4" y="114" fill="#5A6478">24 de 26 = 92,3 %</text></g>
<g stroke="#1A64AB" stroke-width="3"><path d="M217 56H334"/><path d="M468 104H550"/></g>
<g fill="#1A64AB"><circle cx="249" cy="56" r="5"/><circle cx="531" cy="104" r="5"/></g>
<g fill="#0B3D7C"><text x="340" y="60">1,9 a 14,9 %</text><text x="360" y="108">75,9 a 97,9 %</text></g>
</svg>
<figcaption><b>Figura 9.</b> Valor medido (punto) e intervalo de Wilson al 95 % (línea).</figcaption>
</figure>

- **Copias con contenido distinto:** de 55 VT, 3 eran copias de otra reunión (5,5 %). Las 3 se detectaron por la hora y no hubo uniones falsas.
- **Horas:** en dos períodos de un mes (septiembre y octubre de 2024 y 2025), 0 pares de VT con igual inicio y cierre quedaron sin unir.
- **Cobertura:** de 26 reuniones de la agenda oficial archivada (Wayback Machine, tres copias), 24 figuraban en el conteo (92 %). Las 2 que faltan no tienen nota y pudieron suspenderse.
- **Repetibilidad y pruebas:** dos corridas seguidas sobre el mismo período dieron el mismo resultado, y hay más de 330 pruebas automáticas.

El detalle de cómo se obtuvo cada una está en el documento «Cifras de referencia».

## Qué se controla y qué hacer si un dato no cuadra

<div class="junto" markdown="1">

El programa lee páginas y PDF de otra institución, con un formato que puede cambiar y datos que a veces se cargan con demora. Por eso tiene controles, y cada uno deja una señal visible en el informe:

| Situación | Cómo se controla | Qué se ve en el informe | Qué hacer |
|---|---|---|---|
| El sitio falla o responde lento | Reintentos con esperas crecientes; los errores nunca se guardan en la caché | «Resultado incompleto» | Volver a generar el informe más tarde |
| La ficha del Senado se actualiza con demora | Se contrasta con Diputados en los proyectos de ley | Nota de contraste en la situación | Mirar las dos páginas si hay una diferencia |
| El número de ley difiere entre las dos fuentes | No se corrige ninguno | «Atención: Diputados registra la Ley X y la ficha del Senado, la Ley Y» | Verificar en las dos fuentes |
| El buscador de Diputados no responde | El informe sale sin contraste | Aviso de que no se pudo consultar | Reintentar; no implica que el proyecto no figure |
| La versión taquigráfica no está publicada | No se inventan votaciones ni modificaciones | Aviso, y la columna «Situación» | Generar de nuevo cuando se publique |
| El tema de un eje no coincide con el extracto | La lista es de candidatos; las palabras encontradas se marcan | Extractos con las palabras resaltadas | Ajustar palabras y exclusiones y revisar la lista |
| Una reunión de comisión no tiene versión taquigráfica | Se cuenta por la nota de la comisión | Columna «Criterio»; las dudosas, «sin confirmar» | Tomar «sin confirmar» como dato por confirmar |
| Una versión taquigráfica no tiene hora legible | Una plenaria podría figurar repetida | El programa avisa cuántas son | Revisar esas filas |
| El Senado cambia el formato de una página o un PDF | Las reglas de lectura validan lo que esperan encontrar | Aviso o «Resultado incompleto» en lugar de un dato dudoso | Avisar a quien mantiene el programa |

</div>

La agenda oficial es un plan: su cotejo detecta reuniones que faltan en el conteo, no duplicadas, y la muestra es chica. Tampoco existe una fuente pública de las reuniones efectivamente realizadas: el conteo es una reconstrucción con información pública, y por eso se informa con su criterio y su intervalo.

La regla general es sencilla: **ante un dato que importa, abrir el enlace de la fila y mirar la fuente**. Cada informe lo permite, y el programa prefiere decir «sin confirmar» o no afirmar antes que mostrar un dato que no puede respaldar.

## Ecuaciones y cálculos

Las cuentas que sostienen los resultados se presentan como siete ecuaciones numeradas, cada una con el significado de sus letras, el paso a paso y un ejemplo resuelto; el índice de ecuaciones está después del índice general. No hace falta saber estadística: alcanza con sumar, dividir y sacar una raíz cuadrada con la calculadora.

<div class="junto" markdown="1">

### Cohesión de un grupo

Mide qué tan unido votó un grupo de senadores. Si todos votaron lo mismo, la cohesión es 100 %.

<div class="ecuacion"><div class="f"><math display="block"><mi>C</mi><mo>=</mo><mfrac><mrow><mrow><mi>máx</mi><mo>(</mo><mi>A</mi><mo>,</mo><mi>E</mi><mo>,</mo><mi>F</mi><mo>)</mo></mrow></mrow><mrow><mi>P</mi></mrow></mfrac><mo>×</mo><mn>100</mn></math></div><div class="n">(1)</div></div>

<p class="donde">donde <b>C</b> es la cohesión (en %); <b>A</b>, <b>E</b> y <b>F</b> son las abstenciones, los votos en contra y los votos a favor del grupo (el signo «máx» toma el mayor de los tres); y <b>P</b> son los presentes (los ausentes no cuentan).</p>

</div>

**Paso a paso.** (1) Restá los ausentes para tener los presentes. (2) Contá los votos a favor, en contra y las abstenciones. (3) Quedate con el número mayor. (4) Dividilo por los presentes y pasalo a porcentaje.

**Ejemplo.** Bloque de 10 senadores, 1 ausente, 6 a favor, 2 en contra, 1 abstención: *P* = 10 − 1 = 9; *A* = 1, *E* = 2 y *F* = 6, así que máx(1, 2, 6) = 6; *C* = 6 ÷ 9 × 100 = **66,7 %**. Los otros 3 presentes votaron distinto y se listan aparte.

<div class="junto" markdown="1">

### Suma por comisión

Una plenaria es una sola reunión, pero cada comisión participante la cuenta como suya; por eso la suma de todas las comisiones supera al total.

<div class="ecuacion"><div class="f"><math display="block"><mi>S</mi><mo>=</mo><mi>T</mi><mo>+</mo><munderover><mo>∑</mo><mrow><mi>j</mi><mo>=</mo><mn>1</mn></mrow><mi>m</mi></munderover><mo>(</mo><msub><mi>k</mi><mi>j</mi></msub><mo>−</mo><mn>1</mn><mo>)</mo></math></div><div class="n">(2)</div></div>

<p class="donde">donde <b>S</b> es la suma por comisión; <b>T</b>, el total de reuniones distintas; <b>m</b>, la cantidad de plenarias; <b>k<sub>j</sub></b>, la cantidad de comisiones de la plenaria <i>j</i>; y <b>Σ</b> indica «sumá lo que sigue para todas las plenarias, de la 1 a la <i>m</i>».</p>

</div>

**Paso a paso.** (1) Contá las reuniones distintas: es *T*. (2) A cada plenaria restale 1 a su cantidad de comisiones. (3) Sumá esos resultados a *T*.

**Ejemplo.** En la figura 7 hay *T* = 2 reuniones y una plenaria con *k* = 2: *S* = 2 + (2 − 1) = **3**, igual que X 1 + Y 1 + Z 1. Que *S* supere a *T* es lo esperado.

<div class="junto" markdown="1">

### Intervalo de confianza (método de Wilson)

Cuando se revisan pocos casos, el porcentaje obtenido no es el valor exacto del total. El intervalo da dos números entre los cuales, con un 95 % de seguridad, está el valor verdadero: más ancho con pocos casos, más angosto con muchos.

<div class="grupo">
<div class="ecuacion"><div class="f"><math display="block"><mi>p</mi><mo>=</mo><mfrac><mrow><mi>x</mi></mrow><mrow><mi>n</mi></mrow></mfrac></math></div><div class="n">(3)</div></div>

<div class="ecuacion"><div class="f"><math display="block"><mi>c</mi><mo>=</mo><mfrac><mrow><mi>p</mi><mo>+</mo><mfrac><mrow><msup><mi>z</mi><mn>2</mn></msup></mrow><mrow><mn>2</mn><mi>n</mi></mrow></mfrac></mrow><mrow><mn>1</mn><mo>+</mo><mfrac><mrow><msup><mi>z</mi><mn>2</mn></msup></mrow><mrow><mi>n</mi></mrow></mfrac></mrow></mfrac></math></div><div class="n">(4)</div></div>

<div class="ecuacion"><div class="f"><math display="block"><mi>h</mi><mo>=</mo><mfrac><mrow><mi>z</mi><mo>·</mo><msqrt><mfrac><mrow><mi>p</mi><mo>(</mo><mn>1</mn><mo>−</mo><mi>p</mi><mo>)</mo></mrow><mrow><mi>n</mi></mrow></mfrac><mo>+</mo><mfrac><mrow><msup><mi>z</mi><mn>2</mn></msup></mrow><mrow><mn>4</mn><msup><mi>n</mi><mn>2</mn></msup></mrow></mfrac></msqrt></mrow><mrow><mn>1</mn><mo>+</mo><mfrac><mrow><msup><mi>z</mi><mn>2</mn></msup></mrow><mrow><mi>n</mi></mrow></mfrac></mrow></mfrac></math></div><div class="n">(5)</div></div>

<div class="ecuacion"><div class="f"><math display="block"><mi>IC</mi><mo>=</mo><mo>[</mo><mi>c</mi><mo>−</mo><mi>h</mi><mo>;</mo><mi>c</mi><mo>+</mo><mi>h</mi><mo>]</mo></math></div><div class="n">(6)</div></div>
</div>

<p class="donde">donde <b>n</b> son los casos revisados; <b>x</b>, los casos que cumplen lo que se mide; <b>p</b>, la proporción (0,055 equivale a 5,5 %); <b>z</b> = 1,96, un número fijo para el 95 %; <b>c</b> es el centro, <b>h</b> el semiancho e <b>IC</b> el intervalo de confianza. Las ecuaciones (3) a (6) son una sola cuenta en cuatro pasos.</p>

</div>

**Paso a paso.** (1) Calculá *p* con la ecuación (3). (2) Calculá *z*² ÷ *n* y sumale 1: es el divisor. (3) Calculá *c* con la (4) y *h* con la (5). (4) El intervalo es *c* − *h* hasta *c* + *h*, ecuación (6).

**Ejemplo.** De 55 VT, 3 eran copias: *n* = 55, *x* = 3. *p* = 0,0545; *z*² = 3,8416, *z*² ÷ *n* = 0,0698, divisor = 1,0698. *c* = (0,0545 + 0,0349) ÷ 1,0698 = 0,0836. *h* = 1,96 × √(0,000938 + 0,000317) ÷ 1,0698 = 0,0649. Intervalo: 0,0836 − 0,0649 = 0,0187 y 0,0836 + 0,0649 = 0,1485, es decir **entre 1,9 % y 14,9 %**. No se afirma que sean 5,5 %: la repetición real podría ser desde casi nada hasta una de cada siete VT, y por eso el programa compara también el horario.

<div class="junto" markdown="1">

### Horas en minutos

Para saber si dos reuniones abren y cierran a la vez, el programa pasa cada hora a minutos desde la medianoche.

<div class="ecuacion"><div class="f"><math display="block"><mi>m</mi><mo>=</mo><mn>60</mn><mo>×</mo><mi>H</mi><mo>+</mo><mi>M</mi></math></div><div class="n">(7)</div></div>

<p class="donde">donde <b>H</b> son las horas, <b>M</b> los minutos y <b>m</b> el resultado.</p>

</div>

**Ejemplo.** 10:02 es *m* = 60 × 10 + 2 = **602**; 11:46 es 706; 10:30 es 630. A y B coinciden (602 y 706); C no.

# Referencias

<ul class="refs">
<li>Biblioteca del Congreso de la Nación. (2022). <i>Funcionamiento parlamentario: introducción</i> (actualización mayo 2024). Dirección Servicios Legislativos.</li>
<li>H. Senado de la Nación. (1991, 13 de junio). <i>Caducidad de proyectos presentados ante el Honorable Senado</i> (Resolución DR-418/91).</li>
<li>Ley 13.640 y sus modificatorias (Leyes 23.821 de 1990 y 23.992 de 1991). Caducidad de asuntos no considerados por el Honorable Congreso. Boletín Oficial, 5 de noviembre de 1949. <a href="https://servicios.infoleg.gob.ar/infolegInternet/anexos/230000-234999/231988/texact.htm">https://servicios.infoleg.gob.ar/infolegInternet/anexos/230000-234999/231988/texact.htm</a></li>
<li>National Institute of Standards and Technology. (2015). <i>Secure hash standard (SHS)</i> (FIPS PUB 180-4). U.S. Department of Commerce. <a href="https://doi.org/10.6028/NIST.FIPS.180-4">https://doi.org/10.6028/NIST.FIPS.180-4</a></li>
<li>Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. <i>Journal of the American Statistical Association, 22</i>(158), 209-212. <a href="https://doi.org/10.1080/01621459.1927.10502953">https://doi.org/10.1080/01621459.1927.10502953</a></li>
</ul>
