import subprocess
import sys

import pytest

from comparador.__main__ import main


def test_help_termina_con_cero(capsys):
    with pytest.raises(SystemExit) as salida:
        main(["--help"])
    assert salida.value.code == 0
    ayuda = capsys.readouterr().out
    for opcion in ("--entrada", "--solicitud", "--lake", "--modo"):
        assert opcion in ayuda


def test_modo_invalido_termina_con_dos():
    with pytest.raises(SystemExit) as salida:
        main(["--modo", "invalido"])
    assert salida.value.code == 2


def test_ejecucion_escribe_bronze(tmp_path, capsys):
    assert main(["--lake", str(tmp_path)]) == 0
    salida = capsys.readouterr().out
    assert "bronze: 4 documentos" in salida
    assert "0 sospechosas" in salida
    assert (tmp_path / "bronze" / "solicitud=caso-generador" / "lineas.parquet").exists()


def test_solicitud_inexistente_termina_con_uno(tmp_path, capsys):
    codigo = main(["--lake", str(tmp_path), "--solicitud", str(tmp_path / "no_existe.yaml")])
    assert codigo == 1
    assert "error:" in capsys.readouterr().err


def test_formato_no_soportado_termina_con_uno(tmp_path, capsys):
    entrada = tmp_path / "entrada"
    entrada.mkdir()
    (entrada / "cotizacion_X.docx").write_bytes(b"x")
    codigo = main(["--entrada", str(entrada), "--lake", str(tmp_path / "lake")])
    assert codigo == 1
    assert "formato no soportado" in capsys.readouterr().err


def test_se_ejecuta_como_modulo(tmp_path):
    resultado = subprocess.run(
        [sys.executable, "-m", "comparador", "--modo", "simulado", "--lake", str(tmp_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert resultado.returncode == 0
    assert "modo simulado" in resultado.stdout
