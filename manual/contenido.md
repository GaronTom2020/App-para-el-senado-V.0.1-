<!--
Contenido del manual de usuario. Lo compila manual/construir_manual.py (y el workflow «Manual de usuario»).

Convenciones:
  # Título            → capítulo nuevo (empieza en página nueva; «Anexo …» para los anexos)
  ## Título           → sección (figura en el índice general)
  >> texto            → nota al margen, junto al párrafo que sigue
  !!! consejo "Título"  /  !!! atencion "Título"  /  !!! paso "Título"   → recuadros (contenido con sangría de 4 espacios)
  ![Pie de figura](capturas/archivo.png)   → figura numerada
  {{readme: Título de sección}}            → copia esa sección del README.md (siempre la versión actual)
  {{readme-novedades}}                     → todas las secciones «Novedades de la versión …» del README
  {{version}}                              → versión actual (la que indica el README)
-->

# Antes de empezar

## Qué es el programa

>> Solo usa información pública de senado.gob.ar y hcdn.gob.ar.

El **Sistema de Información Parlamentaria** es un programa de escritorio que consulta por usted los sitios del Senado y de la Cámara de Diputados y arma informes listos para usar, en Word, HTML (se abre con el navegador), Excel o CSV. Lo que antes requería abrir muchas páginas —la ficha del expediente, las reuniones de comisión, las órdenes del día, las votaciones— el programa lo reúne en un solo documento.

Tiene cinco modos de trabajo, cada uno en una pestaña:

| Pestaña | Para qué sirve |
|---|---|
| **Expedientes** | El informe completo de uno o varios expedientes, o de una orden del día. |
| **Búsqueda en masa** | Encontrar todos los proyectos sobre un tema, de un senador o de un bloque; o listar reuniones de comisión, votaciones, sesiones y órdenes del día, con conteos. |
| **Seguimiento** | Una lista de expedientes que se revisa seguido para saber qué cambió. |
| **Sesión** | El informe de una sesión a partir del plan de labor parlamentaria y, ya hecha la sesión, el informe de cómo votó cada grupo de senadores (oficialismo y oposición, bloque, provincia). |
| **Asuntos entrados** | Lo nuevo que ingresó en el Diario de Asuntos Entrados (DAE). |

Además, el programa puede mandarle todos los días, por correo o con un aviso en pantalla, un **resumen de novedades** (ver el capítulo «Resumen diario»).

!!! consejo "Cómo leer este manual"
    No hace falta leerlo de corrido. Cada capítulo explica un modo de trabajo, paso a paso. Las **notas al margen** resumen lo importante de cada párrafo, y los recuadros marcan consejos y advertencias. En el pie de cada página hay un enlace **«Volver al índice»**.

## Qué se necesita

>> Versión de este manual: {{version}}.

- Una PC con Windows y conexión a internet.
- El archivo **InformeExpediente.exe**, que le entrega el área que mantiene el programa (suele estar en una carpeta compartida de la red). No hace falta instalar nada.

## Abrir el programa por primera vez

>> Doble clic en el acceso directo del escritorio.

1. Haga doble clic en el acceso directo **InformeExpediente** del escritorio (o en el archivo `.exe`).
2. Si Windows muestra el aviso «Windows protegió su PC», haga clic en **Más información** y después en **Ejecutar de todas formas**. Aparece porque el programa no tiene firma digital; no es un virus.
3. Se abre la ventana principal.

!!! atencion "Si el antivirus lo bloquea"
    Pida a Sistemas que autorice el programa. No intente desactivar el antivirus por su cuenta.

## Las partes de la ventana

>> Izquierda: qué buscar. Derecha: el resultado.

![La ventana principal al abrir el programa](capturas/01_inicio.png)

- **Arriba**, la barra de menús: *Archivo*, *Herramientas*, *Enlaces útiles* y *Ayuda* (ver el capítulo «Menús y herramientas»), y a su derecha las **luces de conexión** HSN y HCDN (ver el apartado siguiente). Los menús se abren con el mouse.
- **A la izquierda**, las cinco pestañas de trabajo. En cada una se completa qué se quiere buscar y se presiona el botón azul grande.
- **A la derecha**, el resultado: un resumen con enlaces activos y otras pestañas (*Reuniones*, *Trámite*, *Registro*). Mientras trabaja, la barra de progreso avanza y el texto de arriba dice qué está consultando.
- **Abajo a la derecha**, los botones **Abrir**: los formatos que se guardaron (Word, HTML, Excel o PDF), la ficha en el sitio del Senado, copiar el resumen y la carpeta donde se guardan los informes. Solo aparecen los que sirven para el informe que se está viendo.

>> Mientras trabaja, el botón azul dice «Cancelar».

Mientras el programa consulta, puede seguir usando la PC. El botón azul grande se vuelve rojo y dice **Cancelar**: si una consulta tarda demasiado, presiónelo.

>> Ayudas: el mouse sobre un campo.

Si deja el mouse quieto sobre un campo, aparece una explicación breve de qué escribir en él. Debajo de cada botón azul, el renglón **Formatos: … · cambiar** dice qué archivos se van a guardar; un clic ahí los cambia (es lo mismo que *Herramientas → Formatos de los informes…*).

## Las pestañas del resultado

>> A la derecha: Resumen, Expedientes, Reuniones, Trámite, Registro.

La parte derecha de la ventana tiene pestañas. No todas aparecen siempre: dependen del informe que se está viendo.

| Pestaña | Qué muestra |
|---|---|
| **Resumen** | El resultado en lenguaje corrido, con enlaces activos. Es la que se ve al terminar. |
| **Expedientes** | La lista de expedientes encontrados (en *Búsqueda en masa* y *Asuntos entrados*), con una casilla ☐ por fila. |
| **Reuniones** | Las reuniones de comisión en que se trató un expediente. |
| **Trámite** | Los giros a comisiones y los movimientos del expediente. |
| **Registro** | El diario de trabajo del programa: qué consultó y qué pasó. |

![La lista de expedientes de un informe por tema](capturas/18_lista_de_resultados.png)

En la pestaña **Expedientes**, la casilla ☐ marca varios (la del encabezado marca todos); un **doble clic** abre la ficha en el sitio del Senado y el **clic derecho** ofrece más acciones: ver la ficha, generar el informe completo del expediente, agregarlo a la lista de seguimiento o copiar el número.

>> Para saber qué pasó, mire el Registro.

La pestaña **Registro** anota, con la hora, cada paso del programa: los expedientes que consulta, los reintentos cuando un sitio no responde y los informes que guarda. Si algo sale raro, **ahí está el detalle** de qué falló, y es lo primero que conviene mirar o copiar para pedir ayuda.

