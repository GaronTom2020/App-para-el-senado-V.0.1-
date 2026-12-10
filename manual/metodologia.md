<!--
Contenido de la «Metodología de cálculo». Lo compila manual/construir_metodologia.py con las convenciones de
manual/contenido.md (capítulos con «# », secciones con «## », recuadros con «!!!», figuras con ![pie](capturas/archivo.png)).
El índice de términos (página siguiente al índice general) lo arma el compilador (TERMINOS en construir_metodologia.py).
No lleva cifras de un período: esas van en «Cifras de referencia» (manual/cifras_referencia.md).
-->

# Resumen ejecutivo

El programa es una lectura automática de información pública del Senado y de Diputados: no tiene base de datos propia, no accede a nada que no esté publicado y cada fila de un informe enlaza a la página de la que sale. Para quien decide o audita, lo esencial es esto.

- **Qué es confiable.** Lo que el Senado publica y el programa copia (fichas, votos, giros, asuntos entrados) es tan confiable como la fuente. Lo que el programa deduce (la situación de un expediente, la cohesión, las novedades) vale lo que su regla, que está escrita y se puede revisar. Las reuniones de comisión son una reconstrucción, porque no existe un registro público de las realizadas.
- **Cómo se llega a un número.** Cada cifra sale de una regla que se puede rehacer a mano. El total de reuniones cuenta versiones taquigráficas distintas, no notas; la suma por comisión es ese total más una unidad por cada comisión adicional de cada plenaria; la cohesión es el voto de la mayoría del grupo dividido por los presentes; los días para un vencimiento son la fecha de caducidad menos hoy. Las ecuaciones tienen su paso a paso y un ejemplo resuelto.
- **Qué se midió.** El conteo de reuniones se contrastó con el sitio real: de 55 versiones taquigráficas, 3 eran copias de otra reunión (5,5 %; con 95 % de seguridad, entre 1,9 % y 14,9 %) y las 3 se detectaron por la hora; de 26 reuniones de la agenda oficial, 24 figuraban en el conteo (92 %). Dos corridas seguidas dan el mismo resultado y hay más de 330 pruebas automáticas.
- **Dónde conviene verificar.** Las modificaciones aprobadas en el recinto se leen de un texto y no cubren lo dicho sin comillas; los expedientes de un tema son candidatos, porque se busca solo en el extracto; y el contraste con Diputados solo se usa cuando coincide con la ficha en un dato oficial. En los tres casos, el enlace de la fila lleva a la fuente.
- **Qué depende de quien lo usa.** Quién es oficialismo u oposición, qué palabras forman un eje y qué filtros lleva el Resumen diario los define cada usuario, por lo que esos resultados no son comparables entre usuarios.
- **Cómo actúa ante una falla.** Si el sitio no responde, el informe lo declara («Resultado incompleto»); si una fuente no alcanza, marca el dato «sin confirmar» o no lo afirma, antes que inventarlo.
- **Qué riesgo tiene.** Depende del formato de las páginas y los PDF del Senado: si lo cambian, una regla de lectura puede dejar de funcionar. El programa avisa cuando algo no se pudo leer, pero requiere mantenimiento.

Los informes no son un registro oficial: ante un trámite, el dato se verifica en la fuente. Las cifras de un período se publican aparte, en «Cifras de referencia».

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

<div class="junto" markdown="1">

<figure>
<svg viewBox="0 0 640 96" width="100%" role="img" aria-label="Orden de las reglas de situación" font-family="Calibri, Arial, sans-serif" font-size="11">
<defs><marker id="q" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1A64AB"/></marker></defs>
<g stroke="#1A64AB" stroke-width="1.2" fill="#E6EEF9"><rect x="4" y="8" width="98" height="50" rx="3"/><rect x="111" y="8" width="98" height="50" rx="3"/><rect x="218" y="8" width="98" height="50" rx="3"/><rect x="325" y="8" width="98" height="50" rx="3"/><rect x="432" y="8" width="98" height="50" rx="3"/><rect x="539" y="8" width="97" height="50" rx="3"/></g>
<g fill="none" stroke="#1A64AB" stroke-width="1.4" marker-end="url(#q)"><path d="M102,33 H109"/><path d="M209,33 H216"/><path d="M316,33 H323"/><path d="M423,33 H430"/><path d="M530,33 H537"/></g>
<g fill="#5A6478" text-anchor="middle"><text x="53" y="21">1.º</text><text x="160" y="21">2.º</text><text x="267" y="21">3.º</text><text x="374" y="21">4.º</text><text x="481" y="21">5.º</text><text x="587" y="21">6.º</text></g>
<g fill="#0B3D7C" text-anchor="middle" font-weight="700"><text x="53" y="36">Sancionado</text><text x="160" y="36">Aprobado o</text><text x="267" y="36">Votación aún</text><text x="374" y="36">Caducado o</text><text x="481" y="36">En comisión</text><text x="587" y="36">Con dictamen</text></g>
<g fill="#292F3D" text-anchor="middle"><text x="53" y="50">como ley</text><text x="160" y="50">rechazado</text><text x="267" y="50">no registrada</text><text x="374" y="50">archivado</text></g>
<text x="4" y="84" fill="#292F3D">Se prueban en este orden y <tspan font-weight="700">gana la primera que se cumple</tspan>: un dato faltante nunca aparenta un estado más avanzado.</text>
</svg>
<figcaption><b>Figura 3.</b> Orden en que se prueban las reglas de situación.</figcaption>
</figure>

</div>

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
<figcaption><b>Figura 4.</b> Un proyecto que caduca en 10 días sale en rojo y negrita; en 40, en rojo; en 90, sin marca.</figcaption>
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
<figcaption><b>Figura 5.</b> Un bloque de 10 senadores.</figcaption>
</figure>

El resultado se lee así: 100 % quiere decir que todos los presentes votaron lo mismo, y cuanto más bajo, más dividido estuvo el grupo. La cuenta paso a paso está en la sección «Ecuaciones y cálculos». Quién es oficialismo y quién oposición lo define el usuario, como se explica a continuación.

<div class="junto" markdown="1">

### Oficialismo y oposición

El Senado no publica quién es oficialismo u oposición y el programa tampoco lo decide: cada usuario asigna una categoría (Oficialismo, Simpatizante, Oposición dialoguista, Oposición o Sin clasificar) a cada **bloque** y, si hace falta, a senadores sueltos, cuyo ajuste manda sobre el bloque. Al comienzo solo La Libertad Avanza figura como oficialismo. La cohesión de cada categoría se calcula con la ecuación (1).

</div>

## Contraste con Diputados

En los **proyectos de ley**, el programa consulta además el buscador de Diputados (`hcdn.gob.ar`), porque la ficha del Senado a veces registra tarde la media sanción, el pase o el veto.

**Cómo ubica el proyecto.** Si vino de Diputados, usa el número que da la ficha. Si es del Senado o del Poder Ejecutivo, Diputados le pone su propio número (PE-159/25 figura allí como 0065-S-2025) y nadie publica la equivalencia; entonces busca por el número del Senado escrito al modo de Diputados (S-1234/24 es 1234-S-2024), por orden del día y por número de ley, y **solo acepta un proyecto que coincida con la ficha en una orden del día o en el número de ley**. Si ninguno coincide, no afirma nada.

<div class="junto" markdown="1">

<figure>
<svg viewBox="0 0 640 150" width="100%" role="img" aria-label="Cómo se acepta un proyecto de Diputados" font-family="Calibri, Arial, sans-serif" font-size="11">
<defs><marker id="d" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1A64AB"/></marker></defs>
<g stroke="#1A64AB" stroke-width="1.2"><rect x="4" y="8" width="180" height="46" rx="3" fill="#E6EEF9"/><rect x="230" y="8" width="180" height="46" rx="3" fill="#E6EEF9"/><rect x="456" y="8" width="180" height="46" rx="3" fill="#E6EEF9"/>
<rect x="230" y="96" width="180" height="46" rx="3" fill="#DFF3E6" stroke="#2F8F57"/><rect x="456" y="96" width="180" height="46" rx="3" fill="#FBE9E7" stroke="#B3261E"/></g>
<g fill="none" stroke="#1A64AB" stroke-width="1.4" marker-end="url(#d)"><path d="M184,31 H228"/><path d="M410,31 H454"/><path d="M546,54 V94"/><path d="M546,74 H320 V94"/></g>
<g fill="#0B3D7C" text-anchor="middle" font-weight="700"><text x="94" y="27">Ficha del Senado</text><text x="320" y="27">Buscador de Diputados</text><text x="546" y="27">¿Coincide con la ficha?</text><text x="320" y="115">Sí: se usa</text><text x="546" y="115">No: no se usa</text></g>
<g fill="#292F3D" text-anchor="middle"><text x="94" y="42">órdenes del día y ley</text><text x="320" y="42">por número, OD y ley</text><text x="546" y="42">una OD o el número de ley</text><text x="320" y="129">la ficha manda; la diferencia se anota</text><text x="546" y="129">no se afirma nada</text></g>
</svg>
<figcaption><b>Figura 6.</b> Un proyecto de Diputados se acepta solo si coincide con la ficha en un dato oficial.</figcaption>
</figure>

</div>

**Qué compara.** Giros, dictámenes, trámite y número de ley, y los artículos modificados o rechazados cuando el movimiento los nombra. Desde noviembre de 2026 el buscador no informa la cámara de cada movimiento y el programa no la adivina. **Si difieren**, manda la ficha: Diputados solo completa lo que falta, la diferencia se anota en la situación y, si los números de ley no coinciden, no se corrige ninguno y se avisa.
# Cómo se arman los informes

## Informe de sesión

El informe ordena los asuntos del **plan de labor** (el PDF del Plenario de Labor Parlamentaria, en `senado.gob.ar`, o un archivo cargado), resuelve cada orden del día a sus expedientes y lee la ficha de cada uno. Si la sesión ya se hizo, suma la **versión taquigráfica** (VT) que publica la Dirección General de Taquígrafos en la página «busquedaTac»: se busca el enlace de la fecha de la sesión y se pasa el PDF a texto.

### Cómo se ubica cada asunto

El PDF trae un índice numerado. El programa lo parte en puntos y asigna a cada asunto el que trata alguna de sus órdenes del día; si ninguna coincide, usa el título (al menos dos palabras de cuatro letras o más en común, el 60 % o más de las del título más corto). Si no hay punto, no se inventa ningún dato.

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
<figcaption><b>Figura 7.</b> De la versión taquigráfica a las modificaciones que figuran en negrita.</figcaption>
</figure>

1. Se buscan los textos entre comillas de **80 caracteres o más**, salvo los que siguen a «dice:» (el texto que se reemplaza).
2. Si en el tramo siguiente (hasta 900 caracteres, la próxima cita o el acta de votación) aparece un rechazo («no se acepta»), la propuesta va a **no aceptadas**, sin su texto.
3. Si no, es una **modificación aprobada** cuando la lee el Secretario o cuando la propone un senador y aparece una aceptación («se acepta», «aceptamos»).
4. El artículo sale del comienzo de la cita o del último artículo nombrado antes; si no se puede, figura como «Texto incorporado».

</div>

Cada votación sale de las actas que cita el texto («Acta N° 2»): el resultado que lee el Secretario (afirmativos, negativos, abstenciones) y lo que se votaba. La **versión revisada** no repite el dictamen: muestra solo lo modificado, en negrita, con quién lo leyó o propuso, y enlaza el dictamen para el resto.

Si la VT todavía no está publicada, el informe sale con el plan y las fichas y avisa que no trae votaciones ni modificaciones; al generarlo de nuevo se completa. «No registra modificaciones» significa que el programa no encontró ninguna, no que no las hubo: una modificación dicha sin texto entre comillas no se detecta. Antes de usar la versión revisada en un trámite, se verifica en la VT, cuyo enlace figura en el informe.

**Ejemplo.** En el punto de la Orden del Día 413/26, el Secretario lee un artículo de 300 caracteres: entra, «leído por Secretaría». Otra propuesta recibe «no se acepta»: figura solo como no aceptada. «Resultado: afirmativos 60, negativos 2, abstenciones cero… Acta N° 2» da la fila «en general y en particular: 60, 2, 0, acta 2».

## Informe por tema

Un **eje** es un tema guardado con nombre: palabras clave, modo («alguna» o «todas»), exclusiones y, si se quiere, una comisión asociada (con ella se piden al Senado solo los expedientes girados a esa comisión). Hay doce ejes iniciales, como Salud o Ambiente, y cada usuario puede cambiarlos.

### Cómo se decide que un expediente pertenece a un tema

Se busca **solo en el extracto**, la frase con que el Senado describe cada expediente; no se lee el texto del proyecto.

1. **Se le pide al Senado** el buscador avanzado, una vez por año y por palabra (con y sin tildes), y se descarga la planilla completa. Con el modo «todas» se pide solo la palabra más larga.
2. **Se filtra en el programa.** Sin distinguir tildes ni mayúsculas, cada palabra se busca como **comienzo de palabra**. Se aplican años, origen y tipo; se descarta todo extracto con una palabra excluida; y entra el que tenga alguna palabra («alguna») o todas («todas»). Las palabras encontradas quedan marcadas en el informe.

<div class="junto" markdown="1">

**Ejemplo.** Eje «Consumo» (palabras «consumidor», «consumidores», «consumo»; se excluyen «consumo problemático», «consumo de sustancias» y «consumo de alcohol»), con cuatro extractos ilustrativos:

<figure>
<svg viewBox="0 0 640 140" width="100%" role="img" aria-label="Ejemplo del eje Consumo" font-family="Calibri, Arial, sans-serif" font-size="11">
<g fill="#0B3D7C" font-weight="700"><text x="6" y="16">Extracto</text><text x="372" y="16">Resultado</text></g>
<path d="M4 22H636" stroke="#9AA6B8"/>
<g fill="#292F3D"><text x="6" y="42">A. «Modifica la ley de defensa del consumidor»</text><text x="6" y="68">B. «Prevención del consumo problemático de sustancias»</text><text x="6" y="94">C. «Declara de interés el consumo de yerba mate»</text><text x="6" y="120">D. «Protege a usuarios de servicios financieros»</text></g>
<g font-weight="700"><text x="372" y="42" fill="#2F8F57">Entra: «consumidor»</text><text x="372" y="68" fill="#B3261E">Afuera: excluido «consumo problemático»</text><text x="372" y="94" fill="#2F8F57">Entra: «consumo» (falso positivo)</text><text x="372" y="120" fill="#B3261E">Afuera: ninguna palabra del eje</text></g>
</svg>
<figcaption><b>Figura 8.</b> Entran 2 de 4: C no es del tema y D, que sí lo es, queda afuera.</figcaption>
</figure>

Con el modo «todas», el eje «Transferencia de inmuebles» exige «transfiere» e «inmueble»: «Transfiérese a título gratuito un inmueble…» entra; «Autoriza la venta de un inmueble» no.

</div>

<div class="junto" markdown="1">

### Límites

- «universidad» encuentra «universidades» pero no «universitaria»: cada eje lista las formas que interesan.
- **Falsos positivos:** la palabra sirve para otra cosa («penal» encuentra «penalización»). Para eso están las exclusiones.
- **Falsos negativos:** el extracto no usa ninguna palabra del eje, aunque el proyecto sea del tema.

El resultado es una **lista de candidatos para revisar**, no una clasificación definitiva.

</div>


## Asuntos entrados y Resumen diario

### Asuntos entrados

La fuente es el **Diario de Asuntos Entrados (DAE) digital** del Senado, numerado por período parlamentario («84/2026»). Cada DAE trae, por asunto, la fecha de Mesa de Entradas, el expediente, los giros y el extracto.

**Qué es una novedad.** Cada revisión trae solo los DAE **posteriores al último revisado**, que el programa recuerda. La primera vez se indica una fecha de partida y se leen los DAE hacia atrás hasta pasarla (tope: 60 por revisión, con aviso). Los filtros por tipo, origen y palabras se aplican después.

**Asuntos «sin DAE».** Algunos tardan en publicarse en un DAE o no se publican nunca (por ejemplo, copias de cortesía de mensajes de la Jefatura de Gabinete). Por eso se consulta también la búsqueda avanzada del año: los expedientes de origen S, PE y CD con número **mayor al último publicado en un DAE** se completan con su ficha y entran como «Sin asignar» (hasta 120 por revisión).

<div class="junto" markdown="1">

**Ejemplo.** La última revisión llegó al DAE 83/2026 y hoy el último publicado es el 86/2026:

<figure>
<svg viewBox="0 0 640 124" width="100%" role="img" aria-label="Ejemplo de asuntos entrados" font-family="Calibri, Arial, sans-serif" font-size="11">
<g stroke-width="1.2"><rect x="4" y="8" width="146" height="42" rx="3" fill="#EEF1F6" stroke="#9AA6B8"/><rect x="166" y="8" width="146" height="42" rx="3" fill="#E6EEF9" stroke="#1A64AB"/><rect x="328" y="8" width="146" height="42" rx="3" fill="#E6EEF9" stroke="#1A64AB"/><rect x="490" y="8" width="146" height="42" rx="3" fill="#E6EEF9" stroke="#1A64AB"/>
<rect x="4" y="78" width="632" height="38" rx="3" fill="#FFF6E0" stroke="#E0A030"/></g>
<g fill="#0B3D7C" text-anchor="middle" font-weight="700"><text x="77" y="27">DAE 83/2026</text><text x="239" y="27">DAE 84/2026</text><text x="401" y="27">DAE 85/2026</text><text x="563" y="27">DAE 86/2026</text></g>
<g fill="#292F3D" text-anchor="middle"><text x="77" y="41">ya revisado</text><text x="239" y="41">se lee</text><text x="401" y="41">se lee</text><text x="563" y="41">se lee</text></g>
<text x="12" y="94" fill="#292F3D"><tspan font-weight="700">Sin DAE:</tspan> el PE-361/26 supera al último PE publicado en un DAE (el PE-360/26).</text>
<text x="12" y="108" fill="#292F3D">Se lee su ficha y entra como «Sin asignar».</text>
</svg>
<figcaption><b>Figura 9.</b> Qué se lee en una revisión de asuntos entrados (números de ejemplo).</figcaption>
</figure>

</div>

<div class="junto" markdown="1">

### Resumen diario

Es opcional y lo configura cada usuario: una tarea programada de Windows lo arma todos los días a la hora elegida y lo manda por correo, como aviso en pantalla, o ambas cosas. Reúne las **novedades de la lista de seguimiento** y los **asuntos entrados nuevos** (con los filtros del usuario), con la misma regla que sus informes. Lleva su propio registro de lo ya avisado, así que revisar a mano en la ventana no hace desaparecer novedades del correo. Los días sin novedades no se envía nada, salvo que el usuario lo pida.

</div>

<div class="junto" markdown="1">

## Lista de seguimiento y expedientes relacionados

La lista guarda los expedientes que el usuario quiere revisar seguido. De cada uno conserva una **foto** de su último estado conocido: situación, giros, órdenes del día, sanción, votaciones, movimientos en Diputados, reuniones, caducidad y relacionados. Al revisar, el programa arma el informe de nuevo y **compara la foto nueva con la anterior**: hay una novedad cuando algo se agregó o cambió (otra situación, un giro o un dictamen nuevo, una votación, un movimiento en Diputados, una reunión). Si falta menos de 60 días para la caducidad, se avisa en cada revisión. La primera revisión no tiene con qué compararse y no cuenta como novedad.

<figure>
<svg viewBox="0 0 640 112" width="100%" role="img" aria-label="Comparación de fotos" font-family="Calibri, Arial, sans-serif" font-size="11">
<defs><marker id="g" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#1A64AB"/></marker></defs>
<g stroke-width="1.2"><rect x="4" y="8" width="190" height="92" rx="3" fill="#EEF1F6" stroke="#9AA6B8"/><rect x="214" y="8" width="190" height="92" rx="3" fill="#E6EEF9" stroke="#1A64AB"/><rect x="446" y="8" width="190" height="92" rx="3" fill="#DFF3E6" stroke="#2F8F57"/></g>
<path d="M404,54 H444" stroke="#1A64AB" stroke-width="1.4" fill="none" marker-end="url(#g)"/>
<g fill="#0B3D7C" font-weight="700"><text x="14" y="26">Foto anterior</text><text x="224" y="26">Foto nueva</text><text x="456" y="26">Novedades</text></g>
<g fill="#292F3D"><text x="14" y="46">Situación: En comisión</text><text x="14" y="62">Giros: 2</text><text x="14" y="78">Órdenes del día: ninguna</text>
<text x="224" y="46">Situación: Con dictamen</text><text x="224" y="62">Giros: 2</text><text x="224" y="78">Órdenes del día: 413/26</text>
<text x="456" y="46">Cambió la situación</text><text x="456" y="62">Dictamen nuevo: OD 413/26</text><text x="456" y="78" fill="#5A6478">Giros: sin cambios (no se informa)</text></g>
<text x="404" y="46" fill="#5A6478" text-anchor="end">se compara</text>
</svg>
<figcaption><b>Figura 10.</b> Cada revisión se compara con la foto anterior: solo lo que cambió es novedad (valores de ejemplo).</figcaption>
</figure>

</div>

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
<figcaption><b>Figura 11.</b> Tres notas, tres archivos, dos reuniones.</figcaption>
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
<figcaption><b>Figura 13.</b> Valor medido (punto) e intervalo de Wilson al 95 % (línea).</figcaption>
</figure>

- **Copias con contenido distinto:** de 55 VT, 3 eran copias de otra reunión (5,5 %). Las 3 se detectaron por la hora y no hubo uniones falsas.
- **Horas:** en dos períodos de un mes (septiembre y octubre de 2024 y 2025), 0 pares de VT con igual inicio y cierre quedaron sin unir.
- **Cobertura:** de 26 reuniones de la agenda oficial archivada (Wayback Machine, tres copias), 24 figuraban en el conteo (92 %). Las 2 que faltan no tienen nota y pudieron suspenderse.
- **Repetibilidad y pruebas:** dos corridas seguidas sobre el mismo período dieron el mismo resultado, y hay más de 330 pruebas automáticas.

El detalle de cómo se obtuvo cada una está en el documento «Cifras de referencia».

Cuando el sitio falla, el informe lo dice («Resultado incompleto») y un error nunca se guarda como si fuera un dato. Cuando una fuente no alcanza (una versión taquigráfica todavía no publicada, un proyecto que Diputados no confirma, una reunión sin versión taquigráfica o con la hora ilegible), el programa avisa, la marca «sin confirmar» o no afirma nada, antes que inventar. Si el Senado cambia el formato de una página, las reglas de lectura lo detectan y también se avisa. Dos límites del conteo: la agenda oficial es un plan, así que detecta reuniones que faltan pero no duplicadas, y no existe una fuente pública de las reuniones realizadas, por lo que el conteo es una reconstrucción.

Ante un dato que importa, conviene abrir el enlace de la fila y verificarlo en la fuente.

## Ecuaciones y cálculos

Las cuentas que sostienen los resultados se presentan como siete ecuaciones numeradas, cada una con el significado de sus letras, el paso a paso y un ejemplo resuelto; el índice de ecuaciones está después del índice general. No hace falta saber estadística: alcanza con sumar, dividir y sacar una raíz cuadrada con la calculadora.

<div class="junto" markdown="1">

### Cohesión de un grupo

Mide qué tan unido votó un grupo de senadores. Si todos votaron lo mismo, la cohesión es 100 %.

<div class="ecuacion"><div class="f">{{tex: C = \dfrac{\mathrm{m\acute{a}x}(A,\,E,\,F)}{P} \times 100 }}</div><div class="n">(1)</div></div>
<div class="donde"><span class="w">Donde</span><dl><dt>C</dt><dd>cohesión, en %</dd><dt>A, E, F</dt><dd>abstenciones, votos en contra y votos a favor del grupo</dd><dt>máx</dt><dd>toma el mayor de los tres</dd><dt>P</dt><dd>presentes; los ausentes no cuentan</dd></dl></div>

</div>

**Paso a paso.** a) Restá los ausentes para tener los presentes. b) Contá los votos a favor, en contra y las abstenciones. c) Quedate con el número mayor. d) Dividilo por los presentes y pasalo a porcentaje.

