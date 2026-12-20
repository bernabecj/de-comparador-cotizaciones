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


def test_ejecucion_por_defecto_termina_con_cero(capsys):
    assert main([]) == 0
    assert "modo:      reglas" in capsys.readouterr().out


def test_se_ejecuta_como_modulo():
    resultado = subprocess.run(
        [sys.executable, "-m", "comparador", "--modo", "simulado"],
        capture_output=True,
        text=True,
    )
    assert resultado.returncode == 0
    assert "simulado" in resultado.stdout