![La pestaña «Registro»](capturas/19_registro.png)

## Elegir los formatos de los informes

>> Herramientas → Formatos de los informes…

Cada informe puede guardarse en distintos archivos. Qué formatos se guardan se elige en un solo lugar: el menú **Herramientas → Formatos de los informes…** (o un clic en el renglón **Formatos: … · cambiar**, debajo de cada botón azul). Se marcan las casillas de cada pestaña y se presiona **Listo**; la elección se recuerda para la próxima vez.

![La ventana «Formatos de los informes»](capturas/12_formatos.png)

| Formato | Para qué sirve | En qué pestañas |
|---|---|---|
| **Word** | Documento para editar, completar o imprimir. | Expedientes, Búsqueda en masa, Sesión |
| **HTML** | Página para abrir con el navegador, con índice navegable y enlaces. | Expedientes, Búsqueda en masa, Sesión, Votaciones |
| **Excel** | Planilla con filtros y enlaces; los totales se recalculan solos. | Búsqueda en masa, Sesión, Votaciones |
| **PDF** | Listo para enviar o archivar. | Expedientes, Búsqueda en masa, Sesión, Votaciones |
| **CSV (Power BI)** | Una fila por asunto (o por senador y votación), para el tablero de sesiones. | Sesión, Votaciones |

>> Asuntos entrados y Seguimiento, aparte.

**Asuntos entrados** tiene su propia casilla para armar un informe (Word, HTML y PDF), y **Seguimiento** guarda siempre su resumen (HTML y texto). El informe de **votaciones** usa los formatos marcados para *Sesión*, salvo Word: no tiene versión en Word.

!!! consejo "Cada pestaña tiene su elección"
    Los formatos de *Expedientes*, *Búsqueda en masa* (la búsqueda por tema) y *Sesión* son independientes: puede guardar Word y PDF en una y solo HTML en otra. Si no marca ninguno, el programa lo avisa antes de buscar.

## Las luces de conexión

>> Arriba a la derecha: HSN (Senado) y HCDN (Diputados).

A la derecha de la barra de menús hay dos luces que dicen, en todo momento, si el programa puede llegar a los sitios de donde saca los datos. **HSN** es el sitio del Honorable Senado de la Nación y **HCDN**, el de la Honorable Cámara de Diputados de la Nación. El programa las comprueba solo al abrirse y después cada 30 segundos; no hace falta hacer nada.

![Las luces de conexión: en línea, Diputados sin respuesta y sin internet](capturas/10_luces.png)

| Luz | Qué significa |
|---|---|
| **Verde** | El sitio responde. Se puede buscar con normalidad. |
| **Roja, con un pulso lento** | El sitio no responde, o responde pero no deja que el programa lo lea (por ejemplo, si bloquea los programas automáticos), aunque la PC sí tiene internet. El problema está del lado del sitio. |
| **Amarilla, fija** | La PC no tiene conexión a internet (por ejemplo, sin wifi). Se pone en las dos luces a la vez. |
| **Gris** | Todavía no se sabe: se está comprobando, algo que dura unos segundos al abrir el programa. |

Las luces cambian lo que el programa deja hacer:

- **Las dos en rojo, o HSN en rojo**: no se puede buscar, porque casi ningún informe se arma sin el Senado. Al presionar el botón azul aparece un mensaje que lo explica. Pruebe de nuevo en unos minutos: las luces se ponen verdes cuando el sitio vuelve.
- **Amarilla (sin internet)**: no se intenta nada y el mensaje pide revisar el wifi o el cable de red.
- **Solo HCDN en rojo**: se puede buscar. Antes de empezar, el programa avisa que **el contraste con Diputados no estará disponible** y pregunta si se quiere seguir. Si acepta, el informe se arma con los datos del Senado y lleva, en el resumen, la nota *«Sin contraste con Diputados»*.

!!! consejo "No hace falta actualizar nada"
    Las luces se corrigen solas. Si acaba de arreglar la conexión, espere hasta 30 segundos a que se pongan verdes.

## Si el sitio no responde en medio de una búsqueda

>> Primero reintenta solo; si no puede, pregunta.

A veces el sitio tarda o se cae justo mientras se arma un informe. El programa **no abandona la búsqueda a la primera falla**: vuelve a intentar el asunto tres veces, esperando un poco más cada vez (3, 8 y 15 segundos), así que un momento de lentitud pasa sin que usted se entere. Los pedidos que ya salieron bien quedan guardados.

Solo si el sitio sigue sin responder, la búsqueda **se detiene en ese asunto** y aparece esta ventana:

![La ventana que aparece cuando un asunto no se puede completar](capturas/11_pausa.png)

| Botón | Qué hace |
|---|---|
| **Continuar** | Omite ese asunto y sigue con el siguiente. El informe de ese asunto no se genera, y queda anotado arriba del *Resumen* y en la pestaña *Registro*. |
| **Reintentar** | Vuelve a intentar ese mismo asunto, con otra tanda de reintentos. |
| **Cancelar** | Detiene la búsqueda. Lo que ya se había generado queda guardado, y una nota visible aclara qué informes no llegaron a generarse. |

Cerrar la ventana con la **X** equivale a **Cancelar**. El detalle de lo que falló queda en la pestaña **Registro**.

>> Vale para todas las pestañas de búsqueda.

Esto funciona igual en las cinco pestañas (*Expedientes*, *Búsqueda en masa*, *Seguimiento*, *Sesión* y *Asuntos entrados*). En las que arman un solo informe, la pausa es por la búsqueda completa; en *Expedientes*, con varios números a la vez, se detiene en el expediente que falló y los anteriores ya están hechos.

!!! atencion "Un informe de expediente incompleto no se guarda"
    En la pestaña *Expedientes*, si el sitio falló a mitad de un informe, el programa no guarda un archivo con datos que faltan sin avisar: reintenta, y si no puede, le pregunta qué hacer antes de escribir nada.

# Informe de un expediente

## Paso a paso

>> Pestaña «Expedientes».

!!! paso "En pocas palabras"
    Escriba el número → presione **Generar informe** → abra el Word o el HTML.

1. Abra la pestaña **Expedientes**.
2. En el cuadro **Expedientes u órdenes del día** escriba el número. Puede escribir varios, **uno por renglón**.
3. Elija qué buscar (reuniones de comisión, reuniones ya convocadas).
4. Presione **Generar informe** (o las teclas **Ctrl + Enter**).

En **Más opciones** hay dos campos que se usan poco: **Tipo**, que conviene dejar en *Detectar automáticamente* (el programa averigua si es un proyecto de ley, de resolución, etc.), y **Comentario**, un texto suyo que se agrega al final del informe, en la sección «Notas».

>> Formas válidas de escribir un número.

