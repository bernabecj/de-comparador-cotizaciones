import json

import comparador.__main__ as cli
from comparador.calidad.puerta import validar_ofertas
from tests.test_silver import SOLICITUD, tabla_del_caso


def _informe(lake):
    return SOLICITUD.ruta(lake, "calidad") / "ofertas.json"


def test_la_suite_pasa_con_el_caso(tmp_path):
    resultado = validar_ofertas(tabla_del_caso(tmp_path), tmp_path, SOLICITUD)

    assert resultado.exito
    assert resultado.fallidas == []
    informe = json.loads(_informe(tmp_path).read_text(encoding="utf-8"))
    assert informe["exito"] and informe["ofertas_validadas"] == 3  # A2 no se valida


def _sin_deduplicar(tabla):
    tabla["duplicada_de"] = None


def _unidad_desconocida(tabla):
    tabla.loc[tabla["oferta"] == "C", "unidad_potencia"] = "MW"


def _numero_mal_leido(tabla):
    tabla.loc[tabla["oferta"] == "A", "potencia"] = 1.2  # "1.200" leído como decimal


def test_cada_simulacro_hace_fallar_la_puerta(tmp_path):
    tabla = tabla_del_caso(tmp_path)
    esperado = {
        _unidad_desconocida: "expect_column_values_to_be_in_set (unidad_potencia)",
        _numero_mal_leido: "expect_column_values_to_be_between (potencia)",
        _sin_deduplicar: "expect_column_values_to_be_unique (sha256)",
    }
    for corromper, fallida in esperado.items():
        copia = tabla.copy()
        corromper(copia)
        resultado = validar_ofertas(copia, tmp_path, SOLICITUD)
        assert not resultado.exito, corromper.__name__
        assert fallida in resultado.fallidas


def test_si_la_puerta_falla_no_hay_gold(tmp_path, monkeypatch, capsys):
    original = cli.consolidar_ofertas

    def consolidar_sin_deduplicar(*args):
        ofertas = original(*args)
        for oferta in ofertas:
            oferta.duplicada_de = None
        return ofertas

    assert cli.main(["--lake", str(tmp_path)]) == 0  # primera corrida del día: hay gold
    assert SOLICITUD.ruta(tmp_path, "gold").exists()

    monkeypatch.setattr(cli, "consolidar_ofertas", consolidar_sin_deduplicar)
    assert cli.main(["--lake", str(tmp_path)]) == 1  # misma fecha, ahora falla la puerta
    assert "calidad: FALLA suite ofertas" in capsys.readouterr().err
    assert _informe(tmp_path).exists()
    assert not SOLICITUD.ruta(tmp_path, "gold").exists()  # no queda el gold anterior
