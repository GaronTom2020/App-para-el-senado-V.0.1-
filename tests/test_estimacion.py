from informe_expedientes import estimacion as e


def test_cada_casilla_suma_tiempo():
    base = e.expedientes(1, False, False, False, False, False)
    assert e.expedientes(1, True, False, False, False, False) > base
    assert e.expedientes(1, True, True, False, False, False) > e.expedientes(1, True, False, False, False, False)
    assert e.expedientes(3, True, True, True, True, True) == 3 * e.expedientes(1, True, True, True, True, True)


def test_masa_depende_del_periodo_y_de_leer_el_texto():
    assert e.masa("reuniones", 12, True) > e.masa("reuniones", 12, False) > e.masa("reuniones", 1, False)
    assert e.masa("votaciones", 12, False) < e.masa("reuniones", 12, True)


def test_formato_del_tiempo():
    assert e.texto(3) == "unos segundos"
    assert e.texto(42) == "~40 s"
    assert e.texto(120) == "~2 min"
    assert e.texto(90) == "~1 min 30 s"
    assert e.texto(3900) == "~1 h 5 min"


def test_el_restante_baja_con_el_tiempo_y_se_corrige_con_el_avance():
    assert e.restante(100, 0) == 100
    assert e.restante(100, 40) == 60
    assert e.restante(100, 150) == 0                           # se pasó de lo estimado: «terminando»
    # Iba más lento de lo supuesto: 20 de 100 en 100 s → por el avance faltarían 400 s; la estimación decía 0.
    # El resultado es un punto intermedio que se acerca al avance real a medida que avanza.
    assert 0 < e.restante(100, 100, 20, 100) < 400
    assert e.restante(100, 100, 80, 100) < e.restante(100, 100, 20, 100)
    # Una etapa terminada no dice nada de las que faltan: queda la estimación.
    assert e.restante(100, 60, 10, 10) == 40


def test_el_reloj_se_muestra_como_minutos_y_segundos():
    assert e.reloj(105) == "01:45" and e.reloj(7) == "00:07" and e.reloj(0) == "00:00"
    assert e.reloj(3900) == "1:05:00"
    assert e.reloj(103, 5) == "01:45"