El número se puede escribir de muchas maneras, todas válidas:

| Escriba… | Para… |
|---|---|
| `S-1234/24` | un proyecto del Senado |
| `CD-14/24` | un proyecto que viene de Diputados |
| `PE-107/24` | un mensaje del Poder Ejecutivo |
| `1370-S-2020` | el formato con guiones |
| `OD 413/26` | una orden del día (todos sus expedientes juntos) |
| el enlace de la ficha | copiado del sitio del Senado |

!!! consejo "¿Cuánto tarda?"
    Sin reuniones de comisión, unos segundos. Con reuniones, entre medio minuto y un par de minutos la primera vez; después es mucho más rápido porque el programa recuerda lo que ya leyó.

## Leer el resultado

>> El resumen aparece en la ventana, con enlaces activos.

![Resultado de la consulta del expediente S-351/25](capturas/02_resultado.png)

El resumen empieza por el número y el extracto. Lo más importante es la **Situación actual** (en la figura, «En comisión: Salud»), con una línea de pasos del trámite que marca con un punto dónde está el expediente:

> ✓ Ingreso al Senado · ● Comisión · ○ Dictamen · ○ Sanción del Senado · ○ Cámara de Diputados · ○ Ley y Poder Ejecutivo

>> La caducidad estimada es orientativa.

Debajo figura la **caducidad estimada** y los datos del expediente (tipo, origen, autores, fechas, número de DAE). Los textos subrayados son enlaces: un clic abre la página correspondiente en el navegador.

!!! atencion "Antes de usar la caducidad en un trámite oficial"
    La caducidad que calcula el programa es una estimación. Verifíquela con la Dirección de Mesa de Entradas.

## Reuniones y trámite

>> Doble clic abre la nota de la reunión.

La pestaña **Reuniones** lista las reuniones de comisión en que se trató el expediente. Un **doble clic** abre la nota de la reunión; con el **clic derecho** puede abrir la versión taquigráfica, el video o copiar el enlace.

La pestaña **Trámite** muestra los giros a comisiones y los movimientos, con sus fechas:

![La pestaña «Trámite» del resultado](capturas/03_tramite.png)

## El informe en Word y HTML

>> Botones «Abrir» de abajo.

Al terminar, use los botones de abajo: **Word** abre el documento para editar o imprimir; **HTML** lo abre en el navegador, con un índice navegable; **PDF**, listo para enviar o archivar; **Carpeta** abre la carpeta donde quedan guardados. Qué formatos se guardan se elige con **Formatos: … · cambiar**, debajo del botón azul. Así se ve el informe en HTML:

![El informe en HTML, abierto en el navegador](capturas/08_informe_html.png)

## Qué incluye el informe

>> Referencia completa, tomada del README.

{{readme: Qué incluye el informe}}

# Búsqueda en masa: informe por tema

## Para qué sirve

>> Pestaña «Búsqueda en masa», «Qué buscar»: «Expedientes por tema».

Encuentra **todos los expedientes** sobre un tema, de un senador o de un bloque, y arma un informe con la etapa en que está cada uno. Sirve, por ejemplo, para responder «¿qué proyectos hay sobre universidades en 2025 y 2026?».

![La pestaña «Búsqueda en masa»](capturas/04_busqueda_en_masa.png)

## Paso a paso

>> Elija un eje o escriba palabras.

1. Elija un **Eje** (por ejemplo «Salud»): completa solo las palabras. O escriba sus propias **Palabras**, separadas por coma.
2. Indique si el extracto tiene que tener **alguna** o **todas** las palabras.
3. Si quiere dejar afuera proyectos que mencionen otras palabras, escríbalas en **Excluir**.
4. Ajuste los **Años**, el **Origen**, la **Comisión** y los **Tipos**. Por defecto se buscan ley, resolución y comunicación; las declaraciones quedan afuera porque son muy numerosas.
5. Si quiere, elija un **senador** (escriba el apellido y elíjalo de la lista) o un **bloque**.
6. En **Incluir** deje marcada *Ficha* (recomendado, para saber la etapa de cada expediente). Los formatos (Word, HTML, Excel o PDF) se eligen con **Formatos: … · cambiar**, debajo del botón.
7. Presione **Generar informe temático**.

>> Doble clic en la lista abre la ficha.

La lista de expedientes aparece en la pestaña *Expedientes* del resultado. Un doble clic abre la ficha; con el clic derecho puede generar el informe completo de uno o agregarlo a la lista de seguimiento.

!!! consejo "Cómo busca las palabras"
    No distingue tildes ni mayúsculas y busca el **comienzo** de cada palabra: «universidad» encuentra «universidades», pero «penal» no encuentra «despenalizar».

!!! atencion "Búsquedas largas"
    Un eje de seis palabras en dos años puede tardar entre uno y tres minutos. Para períodos largos, acote por comisión o por tipo. Si la búsqueda hace muchas consultas al sitio (más de 24), el programa lo avisa antes de empezar —«Búsqueda amplia»— y pregunta si se continúa.

## Guardar un eje propio

>> Los ejes se pueden compartir con el equipo.

Con **Guardar…** se guardan las palabras, exclusiones y comisión actuales con un nombre, para usarlas otra vez: el programa pide el nombre en un cuadro (ver la figura de la sección «Grupos», en el capítulo siguiente) y, si ya existe un eje con ese nombre, pregunta si se lo reemplaza. **Borrar** elimina el eje elegido, después de pedir confirmación. Para que todo el equipo use los mismos ejes, pida a quien mantiene el programa que distribuya el archivo `ejes.json`.

## El Excel

>> Los totales se recalculan solos.

El Excel trae una fila por expediente, con filtros y enlaces, y una hoja *Resumen* cuyos totales se recalculan si se filtran o borran filas.

# Búsqueda en masa: listados

## Para qué sirve

>> Pestaña «Búsqueda en masa», «Qué buscar».

Además de la búsqueda por tema, la pestaña lista **reuniones de comisión, votaciones, sesiones y órdenes del día** de un período, con filtros y con la cuenta de cuántas hay de cada clase. Sirve, por ejemplo, para responder «¿cuántas reuniones de comisión hubo este año y cuántas fueron plenarias?», «¿en qué reuniones se habló de universidades?» o «¿dónde está la versión taquigráfica de esa reunión?».

![Una búsqueda de reuniones de comisión: filtros a la izquierda y resumen con conteos a la derecha](capturas/23_busqueda_en_masa_resultado.png)

## Paso a paso

>> Elija qué buscar y el período.