**Ejemplo.** Bloque de 10 senadores, 1 ausente, 6 a favor, 2 en contra, 1 abstención: *P* = 10 − 1 = 9; *A* = 1, *E* = 2 y *F* = 6, así que máx(1, 2, 6) = 6; *C* = 6 ÷ 9 × 100 = **66,7 %**. Los otros 3 presentes votaron distinto y se listan aparte.

<div class="junto" markdown="1">

### Suma por comisión

Una plenaria es una sola reunión, pero cada comisión participante la cuenta como suya; por eso la suma de todas las comisiones supera al total.

<div class="ecuacion"><div class="f">{{tex: S = T + \sum_{j=1}^{m}\left(k_j - 1\right) }}</div><div class="n">(2)</div></div>
<div class="donde"><span class="w">Donde</span><dl><dt>S</dt><dd>suma por comisión</dd><dt>T</dt><dd>total de reuniones distintas</dd><dt>m</dt><dd>cantidad de plenarias</dd><dt>k<sub>j</sub></dt><dd>cantidad de comisiones de la plenaria <i>j</i></dd><dt>Σ</dt><dd>«sumá lo que sigue para todas las plenarias, de la 1 a la <i>m</i>»</dd></dl></div>

</div>

**Paso a paso.** a) Contá las reuniones distintas: es *T*. b) A cada plenaria restale 1 a su cantidad de comisiones. c) Sumá esos resultados a *T*.

