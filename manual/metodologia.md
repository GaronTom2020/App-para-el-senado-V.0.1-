<!--
Contenido de la «Metodología de cálculo». Lo compila manual/construir_metodologia.py con las convenciones de
manual/contenido.md (capítulos con «# », secciones con «## », recuadros con «!!!», figuras con ![pie](capturas/archivo.png)).
El índice de términos (página siguiente al índice general) lo arma el compilador (TERMINOS en construir_metodologia.py).
No lleva cifras de un período: esas van en «Cifras de referencia» (manual/cifras_referencia.md).
-->

# Alcance y objetivo

## Para qué sirve este documento

El programa entrega informes con datos que no siempre figuran así en el sitio del Senado: situaciones deducidas, totales, cohesiones, novedades. Este documento explica, para cada uno, **de dónde sale** (la página o el PDF oficial de `senado.gob.ar` o `hcdn.gob.ar`), **qué regla se le aplica** y **cuánta confianza merece**. Con eso, quien lee un informe puede comprobar un dato en su fuente y entender por qué el programa dice lo que dice, sin leer el código.

## A quién le habla

A quien usa los informes en su trabajo: equipos de comisión, asesores y áreas que siguen expedientes. No hace falta saber programación ni estadística; las pocas cuentas que hay están explicadas paso a paso en la sección «Ecuaciones y cálculos».

## Qué no cubre

- **El uso del programa.** Cómo se instala, qué botón se aprieta y cómo se actualiza está en el Manual de usuario.
- **Las cifras de un período.** Cambian cada vez que el sitio se actualiza y se publican aparte, en «Cifras de referencia».
- **Un registro oficial.** Los informes son una lectura automática de información pública, no un documento del Senado: ante un trámite oficial, el dato se verifica en la fuente, cuyo enlace figura en cada fila.
- **Juicios políticos.** El programa no decide quién es oficialismo ni oposición, ni qué proyectos pertenecen a un tema por su contenido: aplica los criterios que fija cada usuario o las palabras que se le indican.

## Cómo está organizado

El capítulo «Cómo funciona el programa» explica de dónde saca los datos y cómo los pide. «Los datos de un vistazo» resume en una tabla cada dato, su clase, su fuente y su confiabilidad. Los capítulos siguientes describen las reglas, una por una: primero las que se aplican a un expediente, después las de cada informe y, por último, el conteo de reuniones de comisión. Cierra el documento el capítulo de validación, con lo que se controla y qué hacer ante un dato dudoso, las ecuaciones y las referencias.

El número de edición figura en la portada y en el pie de cada página. Sube cuando cambia una regla, un cálculo o una validación, y no con cada versión del programa.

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


# Los datos de un vistazo

## Cada dato, su fuente y su confiabilidad

La tabla lista lo que muestra el programa. «Clase» es la de la Figura 1; «Fuente» es la página o el PDF oficial de donde sale; «Regla» remite a la sección que la explica. La confiabilidad dice qué tan firme es el dato y cuándo conviene verificarlo.

| Dato | Clase | Fuente oficial | Regla | Confiabilidad |
|---|---|---|---|---|
| Extracto, autores, giros, fechas y órdenes del día de un expediente | Oficial | Ficha del expediente (`senado.gob.ar`, «verExp») | Se copian sin cambios | Alta: un error estaría en la fuente |
| Situación (en comisión, con dictamen, sancionado…) | Derivada | Ficha; en proyectos de ley, también `hcdn.gob.ar` | Primera regla que se cumple, en orden fijo | Media a alta: tan buena como la regla |
| Caducidad y días para el vencimiento | Derivada (oficial si la ficha trae la fecha) | Ficha; Ley 13.640; DR-418/91 | Fin del año parlamentario siguiente, más un año si hay media sanción | Media: es una estimación si la ficha no la registra |
| Voto de cada senador | Oficial | Actas de votación (PDF, `senado.gob.ar/votaciones`) | Se copia el voto de cada nombre | Alta |
| Bloque, provincia y partido de cada senador | Oficial | Padrón de senadores (`senado.gob.ar`) | Cruce por nombre | Alta; un nombre que no cruza se marca |
| Cohesión de un grupo | Derivada | Actas y padrón | Ecuación (1) | Alta si el cruce está completo |
| Oficialismo, oposición | Definida por el usuario | No es un dato oficial | Lo que cada usuario asigna a bloques y senadores | No comparable entre usuarios |
| Contraste con Diputados | Oficial (otra fuente) | Buscador de proyectos de `hcdn.gob.ar` | Se acepta si coincide con la ficha en una orden del día o en el número de ley | Media a alta; solo para proyectos de ley |
| Votaciones y modificaciones del recinto | Derivada de un texto | Versión taquigráfica (`senado.gob.ar`, «busquedaTac») | Lectura automática del PDF | Media: se verifica en la fuente |
| Expedientes de un tema | Derivada | Buscador avanzado del Senado (extracto) | Palabras clave de un eje | Media: puede haber falsos positivos y negativos |
| Asuntos entrados | Oficial; los «sin DAE» son derivados | Diario de Asuntos Entrados (`senado.gob.ar`, «DAEDIGITAL») y fichas | Se toman los DAE posteriores al último revisado | Alta en los DAE; media en los «sin DAE» |
| Novedades del seguimiento y del Resumen diario | Derivada | Ficha, Diputados, notas de comisión | Diferencia con la «foto» de la revisión anterior | Alta para cada cambio; depende de la revisión previa |
| Expedientes relacionados | Derivada | Orden del día, dictamen (PDF), ficha, Diputados, notas de comisión | Clases de relación, de la más fuerte a la más débil | Media: la más débil es «citado» |
| Cantidad de reuniones de comisión | Contabilizada | Notas y versiones taquigráficas de las comisiones | Se cuentan versiones taquigráficas distintas | Media a alta, con intervalo de confianza |

La clase y la confiabilidad no se mezclan: un dato oficial puede estar incompleto en la fuente, y uno derivado puede ser muy firme si su regla es simple. Por eso cada informe lleva, junto al dato, el enlace a la página de la que sale.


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

El Senado no publica quién es oficialismo u oposición, y el programa tampoco lo decide. Cada usuario asigna una categoría a cada **bloque** y, si hace falta, a **senadores sueltos**: Oficialismo, Simpatizante (dialoguista que acompaña al gobierno), Oposición dialoguista (negocia, pero se inclina hacia la oposición), Oposición, o Sin clasificar. La categoría de un senador es la suya, si tiene un ajuste propio, y si no la de su bloque: el ajuste de un senador manda sobre el de su bloque.

El punto de partida es mínimo: solo el bloque La Libertad Avanza figura como oficialismo y todo lo demás queda «Sin clasificar» hasta que el usuario lo defina. La elección se guarda en la carpeta de configuración del programa (`alineamientos.json`) y se usa en el informe de votaciones, que agrupa los votos de cada categoría y calcula su cohesión con la misma ecuación (1). Si se cambia una categoría, la hoja «Oficialismo y oposición» del Excel se recalcula sola, con fórmulas.

Como la clasificación es un criterio y no un dato, dos informes con clasificaciones distintas no son comparables entre sí. Cada informe indica la categoría con que contó a cada senador.

## Contraste con Diputados

### Para qué sirve

La ficha del Senado a veces registra tarde lo que pasó con un proyecto: la media sanción, el pase a la otra Cámara, el veto. La Cámara de Diputados suele registrarlo antes. Por eso, **en los proyectos de ley** (y solo en ellos), el programa consulta además el buscador de proyectos de Diputados (`hcdn.gob.ar/proyectos/buscador`, que lee la API que la propia Cámara publica) y compara. Con los demás tipos de proyecto no se hace contraste.

### Cómo ubica el proyecto

- **Un proyecto que vino de Diputados** (por ejemplo CD-14/24): se busca con el número de Diputados que da la ficha del Senado (0422-D-2024). Si la ficha no lo trae, no hay contraste.
- **Un proyecto del Senado o del Poder Ejecutivo**: Diputados le pone su propio número al recibirlo (el mensaje PE-159/25 figura allí como 0065-S-2025) y ninguna de las dos páginas publica la equivalencia. El programa busca entonces por el número del Senado escrito al modo de Diputados (S-1234/24 se escribe 1234-S-2024), por cada orden del día del Senado y por el número de ley, y **solo acepta un resultado que coincida con la ficha en un dato oficial**: alguna orden del día del Senado en común o el mismo número de ley.

Si Diputados tiene un proyecto con ese número pero nada oficial confirma que sea el mismo, el programa no lo usa y lo avisa: «no se encontró un proyecto que coincida con la ficha del Senado en un dato oficial». No afirma ni que figure ni que no figure.

### Qué compara

Los giros a comisiones, los dictámenes (con el número de orden del día y lo que aconseja el de mayoría), el recorrido del trámite (media sanción, pase, sanción definitiva, rechazo, veto, insistencia) y el número de ley. Cuando el movimiento del trámite nombra los artículos votados en particular, también se informan los **artículos aprobados con modificaciones o rechazados**.

Desde noviembre de 2026 el buscador de Diputados publica cada movimiento sin la cámara ni el resultado («media sanción», «sancionado»). El programa no lo deduce: lo que depende de la cámara se toma de lo que Diputados sí publica por cámara (giros, dictámenes, número de ley), y lo que no se puede confirmar no se afirma.

### Qué pasa si las dos fuentes difieren

La ficha del Senado manda en lo que registra. Diputados solo completa lo que la ficha todavía no tiene, y cada diferencia queda escrita en la situación del informe como una nota de contraste, por ejemplo: «El sitio de Diputados registra la media sanción del Senado del 29/10/2026; la ficha del Senado todavía no». Cuando el dato sale de Diputados, la situación lo dice («según Diputados»). Si las dos fuentes traen **números de ley distintos**, el programa no corrige ninguno: avisa con «Atención: Diputados registra la Ley X y la ficha del Senado, la Ley Y» y conviene mirar las dos páginas.

Si el sitio de Diputados no responde o su buscador está fuera de servicio, el informe sale igual, sin contraste, y lo declara en un aviso. Eso no significa que el proyecto no figure allí, sino que no se pudo consultar. El resultado de una consulta se guarda seis horas.

# Cómo se arman los informes

Cada informe combina fichas, PDF y listados del Senado. Este capítulo explica, informe por informe, de dónde sale cada dato y cómo se decide qué es una modificación, qué pertenece a un tema o qué es una novedad.

## Informe de sesión

### Qué trae y de dónde sale

El informe de sesión ordena los asuntos del **plan de labor** (el PDF del Plenario de Labor Parlamentaria, en `senado.gob.ar/parlamentario/parlamentaria/actas`, o el archivo que cargue el usuario). Cada orden del día se resuelve a sus expedientes con la página de la orden del día del Senado, y de cada expediente se lee su ficha. Si la sesión ya se hizo, se suma lo que dice la **versión taquigráfica** (VT): las votaciones y las modificaciones aprobadas en el recinto.

La VT la publica la Dirección General de Taquígrafos en `senado.gob.ar/parlamentario/sesiones/busquedaTac`, una fila por sesión. El programa busca el enlace de descarga cuyo texto lleva la fecha de la sesión, baja el PDF y lo pasa a texto. Antes de leer los datos, quita los encabezados y pies de cada página.

### Cómo se ubica cada asunto en el texto

El PDF trae un índice numerado («15. Régimen de Incentivo para Inversiones Relevantes…») y el cuerpo repite esos títulos. El programa parte el cuerpo en puntos y deja los que nombran una orden del día o tienen una votación. A cada asunto del plan le asigna el punto que trata alguna de sus órdenes del día. Si ninguna coincide, usa el título: toma las palabras de cuatro letras o más y acepta el punto si comparten al menos dos y esas palabras son el 60 % o más de las del título más corto. Si no hay un punto así, el asunto queda sin datos del recinto y el informe no inventa ninguno.

### Cómo se detectan las modificaciones aprobadas en el recinto

Las modificaciones se leen del texto, con esta regla:

1. Se buscan los **textos entre comillas de 80 caracteres o más**. Un texto más corto no se considera.
2. Se descarta el que sigue a «dice:», porque es el texto que se reemplaza y no el nuevo.
3. Se determina **quién** lo dijo: el último orador anterior a la cita.
4. Se mira el tramo que sigue (hasta 900 caracteres, hasta la próxima cita o hasta el número de acta de la votación). Si aparece un rechazo («no se acepta», «no aceptamos»), la propuesta va a **no aceptadas**. Si no, es una **modificación aprobada** cuando la lee el Secretario, o cuando la propone un senador y en ese tramo aparece una aceptación («se acepta», «aceptamos», «resulta aceptada»).
5. El **artículo** sale del comienzo de la cita («Artículo 6° bis…») o, si no lo dice, del último artículo nombrado en los 600 caracteres anteriores. Si no se puede determinar, el texto figura como «Texto incorporado».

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

### Qué se muestra

Cada votación se toma de las actas que cita el texto («surge del Acta N° 2»): el resultado que lee el Secretario justo antes («afirmativos 60, negativos 2, abstenciones cero») y lo que se votaba (en general, en particular o los artículos anunciados). El desenlace es la frase que cierra el punto («Resulta aprobado en general y en particular el Orden del Día…»).

La **versión revisada** no repite el dictamen completo. Muestra, artículo por artículo, **solo lo que se modificó**, en negrita, con quién lo leyó o propuso («leído por Secretaría», «propuesto por la senadora X y aceptado»). Los artículos que no figuran se aprobaron como venían en el dictamen, que el informe enlaza.

### Si la versión taquigráfica todavía no está, o si no hay modificaciones

- **La VT todavía no está publicada.** Es lo habitual en los primeros días. El informe sale igual con el plan y las fichas, la columna se titula «Situación» en lugar de «Resultado en el recinto» y un aviso dice: «La versión taquigráfica de la sesión del… todavía no está publicada: el informe no trae las votaciones ni las modificaciones del recinto». Al generarlo de nuevo cuando se publique, se completa. Solo se busca si la fecha de la sesión es hoy o anterior.
- **El PDF no se pudo leer.** Un aviso lo dice y el informe sigue sin esa parte.
- **No se detectó ninguna modificación.** El informe dice: «La versión taquigráfica no registra modificaciones aprobadas en el recinto: rige el texto del dictamen». La frase es literal: significa que el programa no encontró textos que cumplan la regla, no que se pueda asegurar que no los hubo. Una modificación dicha en pocas palabras, sin texto entre comillas, no se detecta.

**Ejemplo.** En el punto 15 de una VT, que trata la Orden del Día 413/26, el Secretario lee un artículo entre comillas de 300 caracteres que empieza «Artículo 6°…»: entra, «leído por Secretaría». Una senadora propone otro texto y el miembro informante contesta «se acepta»: entra, «propuesta por la senadora y aceptada». Una tercera propuesta recibe «no se acepta»: figura solo como propuesta no aceptada, con su artículo y su autor. La votación: «Resultado: afirmativos 60, negativos 2, abstenciones cero… Acta N° 2» da la fila «en general y en particular: 60, 2, 0, acta 2».

La versión revisada es una lectura automática del texto: antes de usarla en un trámite oficial, se contrasta con la VT, cuyo enlace figura en el informe. El oficialismo y la oposición no se separan en este informe, sino en el de votaciones (ver «Oficialismo y oposición»).

## Informe por tema

### Qué es un eje

Un **eje** es un tema guardado con un nombre. Tiene cinco partes: el **nombre**, las **palabras clave**, el **modo** («alguna» o «todas»), las **exclusiones** (palabras que descartan un expediente) y, de forma opcional, una **comisión asociada**. Los ejes se guardan en `ejes.json`, en la carpeta de configuración del programa. Si ese archivo no existe se usan doce ejes iniciales (Educación y universidades, Salud, Ambiente, Seguridad y justicia penal, Economía y finanzas públicas, y otros), y cada usuario puede agregar, cambiar o borrar los suyos.

### Cómo se decide que un expediente pertenece a un tema

Se busca **solo en el extracto**, la frase que el Senado publica para describir cada expediente. No se lee el texto del proyecto. La búsqueda tiene dos pasos:

1. **Se le pide al Senado.** Se consulta el buscador avanzado (`senado.gob.ar/parlamentario/parlamentaria/avanzada`), una vez por año y por palabra, y se descarga la exportación en planilla, que trae el resultado completo (la página muestra solo diez por vez). La palabra se prueba con y sin tildes, porque el sitio no siempre las iguala. Con el modo «todas» alcanza con pedir la palabra más larga y el resto se verifica después. Si el eje tiene comisión asociada, se piden solo los expedientes girados a ella.
2. **Se filtra en el programa.** Cada extracto se pasa a mayúsculas y sin tildes y se busca cada palabra clave **como comienzo de palabra**. Primero se aplican los años, el origen y el tipo; después se descarta todo extracto que contenga una palabra excluida; por último, con el modo «alguna» alcanza con que figure una palabra y con el modo «todas» deben figurar todas.

El informe resume cuántos expedientes encontró y en qué etapa está cada uno (la etapa sale de la ficha, con las reglas de situación). Las palabras encontradas aparecen marcadas en cada extracto, para ver por qué entró.

### Tildes, plurales y límites

- **Tildes y mayúsculas no importan**: «educación» encuentra «EDUCACION». La eñe se trata como n, así que «niñez» también encuentra «ninez».
- **Plurales y derivados**: como la palabra se busca como comienzo, «universidad» encuentra «universidades», pero no «universitaria». Por eso los ejes listan las formas que interesan («universidad», «universitario», «universitaria»).
- **Falsos positivos** (entra algo que no es del tema): una palabra que sirve para otra cosa, o que es el comienzo de una más larga («penal» encuentra «penalización»). Para eso están las exclusiones: el eje «Seguridad y justicia penal» excluye «seguridad social», «seguridad alimentaria» y «seguridad vial».
- **Falsos negativos** (queda afuera algo que sí es del tema): el extracto no usa ninguna de las palabras, o el tema aparece solo en el texto del proyecto. Es el límite de leer solo el extracto.

Por eso el resultado de un eje es una **lista de candidatos para revisar**, no una clasificación definitiva.

<figure>
<svg viewBox="0 0 640 158" width="100%" role="img" aria-label="Ejemplo del eje Consumo" font-family="Calibri, Arial, sans-serif" font-size="11">
<g fill="#0B3D7C" font-weight="700"><text x="6" y="16">Extracto</text><text x="372" y="16">Resultado</text></g>
<path d="M4 22H636" stroke="#9AA6B8"/>
<g fill="#292F3D"><text x="6" y="42">A. «Modifica la ley de defensa del consumidor»</text><text x="6" y="68">B. «Prevención del consumo problemático de sustancias»</text><text x="6" y="94">C. «Declara de interés el consumo de yerba mate»</text><text x="6" y="120">D. «Protege a usuarios de servicios financieros»</text></g>
<g font-weight="700"><text x="372" y="42" fill="#2F8F57">Entra: «consumidor»</text><text x="372" y="68" fill="#B3261E">Afuera: excluido «consumo problemático»</text><text x="372" y="94" fill="#2F8F57">Entra: «consumo» (falso positivo)</text><text x="372" y="120" fill="#B3261E">Afuera: ninguna palabra del eje</text></g>
<path d="M4 130H636" stroke="#9AA6B8"/>
<text x="6" y="148" fill="#0B3D7C" font-weight="700">Eje «Consumo»: de 4 extractos entran 2, y uno de ellos (C) no es del tema; D es del tema y queda afuera.</text>
</svg>
<figcaption><b>Figura 6.</b> Cuatro extractos de ejemplo frente al eje «Consumo» (palabras «consumidor», «consumidores», «consumo»; se excluyen «consumo problemático», «consumo de sustancias» y «consumo de alcohol»).</figcaption>
</figure>

**Ejemplo con el modo «todas».** El eje «Transferencia de inmuebles» exige «transfiere» e «inmueble». Un extracto que dice «Transfiérese a título gratuito un inmueble…» entra: «transfiérese» empieza con «transfiere» e «inmueble» figura. «Autoriza la venta de un inmueble» no entra: falta la primera palabra. Como las dos son necesarias, al buscar en el sitio se pide solo la más larga, «transfiere».

Los extractos de la Figura 6 y de este ejemplo son ilustrativos: sirven para ver la regla, no son expedientes reales.

## Asuntos entrados y Resumen diario

### Asuntos entrados

La fuente es el **Diario de Asuntos Entrados (DAE) digital** del Senado, en `senado.gob.ar/parlamentario/DAEDIGITAL/`. Cada DAE está numerado por período parlamentario, de marzo a febrero («84/2026»), y trae por asunto la fecha de Mesa de Entradas, el expediente, los giros a comisiones y el extracto. La página principal muestra el último y la lista de los anteriores; el programa pide cada uno por su número.

**Qué es una novedad.** Cada revisión trae solo los DAE **posteriores al último revisado**, que el programa guarda en `asuntos_entrados.json`. La primera vez se indica una fecha de partida: se leen los DAE hacia atrás hasta pasar esa fecha y se quedan los asuntos desde ella. Si un período termina, se sigue con el anterior. Hay un tope de 60 DAE por revisión; si se alcanza, el informe avisa y la revisión siguiente trae el resto. Los filtros (tipo, origen y palabras en el extracto o el giro, sin tildes) se aplican sobre lo traído y no cambian qué DAE se leyó.

**Los asuntos «sin DAE».** Algunos asuntos tardan en aparecer en un DAE o no aparecen nunca, por ejemplo las copias de cortesía de mensajes que remite la Jefatura de Gabinete. Para no perderlos, el programa mira también la búsqueda avanzada del año: los expedientes de origen S, PE y CD con número **mayor al último publicado en un DAE** (para ese origen y año) se completan con su ficha, que da la fecha de Mesa de Entradas y los giros, y se agregan con DAE «Sin asignar». Se leen como máximo 120 fichas por revisión. Cuando un asunto sin DAE aparece luego en uno, se lista con su DAE y deja de figurar como «sin DAE». Los Oficiales Varios y los Particulares no salen en los DAE: se incluyen si el usuario lo elige, partiendo del primer número que entró desde la fecha de partida.

**Ejemplo.** Si la última revisión llegó al DAE 83/2026 y hoy el último publicado es el 86/2026, se leen el 86, el 85 y el 84 (tres DAE) y se corta al llegar al 83. Si el mayor número de mensajes del Poder Ejecutivo publicado en esos DAE es PE-360/26 y la búsqueda avanzada devuelve también PE-361/26, se lee su ficha y entra como «Sin asignar».

### Resumen diario

El Resumen diario es opcional y lo configura cada usuario en su computadora. Una tarea programada de Windows corre todos los días a la hora elegida (por defecto, 7:30), arma el resumen y lo manda por correo, lo muestra como aviso en pantalla, o ambas cosas. Se envía desde una cuenta de correo de la oficina creada solo para esto; el usuario indica únicamente a qué dirección lo quiere recibir. Contiene dos partes, cada una con la misma regla que su informe:

1. **Novedades de la lista de seguimiento**, de toda la lista o de los grupos elegidos, calculadas como se explica en la sección siguiente. Solo cuentan las novedades verdaderas; la «Primera revisión» de un expediente recién agregado no se informa.
2. **Asuntos entrados nuevos**, con los filtros de tipo y palabras que haya definido el usuario. La primera vez parte de ayer.

El resumen lleva su **propio registro** de lo ya avisado (`correo_seguimiento.json` y `correo_asuntos_entrados.json`), separado del que usa la ventana. Así, lo que el usuario revisa a mano no hace desaparecer novedades del correo, ni al revés. Los días sin novedades no se envía nada, salvo que el usuario pida recibirlo igual. Si una de las dos partes falla, el resumen sale con la otra y un aviso aclara qué no se pudo leer.

## Lista de seguimiento y expedientes relacionados

### Cómo se detectan los cambios

La **lista de seguimiento** guarda los expedientes (y los despachos, como «OD 413/26») que el usuario quiere revisar seguido, con un nombre y grupos opcionales. De cada uno guarda una **foto** de su último estado conocido: la situación, los giros, las órdenes del día, lo que registra la ficha sobre la sanción, las votaciones, los movimientos clave en Diputados, las reuniones, las convocatorias, la caducidad y los relacionados.

Al revisar, el programa arma el informe del expediente de nuevo, sin escribir archivos, y **compara la foto nueva con la anterior**. Hay una novedad cuando algo se agregó o cambió: otra situación, un giro nuevo o un egreso de comisión, un dictamen nuevo o uno que cambió de estado, una votación en una sesión nueva, un movimiento, un giro o un dictamen nuevo en Diputados, una reunión en que se trató, una reunión convocada que lo tiene en el temario, un expediente relacionado nuevo. Aparte, si falta menos de 60 días para la caducidad, se avisa en cada revisión. Las reuniones y los relacionados se comparan solo si las dos revisiones los buscaron. La primera revisión no tiene con qué compararse: queda anotada como «Primera revisión».

Si un expediente no se puede leer, la revisión lo dice («No se pudo revisar») con la última situación conocida, y las demás siguen.

### Qué son los expedientes relacionados

Son los expedientes que se trataron junto con el que se mira o que el trámite nombra. El programa los reconoce por siete clases de pistas, de la más fuerte a la más débil: (1) figuran en la **misma orden del día**; (2) el texto del dictamen dice que se los «consideró» en conjunto; (3) la ficha o el sitio de Diputados los registran como dictaminados o aprobados en conjunto; (4) el dictamen, la ficha o Diputados dicen que se los tuvo **a la vista**; (5) se los cita en las observaciones de la ficha; (6) figuran en el temario de la misma reunión de comisión, solo si ese temario tiene entre dos y ocho expedientes (uno más largo es una reunión de muchos asuntos y no un tratamiento conjunto); (7) los cita el mensaje del Poder Ejecutivo. Cada relacionado se muestra con su relación más fuerte, y de los primeros quince se lee la ficha para mostrar su situación.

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

El programa lee páginas y PDF que hace otra institución, con un formato que puede cambiar y con datos que a veces se cargan con demora. Por eso tiene controles incorporados, y cada uno deja una señal visible en el informe. Esto es lo que conviene saber, qué se ve y qué hacer.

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

Dos aclaraciones sobre el alcance. La agenda oficial es un plan, así que su cotejo detecta reuniones que faltan en el conteo pero no duplicadas, y la muestra es chica. Y no existe una fuente pública de las reuniones efectivamente realizadas: el conteo es una reconstrucción hecha con información pública, por eso se informa con su criterio y su intervalo.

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