1. En **Qué buscar** elija *Reuniones de comisión*, *Votaciones*, *Sesiones* u *Órdenes del día*. El panel muestra solo los filtros que sirven para esa búsqueda.
2. Escriba el **Período** como `dd/mm/aaaa` (por defecto, del 1 de enero a hoy). En órdenes del día cuenta solo el año.
3. Si quiere, acote por **Palabras**, **Tipo** y, en reuniones, por **Ámbito** (unicameral o bicameral), **Comisión** y **Expediente** nombrado.
4. Revise las casillas de abajo. En reuniones: **Incluir reuniones de asesores**, **Juntar las notas de una misma reunión** y **Leer el texto de cada nota**. En reuniones, votaciones y sesiones, **Solo las que tienen versión taquigráfica**. En todas, **Las más nuevas primero**.
5. Con **Formatos: … · cambiar** (debajo del botón) elija si se guardan Excel, CSV, HTML o PDF.
6. Presione **Buscar**.

## Reuniones repetidas, texto y taquigráfica

>> Una fila por reunión, con su texto y sus enlaces.

El sitio publica varias notas por reunión: la de la reunión y la de su dictamen, la misma nota dos veces, la plenaria en cada comisión. Con **Juntar las notas de una misma reunión** (marcada por defecto) **una reunión es una versión taquigráfica distinta**: varias notas con la misma versión quedan **en una sola fila**, y una comisión con varias reuniones el mismo día (cada una con su versión) tiene varias filas. La fila junta los títulos, los textos, los expedientes y los enlaces, y la columna *Notas* dice cuántas se juntaron. Las notas sin versión (el dictamen) se suman a la reunión de su día y comisión. Esto necesita **Leer el texto de cada nota**; sin esa casilla se juntan las notas del mismo día y comisión. Sin la casilla de juntar hay una fila por nota.

La columna **Criterio** dice qué sostiene cada fila: *Versión taquigráfica* (la reunión tiene su acta con hora de inicio y de cierre, que es lo verificable); *Noticia de la comisión (sin versión taquigráfica)* (la propia comisión cuenta en su noticia que se reunió; es oficial, pero menos firme que el acta); *Sin versión taquigráfica (sin confirmar)* (solo una convocatoria o un texto sin datos); o *Actividad de la comisión (no es una reunión)* (jornadas, ciclos, distinciones, visitas: figuran en la tabla pero no se cuentan). La columna **Observaciones** marca *Sin quórum (cuenta como reunión)*. Una reanudación tras un cuarto intermedio es la misma reunión. El resumen da las cifras por separado. Si el sitio no deja leer alguna versión, el resumen avisa que el resultado puede estar incompleto: vuelva a buscar y se completa con lo ya leído.

Con **Leer el texto de cada nota** el programa trae, de cada reunión, lo que el Senado cuenta de ella (columna *Texto*), los expedientes que nombra y los enlaces a la **versión taquigráfica** y al **video**. Las palabras y el expediente que escriba se buscan también en ese texto; si buscó palabras, el texto muestra el pasaje donde aparecen.

![La lista de reuniones: fecha, tipo, comisiones, título y texto de cada una](capturas/24_busqueda_en_masa_lista.png)

En la lista, un **doble clic** abre la nota. El **clic derecho** ofrece abrir la **versión taquigráfica**, el **video** y los otros archivos de la reunión, **leer el texto completo** en una ventana o copiar los enlaces.

## Qué trae el resultado

>> La lista, los conteos y los archivos.

- **A la derecha, en *Resumen***: cuántos resultados hay, los criterios usados y los conteos por categoría (por tipo, por resultado, por comisión, por mes…).
- **En la pestaña *Expedientes***: la lista.
- **En la carpeta** *Búsqueda en masa*: los archivos elegidos. El **Excel** trae una hoja con los resultados (con una columna de enlaces por cada clase: nota, versión taquigráfica, video) y otra con los conteos; el **CSV** trae el texto entero de cada reunión.

!!! consejo "Las plenarias"
    Una reunión es «Plenario» si participan dos o más comisiones, si su título lo dice o si el texto de la nota cuenta que se reunieron en una plenaria. Las comisiones bicamerales se cuentan aparte de las unicamerales permanentes, y las reuniones de asesores aparte de las dos.

!!! consejo "Cuánto tarda"
    Leer el texto de todas las notas de todas las comisiones de un año lleva unos minutos la primera vez y mucho menos después, porque el programa recuerda lo ya leído. Elegir una comisión lo acorta a segundos; sin leer el texto, la búsqueda es más rápida pero solo mira los títulos.

# Lista de seguimiento

## Para qué sirve

>> Pestaña «Seguimiento».

Arma una lista de expedientes para revisar seguido. Al presionar **Revisar novedades**, el programa consulta cada uno y avisa qué cambió desde la última vez: un giro nuevo, un dictamen, una votación, una sanción, una reunión convocada, la caducidad cercana, entre otros.

![La pestaña «Seguimiento»](capturas/05_seguimiento.png)

## Agregar expedientes

>> Uno por renglón o separados por coma.

1. En **Agregar expedientes** escriba uno o más números, separados por coma (también órdenes del día, «OD 413/26»).
2. Presione **Agregar** (o Enter).
3. Para ponerle un nombre propio a uno («Ley de financiamiento universitario»), márquelo en la lista y use **Acciones → Ponerle nombre…**.

>> «Traer de un tema» suma los de un eje.

También puede usar **Traer de un tema** para sumar todos los expedientes de un eje temático o de la última búsqueda por tema.

## Grupos

>> Los grupos ordenan la lista.

Arriba de la lista, el selector **Grupo** filtra lo que se ve, y el botón **Grupos** crea, renombra o borra grupos. **Grupo nuevo…** y **Renombrar este grupo…** piden el nombre en un cuadro; **Borrar este grupo** pide confirmación y no quita los expedientes de la lista. Las casillas de la primera columna sirven para marcar varios a la vez (la del encabezado marca todos).

![Los cuadros que piden un nombre: «Grupo nuevo» y «Guardar eje temático»](capturas/17_cuadros_de_texto.png)

>> «Acciones»: lo que se hace con los marcados.

El botón **Acciones**, debajo de la lista, actúa sobre los expedientes marcados (o sobre la fila elegida): ponerle nombre, agregarlos a un grupo o sacarlos del que se está viendo, ver la ficha, generar el informe completo o quitarlos de la lista. El **clic derecho** sobre la lista abre el mismo menú.

![Los menús «Acciones», «Informes» y «Grupos»](capturas/16_menus_seguimiento.png)

El menú también tiene **Marcar todos** y **Vaciar la lista de seguimiento…**. Esta última quita todos los expedientes, pero antes pregunta si está seguro; los grupos quedan creados, vacíos.

## Revisar novedades

>> La primera revisión solo guarda el estado.