**Ejemplo.** En la figura 11 hay *T* = 2 reuniones y una plenaria con *k* = 2: *S* = 2 + (2 − 1) = **3**, igual que X 1 + Y 1 + Z 1. Que *S* supere a *T* es lo esperado.

<div class="junto" markdown="1">

### Intervalo de confianza (método de Wilson)

Con pocos casos, el porcentaje obtenido no es el valor exacto. El intervalo da dos números entre los cuales, con un 95 % de seguridad, está el valor verdadero.

<div class="grupo">
<div class="ecuacion"><div class="f">{{tex: p = \dfrac{x}{n} }}</div><div class="n">(3)</div></div>
<div class="ecuacion"><div class="f">{{tex: c = \dfrac{p + \dfrac{z^2}{2n}}{1 + \dfrac{z^2}{n}} }}</div><div class="n">(4)</div></div>
<div class="ecuacion"><div class="f">{{tex: h = \dfrac{z\,\sqrt{\dfrac{p\,(1-p)}{n} + \dfrac{z^2}{4n^2}}}{1 + \dfrac{z^2}{n}} }}</div><div class="n">(5)</div></div>
<div class="ecuacion"><div class="f">{{tex: \mathrm{IC} = \left[\,c - h\,;\ c + h\,\right] }}</div><div class="n">(6)</div></div>
</div>
<div class="donde"><span class="w">Donde</span><dl><dt>n</dt><dd>casos revisados</dd><dt>x</dt><dd>casos que cumplen lo que se mide</dd><dt>p</dt><dd>proporción (0,055 equivale a 5,5 %)</dd><dt>z</dt><dd>1,96, número fijo para el 95 %</dd><dt>c</dt><dd>centro del intervalo</dd><dt>h</dt><dd>semiancho del intervalo</dd><dt>IC</dt><dd>intervalo de confianza</dd></dl></div>

