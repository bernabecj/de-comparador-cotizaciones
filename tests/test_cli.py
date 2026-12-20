from pathlib import Path

import pytest

from comparador.__main__ import main


def test_help_muestra_las_opciones(capsys):
    with pytest.raises(SystemExit) as salida:
        main(["--help"])
    assert salida.value.code == 0
    ayuda = capsys.readouterr().out
    for opcion in ("--entrada", "--solicitud", "--lake", "--modo"):
        assert opcion in ayuda


def test_ejecucion_del_caso(tmp_path, capsys):
    assert main(["--lake", str(tmp_path), "--fecha", "2026-01-05"]) == 0
    salida = capsys.readouterr().out
    assert "bronze: 4 documentos" in salida
    assert (
        "silver: 16 campos (14 extraídos, 2 no indicados, 0 no verificados, 0 ambiguos)" in salida
    )
    assert "silver: 4 ofertas, 1 duplicadas" in salida
    assert "calidad: suite ofertas OK" in salida
    particion = Path("anio=2026", "mes=01", "dia=05", "solicitud=caso-generador")
    for capa, archivo in [
        ("bronze", "lineas.parquet"),
        ("silver", "ofertas.parquet"),
        ("calidad", "ofertas.json"),
        ("gold", "reporte.html"),
    ]:
        assert (tmp_path / capa / particion / archivo).exists()


def test_errores_terminan_con_uno_sin_traza(tmp_path, capsys):
    assert main(["--lake", str(tmp_path), "--solicitud", str(tmp_path / "no.yaml")]) == 1

    entrada = tmp_path / "entrada"
    entrada.mkdir()
    (entrada / "cotizacion_X.docx").write_bytes(b"x")
    assert main(["--entrada", str(entrada), "--lake", str(tmp_path / "lake")]) == 1
    assert "formato no soportado" in capsys.readouterr().err