1. Presione **Revisar novedades**.
2. El resumen de cambios aparece a la derecha y queda también un HTML en la carpeta de informes.
3. La columna **Desde** indica la fecha del último movimiento.

!!! consejo "La primera vez"
    La primera revisión de cada expediente solo guarda su estado («Primera revisión»). Las novedades aparecen a partir de la segunda.

## Expedientes relacionados

>> Opcional: hace la revisión más lenta.

Si marca **Relacionados (lento)**, el programa busca también los expedientes que se dictaminaron o se trataron junto con cada uno, o que se tuvieron a la vista. Cuando aparece uno nuevo, la revisión lo avisa así:

> Expediente relacionado nuevo: S-865/26 — Dictaminado en conjunto (Orden del Día N° 366/26) (Con dictamen de comisión).

## Sumar una comunicación del Poder Ejecutivo

>> Convocatorias, envíos y retiros de proyectos.

Si marca **Mensajes del Poder Ejecutivo** (en las opciones del informe) y analiza una nota del PE, el programa lee el PDF —aunque sea un escaneo— y, en una **convocatoria a sesiones extraordinarias**, identifica cada asunto del anexo. Antes de dar por bueno un número de expediente, lo compara con el título del asunto: si no coinciden (por ejemplo, por un error de tipeo en la nota), busca en el Senado el expediente que corresponde y lo indica como *corregido*. Los asuntos «a ser enviados por el Poder Ejecutivo» se señalan como pendientes. En un **envío** o un **retiro**, si el expediente nombrado no se parece a lo que la nota dice del proyecto, se avisa, pero el número no se cambia.

El resumen incluye un apartado *Comunicación del Poder Ejecutivo* con lo que se leyó (se reconocen tanto los escaneos como los PDF con texto propio). Cuando el resultado es una comunicación de este tipo, haga **clic derecho sobre el resumen** y elija *Sumar la comunicación y sus expedientes al seguimiento*:

1. Muestra qué se sumaría: la comunicación y los expedientes resueltos, con el motivo de cada uno, y aparte lo que **no** se puede sumar (ambiguo o ilegible: revíselo en el PDF) y los asuntos pendientes.
2. Al confirmar, crea un grupo —por ejemplo «Convocatoria PE-366/26»— con esos expedientes. Los que ya estaban en la lista no se duplican.

!!! consejo "Lectura de escaneos"
    La primera lectura de un escaneo puede tardar un par de minutos. El texto reconocido se guarda, así que volver a analizar la misma nota es inmediato.

## Informes de la lista

>> Estado, vencimientos y agenda.

El botón **Informes**, debajo de la lista, arma informes de toda la lista (o del grupo que se está viendo):

- **Estado de la lista (Excel)**: una hoja con todos los expedientes, con filtros, y una hoja por grupo. Trae el número, el nombre, los grupos, la situación, el extracto, el último movimiento y la caducidad.
- **Estado de la lista (PDF)**: una tabla por grupo, lista para imprimir o enviar.
- **Vencimientos**: los expedientes ordenados por fecha de caducidad, del que vence antes al que vence después. Los que caducan en menos de 60 días van en rojo, y los de menos de 15, además en negrita.
- **Agenda de la semana**: las reuniones de comisión ya convocadas de hoy a siete días que tratan expedientes de la lista, día por día. Si una reunión trata varios, aparece una sola vez con todos ellos.

Las dos vistas se abren en el navegador. Si la lista está vacía, el programa avisa «Lista vacía». Así se ven:

![La vista «Vencimientos»](capturas/21_vencimientos.png)

![La vista «Agenda de la semana»](capturas/22_agenda.png)

!!! consejo "Vencimientos y agenda son instantáneos"
    Salen de la última revisión de cada expediente, sin consultar el sitio. Para que estén al día, presione antes **Revisar novedades**.

# Informe de sesión

## Para qué sirve

>> Pestaña «Sesión».

A partir del **plan de labor parlamentaria**, arma un único informe con cada asunto en el orden de tratamiento y la ficha de sus expedientes. Además genera un CSV para el tablero de sesiones (Power BI).

![La pestaña «Sesión»](capturas/06_sesion.png)

## Paso a paso

>> Tres formas de cargar el plan.

1. Cargue el plan de labor de una de estas tres formas:
    - **Abrir archivo…**: un Word, PDF o texto que tenga en la PC;
    - **Buscar en el sitio**: lista los planes publicados por el Senado; elija uno de la lista;
    - pegue el texto en el cuadro.
2. Presione **Ver los asuntos** para comprobar lo que entendió el programa, antes de consultar nada. Si algo está mal, corrija el texto en el cuadro.
3. Marque **Versión taquigráfica** si la sesión ya se hizo: suma el desenlace y las votaciones. **Relacionados (lento)** agrega, en la ficha de cada expediente, los tratados en conjunto o tenidos a la vista.
4. Presione **Generar informe de sesión**. Los formatos (Word, HTML, Excel, CSV para Power BI y PDF) se eligen con **Formatos: … · cambiar**, debajo del botón.

!!! atencion "Versión taquigráfica"
    La lectura de la versión taquigráfica es automática. El informe lo aclara; revise los puntos importantes contra el texto oficial.

## Informe de una orden del día

>> Escriba «OD 366/26» en la pestaña Expedientes.

Para el informe de una sola orden del día no hace falta el plan: escriba, por ejemplo, `OD 366/26` en la pestaña **Expedientes**. Sus expedientes forman un único despacho.

## Informe de votaciones

>> Abajo, en la misma pestaña: «Votaciones de la sesión».

Una vez hecha la sesión, la parte de abajo de la pestaña, **Votaciones de la sesión**, arma un informe de **cómo votó cada grupo de senadores**. Lee el voto nominal de cada acta publicada por el Senado, usa la fecha del plan de labor (si el plan no la trae, la pide) y no necesita que genere antes el informe de sesión.

1. Cargue el plan de labor, para que el programa conozca la fecha de la sesión.
2. Defina quién es oficialismo y quién oposición (ver el apartado siguiente). Se hace una sola vez y queda guardado.
3. Si quiere que entren también las votaciones **artículo por artículo**, marque la casilla; por defecto quedan afuera, porque suelen ser decenas.
4. Presione **Generar informe de votaciones**.

>> Un archivo por formato elegido.

El informe sale en los formatos que marcó para *Sesión* (HTML, Excel, PDF y CSV; Word no). Para cada votación muestra, por grupo, cuántos votaron a favor y cuántos en contra:

| Tabla | Qué muestra |
|---|---|
| **Oficialismo y oposición** | Los votos de cada categoría que usted definió. |
| **Bloque** | Los votos de cada bloque, de mayor a menor. |
| **Provincia** | Los votos de las y los senadores de cada provincia. |
| **Partido o alianza** y **Fin de mandato** | Solo en el Excel: los mismos totales por partido y por año de fin de mandato. |
| **Voto de cada senador** | Una fila por senador, con su provincia, su categoría y su voto en cada votación. |