</div>

**Paso a paso.** a) Calculá *p* con la ecuación (3). b) Calculá *z*² ÷ *n* y sumale 1: es el divisor. c) Calculá *c* con la ecuación (4) y *h* con la (5). d) El intervalo va de *c* − *h* a *c* + *h*, como indica la (6).

**Ejemplo.** De 55 VT, 3 eran copias: *n* = 55, *x* = 3. *p* = 0,0545; *z*² = 3,8416, *z*² ÷ *n* = 0,0698, divisor = 1,0698. *c* = (0,0545 + 0,0349) ÷ 1,0698 = 0,0836. *h* = 1,96 × √(0,000938 + 0,000317) ÷ 1,0698 = 0,0649. Intervalo: 0,0836 − 0,0649 = 0,0187 y 0,0836 + 0,0649 = 0,1485, es decir **entre 1,9 % y 14,9 %**. No se afirma que sean 5,5 %: por eso el programa compara también el horario.

<div class="junto" markdown="1">

### Horas en minutos

Para saber si dos reuniones abren y cierran a la vez, el programa pasa cada hora a minutos desde la medianoche.

<div class="ecuacion"><div class="f">{{tex: m = 60 \times H + M }}</div><div class="n">(7)</div></div>
<div class="donde"><span class="w">Donde</span><dl><dt>H</dt><dd>horas</dd><dt>M</dt><dd>minutos</dd><dt>m</dt><dd>resultado, en minutos desde la medianoche</dd></dl></div>