![La página del informe de votaciones, abierta en el navegador (clasificación de ejemplo)](capturas/15_informe_votos.png)

Cada votación lleva un enlace al **acta** en el sitio del Senado. El Excel agrega la hoja *Senadores*, con el voto de cada uno, y un CSV con una fila por senador y votación, para armar tableros.

!!! atencion "Hay actas que todavía no se pueden leer"
    En las sesiones muy recientes, algunas actas tardan en publicarse con la lista nominal. El programa informa, en el apartado *Avisos* del resumen, cuántas de las actas pudo leer, y el informe incluye solo esas. Vuelva a generarlo unos días después para completarlo.

## Oficialismo y oposición

>> La clasificación la define usted, no el programa.

El Senado no publica quién es oficialismo y quién oposición: es una lectura política. Por eso **el programa no la decide**: la define cada usuario, y el informe lo aclara («no es una calificación del Senado»). Lo único que trae de fábrica es el bloque *La Libertad Avanza* como **Oficialismo**; todos los demás bloques quedan **Sin clasificar** hasta que usted los ubique. Hay cuatro categorías, de la más cercana al gobierno a la más lejana:

| Categoría | Quiénes |
|---|---|
| **Oficialismo** | Los bloques o senadores del gobierno. |
| **Simpatizante** | Dialoguistas que acompañan al gobierno. |
| **Oposición dialoguista** | Los que negocian con el gobierno pero se inclinan hacia la oposición. |
| **Oposición** | El resto de la oposición. |

Para definirla, presione **Oficialismo y oposición…**, debajo de *Votaciones de la sesión*. El programa lee primero el listado oficial de senadores (unos segundos) y abre esta ventana:

![La ventana «Oficialismo y oposición» (clasificación de ejemplo)](capturas/13_alineamientos.png)

1. En la pestaña **Por bloque** están todos los bloques, con la cantidad de senadores de cada uno. Marque uno o varios (con **Ctrl** o **Mayús**).
2. Presione la categoría que corresponde: **Oficialismo**, **Simpatizante**, **Oposición dialoguista**, **Oposición** o **Sin clasificar**.
3. Si un senador no vota como su bloque, abra la pestaña **Por senador**, márquelo y elija su categoría: lo que defina por senador **pisa** lo de su bloque. En esa lista, un punto (•) en la columna *Ajuste* indica que el senador tiene una categoría propia. **Que siga a su bloque** deshace el ajuste.
4. Presione **Guardar**. **Cancelar** descarta todo lo hecho en la ventana.

!!! consejo "También se puede cambiar en el Excel"
    En el Excel del informe, la hoja **Alineamientos** tiene una lista de bloques con su categoría en una lista desplegable, y la hoja *Senadores* una columna **Ajuste manual** para casos individuales. Al cambiar una celda, las demás hojas se recalculan solas, sin volver a generar el informe.

!!! atencion "Si no clasificó a nadie más"
    Con solo el oficialismo de fábrica, la tabla «Oficialismo y oposición» no tiene con qué comparar. El informe lo avisa («Todavía no se clasificó a los demás bloques…»). Defina las categorías antes de usar los números.

## Lo que suma la versión taquigráfica

>> Solo si la sesión ya se hizo.

Con **Versión taquigráfica** marcada, cada asunto del informe de sesión suma cómo terminó el tratamiento, las votaciones y la versión revisada del proyecto con las modificaciones aprobadas en el recinto. Con **Sumario de cada proyecto (lento)**, cada expediente suma además una lectura automática de su articulado: el objeto, qué dispone cada artículo, las leyes que toca, plazos y montos. Es una lectura mecánica, sin inteligencia artificial, y el informe aclara que hay que verificarla en el texto oficial.

En las tablas de expedientes de los informes de sesión y por tema hay además una columna **Autoría**, con el bloque de quienes firman cada proyecto (con más de tres bloques dice «Transversal»).

# Asuntos entrados

## Para qué sirve

>> Pestaña «Asuntos entrados».

Lee el **Diario de Asuntos Entrados** (DAE) digital del Senado desde una fecha y, en las consultas siguientes, trae solo lo nuevo. Permite ver de un vistazo qué ingresó y sumar al seguimiento lo que interesa.

![La pestaña «Asuntos entrados»](capturas/07_asuntos.png)

## Paso a paso

>> La fecha solo se usa la primera vez.

1. En **Desde** escriba la fecha de partida (dd/mm/aaaa). Solo se usa la primera vez; después se traen los asuntos nuevos.
2. En **Sumar**, elija qué agregar a lo publicado en el DAE:
   - **Sin DAE**: lo que ya entró por Mesa de Entradas y todavía no figura en un DAE, como las copias de cortesía. Aparece con DAE «Sin asignar».
   - **Oficiales Varios y Particulares**: esos dos orígenes, que no salen en los DAE.

   Sin tildar ninguna, se leen solo los DAE. Cada casilla hace la búsqueda un poco más lenta.
3. Presione **Buscar asuntos nuevos**.
4. Use los filtros **Tipos**, **Origen** y **Palabras** para achicar la lista: cambian al instante, sin volver a consultar el sitio.
5. En la pestaña **Expedientes** de la derecha, marque con la casilla ☐ los que le interesen (el ☐ del encabezado marca todos) y presione **Sumar los elegidos al seguimiento**, o use el clic derecho.

>> El informe es opcional.

Si necesita un documento, marque *Generar un informe de los asuntos (Word, HTML y PDF)* antes de buscar. **Ver la última revisión** vuelve a mostrar el resultado anterior.

# Resumen diario

## Para qué sirve

>> Opcional: cada usuario lo configura en su PC.

El programa puede armarle todos los días un resumen con las **novedades de su lista de seguimiento** y los **asuntos entrados nuevos**, para tenerlos al empezar el día sin abrir el programa. Le llega **por correo**, como un **aviso en la pantalla**, o de las dos formas.

![La ventana «Resumen diario»](capturas/09_correo.png)

## Paso a paso

>> Herramientas → Resumen diario (correo y aviso)…

1. Abra el menú **Herramientas → Resumen diario (correo y aviso)…**
2. Marque **Armar todos los días un resumen de novedades** y elija cómo recibirlo: **Enviarlo por correo**, **Mostrar un aviso en pantalla**, o las dos.
3. En **Tu correo** escriba la dirección donde quiere recibirlo (puede poner varias, separadas por coma) y la **hora**, por ejemplo `07:30`.
4. Elija qué **incluir**: las novedades del seguimiento (de toda la lista o solo de los grupos que marque) y los asuntos entrados, con los tipos y las palabras que le interesen.
5. Presione **Enviar una prueba** y revise que el correo llegó.
6. Presione **Guardar**.

## El correo y su cuenta de envío

>> Llega desde una cuenta de la oficina.

El resumen **no sale de su casilla personal**: lo manda una cuenta de correo de la oficina, creada solo para esto («Resumen parlamentario»). Usted no inicia sesión ni escribe contraseñas: solo indica en **Tu correo** dónde quiere recibirlo. Al pie de la ventana, el programa dice desde qué cuenta llega:

- **«Llega desde la cuenta de la oficina (…)»**: todo está listo.
- **«Falta la cuenta de envío de la oficina…»**: en esa PC todavía no se cargó la cuenta, y el correo no va a salir. El aviso en pantalla funciona igual. Pida a quien mantiene el programa que la cargue (ver el Anexo C), o, si le entregaron el archivo `cuenta_envio.txt`, use **Elegir archivo de la cuenta…** y selecciónelo.

La casilla **Enviarlo también los días sin novedades** hace que llegue un resumen aunque no haya nada nuevo; sin ella, esos días no se manda nada.

!!! consejo "Si el correo no llega"
    Presione **Enviar una prueba**. Si el programa dice «Correo de prueba enviado» y no lo ve, revise la carpeta de spam y márquelo como «No es spam»: los primeros correos de una cuenta nueva suelen caer ahí. Si el programa muestra un error, anótelo y avise a quien mantiene el programa.

!!! consejo "Si a esa hora la PC estaba apagada"
    El resumen se arma desde su PC. Si a la hora elegida la PC estaba apagada o sin su sesión iniciada, se arma apenas usted entra. Sale una sola vez por día.

## El aviso en pantalla

>> Aparece abajo a la derecha.

Si hay novedades, aparece una ventanita en la esquina inferior derecha, por encima de las demás, con un renglón por expediente («PE-99/26: Cambió la situación…») y la cantidad de asuntos entrados nuevos. Tiene tres botones:

![El aviso en pantalla del resumen diario](capturas/14_aviso.png)

- **Ver el resumen**: abre el resumen completo en el navegador, con los enlaces.
- **Abrir el programa**.
- **Cerrar**.

Los días sin novedades no aparece.

!!! consejo "No le quita novedades a la ventana"
    El correo lleva su propio registro. Lo que le avisa por correo también lo va a ver cuando presione **Revisar novedades** en la ventana.

>> Para dejar de recibirlo, desmarque la casilla.

Para dejar de recibirlo, vuelva a abrir la ventana, desmarque la primera casilla y presione **Guardar**.

# Menús y herramientas

## Archivo

>> Cambiar dónde se guardan los informes.

- **Generar informe** (Ctrl + Enter): lo mismo que el botón azul de la pestaña.
- **Abrir carpeta de informes** y **Cambiar carpeta de informes…**: dónde se guardan los Word, HTML y Excel.
- **Salir**.

## Herramientas

>> Úselas cuando algo falla.

- **Formatos de los informes…**: qué archivos guarda cada pestaña (Word, HTML, Excel, PDF y, en *Sesión*, el CSV para Power BI). Es lo mismo que el renglón **Formatos: … · cambiar** debajo de cada botón azul.
- **Resumen diario (correo y aviso)…**: ver el capítulo anterior.
- **Usar caché**: recuerda las páginas ya leídas para que las consultas repetidas sean más rápidas. Conviene dejarla marcada.
- **Guardar las páginas descargadas (diagnóstico)** y **Abrir carpeta de diagnóstico**: sirven para enviar a quien mantiene el programa lo que el programa vio, cuando un informe sale raro.
- **Abrir carpeta de configuración**: abre la carpeta donde el programa guarda sus ajustes, la lista de seguimiento y la caché.
- **Vaciar caché**: borra lo guardado y obliga a leer todo de nuevo. Úsela si ve datos viejos.

## Enlaces útiles y Ayuda

>> Accesos directos a los sitios oficiales.

**Enlaces útiles** abre en el navegador los buscadores de proyectos del Senado y de Diputados, la Constitución Nacional, los reglamentos de ambas cámaras, las versiones taquigráficas, las votaciones nominales y los planes de labor.

**Documentación** tiene dos opciones:

- **Manual de usuario**: abre este manual.
- **Metodología de cálculo**: abre un PDF que explica de dónde saca el programa cada dato, qué regla le aplica y cómo lo calcula, con las ecuaciones y su validación.

Los dos siguientes son las actualizaciones (el segundo aparece solo cuando corresponde):

- **Buscar actualizaciones**: consulta en el momento si hay una versión nueva, aunque ya haya avisado hoy.
- **Volver a la versión anterior**: aparece solo después de haber actualizado desde el programa. Pregunta si quiere volver a la versión que tenía antes; el programa se cierra y se abre solo con la anterior, y no vuelve a ofrecerle la que dejó, pero sí la próxima que se publique.

La **versión instalada** figura entre paréntesis en el título de la ventana, por ejemplo «Sistema de Información Parlamentaria (1.11.2)».
## Versiones nuevas

>> El programa avisa solo.

Al abrir, una vez por día, el programa se fija si hay una versión más nueva. Si la hay, pregunta **«¿Querés instalarla ahora?»**: con **Sí**, la descarga, se cierra, se actualiza y se vuelve a abrir solo. Con **No**, no vuelve a preguntar por esa versión (puede instalarla después desde *Ayuda → Buscar actualizaciones*). El aviso lista, además, **qué cambia** en la versión nueva.

![A la izquierda, El aviso de una versión nueva (versión de ejemplo)](capturas/20_avisos.png)

!!! atencion "Si el programa está en una carpeta compartida"
    Si no tiene permiso para escribir en la carpeta del programa, el aviso ofrece abrir la página de descarga. Avise a quien mantiene el programa.

>> Si el antivirus bloquea la versión nueva.

En las PCs donde el antivirus solo deja correr los programas aprobados por Informática (por su *huella*, un código único de cada archivo), una versión nueva todavía no aprobada puede quedar bloqueada. Para que no se quede sin programa, antes de reemplazarlo el programa **prueba** la versión nueva. Si el antivirus la bloquea:

- **no se toca el programa que usted tiene**: sigue funcionando como siempre;
- aparece el aviso **«Actualización bloqueada»**, con la **huella SHA-256** de la versión nueva, que además queda **copiada al portapapeles**;
- envíe esa huella a Informática (péguela en el correo o el pedido) para que aprueben la versión nueva, y vuelva a probar *Ayuda → Buscar actualizaciones* cuando se la confirmen.