**Ejemplo.** 10:02 es *m* = 60 × 10 + 2 = **602**; 11:46 es 706; 10:30 es 630. A y B coinciden (602 y 706); C no.

</div>


# Referencias

<ul class="refs">
<li>Biblioteca del Congreso de la Nación. (2022). <i>Funcionamiento parlamentario: introducción</i> (actualización mayo 2024). Dirección Servicios Legislativos.</li>
<li>H. Senado de la Nación. (1991, 13 de junio). <i>Caducidad de proyectos presentados ante el Honorable Senado</i> (Resolución DR-418/91).</li>
<li>Ley 13.640 y sus modificatorias (Leyes 23.821 de 1990 y 23.992 de 1991). Caducidad de asuntos no considerados por el Honorable Congreso. Boletín Oficial, 5 de noviembre de 1949. <a href="https://servicios.infoleg.gob.ar/infolegInternet/anexos/230000-234999/231988/texact.htm">https://servicios.infoleg.gob.ar/infolegInternet/anexos/230000-234999/231988/texact.htm</a></li>
<li>National Institute of Standards and Technology. (2015). <i>Secure hash standard (SHS)</i> (FIPS PUB 180-4). U.S. Department of Commerce. <a href="https://doi.org/10.6028/NIST.FIPS.180-4">https://doi.org/10.6028/NIST.FIPS.180-4</a></li>
<li>Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. <i>Journal of the American Statistical Association, 22</i>(158), 209-212. <a href="https://doi.org/10.1080/01621459.1927.10502953">https://doi.org/10.1080/01621459.1927.10502953</a></li>
</ul>