!!! consejo "Si el .exe desaparece después de actualizar"
    Como red de seguridad, si el antivirus borrara el programa recién actualizado, se restaura solo la versión anterior. Si no abre, avise a Sistemas.

## Dónde quedan los archivos

>> Una carpeta por pestaña.

Dentro de la carpeta de informes, cada pestaña guarda sus archivos en su propia carpeta: **Expedientes**, **Por tema** (la búsqueda de expedientes por tema), **Búsqueda en masa** (los listados de reuniones, votaciones, sesiones y órdenes del día), **Seguimiento**, **Sesión**, **Asuntos entrados** y **Votaciones** (el informe de cómo votó cada grupo de senadores). El botón **Carpeta** abre la carpeta del último informe.

Otros archivos que el programa guarda para usted, en su carpeta de configuración, y que no hace falta tocar: la lista de seguimiento, la clasificación en oficialismo y oposición, la configuración del resumen diario y el último resumen armado (`ultimo_resumen.html`).

# Si algo no funciona

## Problemas frecuentes

>> Antes de avisar, pruebe estos pasos.

- **Una luz amarilla o roja arriba a la derecha**: ver «Las luces de conexión». Amarilla es la PC sin internet; roja es el sitio sin respuesta.
- **El correo del resumen diario no llega**: abra *Herramientas → Resumen diario (correo y aviso)…* y presione **Enviar una prueba**. Si dice que falta la cuenta de envío, hay que cargarla (ver el Anexo C). Si la prueba sale bien, revise la carpeta de spam.
- **Las tablas de votaciones dicen «Sin clasificar»**: falta definir quién es oficialismo y quién oposición; ver «Oficialismo y oposición».
- **Falta alguna votación en el informe de votaciones**: hay actas recientes que todavía no publican la lista nominal; vuelva a generarlo unos días después. Las votaciones artículo por artículo quedan afuera salvo que marque la casilla.
- **Apareció la ventana «Búsqueda en pausa»**: el sitio no respondió después de varios reintentos. Elija **Continuar** (omitir ese asunto), **Reintentar** o **Cancelar**; ver «Si el sitio no responde en medio de una búsqueda».

{{readme: Si algo no funciona}}

!!! consejo "Para pedir ayuda"
    Anote el número de expediente, la pestaña que usaba y el mensaje que apareció. Si puede, envíe la carpeta de diagnóstico (*Herramientas → Abrir carpeta de diagnóstico*).

# Anexo A. Novedades por versión

## Cambios recientes

>> Tomado del README de esta versión.

{{readme-novedades}}

## Historial de versiones

>> Todas las versiones, con su número.

{{readme: Historial de versiones}}

# Anexo B. Glosario

## Términos usados en el programa

>> Definiciones breves, en lenguaje llano.

**Expediente.** El número con que se identifica un proyecto o una comunicación oficial (por ejemplo, S-351/25: presentado en el Senado, número 351, año 2025).

**Giro.** El envío de un expediente a una o más comisiones para que lo estudien.

**Dictamen.** La opinión de la comisión sobre el proyecto. Se imprime en una **Orden del Día (OD)**.

**Orden del Día (OD).** El documento impreso con uno o más dictámenes, que queda en condiciones de ser tratado en el recinto.

**Plan de labor.** La lista de temas que el Plenario de Labor Parlamentaria acuerda tratar en una sesión.

**DAE.** El Diario de Asuntos Entrados: la lista de los asuntos que ingresan al Senado.

**Versión taquigráfica (VT).** La transcripción oficial de lo dicho en una sesión o reunión.

**Media sanción.** La aprobación por una de las dos cámaras; el proyecto pasa a la otra.

**Caducidad.** El vencimiento de un proyecto que no obtuvo sanción en el plazo que fija la ley.

**Caché.** La memoria del programa con las páginas ya leídas, para no pedirlas otra vez.

**Acta de votación.** El registro de una votación del recinto. Las nominales traen cómo votó cada senador: afirmativo, negativo, abstención o ausente.

**Oficialismo, Simpatizante, Oposición dialoguista y Oposición.** Las cuatro categorías con que el programa agrupa a los senadores en el informe de votaciones. No son una clasificación oficial: la define cada usuario (ver «Oficialismo y oposición»).

**Resumen diario.** El resumen de novedades del seguimiento y de asuntos entrados que el programa arma todos los días, por correo o con un aviso en pantalla.


# Anexo C. Cuenta de envío del correo

## Para quien mantiene el programa

>> Se hace una vez; los usuarios no tocan nada.

Esta sección es para quien administra el programa. El **resumen diario** sale desde **una cuenta de Gmail de la oficina, creada solo para esto**. Se configura una vez, y los usuarios solo escriben dónde quieren recibirlo.

!!! paso "Configurar la cuenta, una sola vez"
    1. En la cuenta de Gmail de la oficina, active la **verificación en dos pasos** y cree una **contraseña de aplicación** (16 letras) en la página de contraseñas de aplicación de Google.
    2. Junto a `InformeExpediente.exe` (en la carpeta compartida, o en cada PC), cree un archivo **`cuenta_envio.txt`** con la dirección de la cuenta en el primer renglón y la contraseña de aplicación en el segundo.
    3. Abra el programa, *Herramientas → Resumen diario*, y compruebe que al pie dice «Llega desde la cuenta de la oficina». Presione **Enviar una prueba**.

!!! atencion "La cuenta no va dentro del programa"
    El `.exe` se publica en Releases: si llevara la cuenta adentro, cualquiera que lo descargue podría sacarla. Por eso vive en `cuenta_envio.txt`, que no se sube al repositorio. Como cualquiera con acceso a ese archivo podría leer la contraseña, la cuenta tiene que servir **solo** para esto; si se filtra, se borra esa contraseña de aplicación en Google y se crea otra.

>> Si cambia la contraseña de la cuenta.

**Si se cambia la contraseña de la cuenta**, Google borra sus contraseñas de aplicación: hay que crear una nueva y reemplazarla en `cuenta_envio.txt`. No hace falta recompilar ni reinstalar nada.

Otros datos útiles:

- **Tarea programada.** Al guardar, Windows crea la tarea «Informe de Expedientes - resumen diario», que a la hora elegida corre el programa sin ventana. Si la PC estaba apagada, el resumen se arma apenas el usuario entra; sale una sola vez por día.
- **Límite y registros.** Gmail admite unos 500 envíos por día. Lo que pasa en cada envío queda en `correo.log`, en la carpeta de configuración.

# Anexo D. Uso avanzado

## Línea de comandos

>> Solo para quien administra el programa.

Esta sección es para quien mantiene o automatiza el programa; no es necesaria para el uso diario.

{{readme: Línea de comandos}}
