import re
import shutil
from email import policy
from email.parser import BytesParser
from pathlib import Path

from comparador.__main__ import main
from comparador.modelos import Solicitud

SOLICITUD = Solicitud.desde_yaml(Path("data/solicitud.yaml"))  # fecha de hoy, como el CLI


def _gold(lake):
    return SOLICITUD.ruta(lake, "gold")


def test_el_reporte_muestra_lo_necesario_para_decidir(lake):
    for nombre in ("reporte.md", "reporte.html"):
        reporte = (_gold(lake) / nombre).read_text(encoding="utf-8")
        assert "Recomendada: A" in reporte
        assert "No comparable: kVA PRP frente a kW COP" in reporte
        assert "Duplicado de A" in reporte
        assert "Cumple: 1.250 kW COP; USD 187.000; falta garantía" in reporte
        assert "consultar potencia en kW COP, garantía" in reporte
        assert "35 días, la más lenta" in reporte
        assert "Potencia nominal: 1.500 kVA (Prime / PRP)" in reporte  # evidencia citada


def test_el_texto_de_las_cotizaciones_se_escapa(tmp_path):
    entrada = tmp_path / "entrada"
    shutil.copytree("data/cotizaciones", entrada)
    a = entrada / "cotizacion_A.txt"
    texto = a.read_text(encoding="utf-8").replace(
        "12 meses desde la puesta en marcha", "12 meses <script>alert(1)</script>"
    )
    a.write_text(texto, encoding="utf-8")

    assert main(["--entrada", str(entrada), "--lake", str(tmp_path / "lake")]) == 0
    gold = _gold(tmp_path / "lake")
    html = (gold / "reporte.html").read_text(encoding="utf-8")
    md = (gold / "reporte.md").read_text(encoding="utf-8")
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script>" not in html and "<script>" not in md


def test_solo_dos_borradores_no_enviados(lake):
    borradores = sorted((_gold(lake) / "borradores").glob("*.eml"))
    assert [b.name for b in borradores] == ["consulta_B.eml", "consulta_C.eml"]

    pedidos = {}
    for ruta in borradores:
        mensaje = BytesParser(policy=policy.default).parse(ruta.open("rb"))
        assert mensaje["X-Estado"] == "BORRADOR - NO ENVIADO"
        assert mensaje["Subject"].startswith("[BORRADOR]")
        assert mensaje["To"] is None  # lo completa una persona
        cuerpo = mensaje.get_body().get_content()
        pedidos[mensaje["X-Oferta"]] = [l for l in cuerpo.splitlines() if l.startswith("- ")]

    assert len(pedidos["B"]) == 2
    assert "1.500 kVA PRP" in pedidos["B"][0] and "kW COP" in pedidos["B"][0]
    assert pedidos["B"][1].startswith("- Garantía")
    assert len(pedidos["C"]) == 1 and pedidos["C"][0].startswith("- Garantía")


def test_el_codigo_no_importa_librerias_de_envio():
    envio = re.compile(
        r"^\s*(import|from)\s+(smtplib|imaplib|poplib|boto3|botocore|sendgrid|yagmail)\b", re.M
    )
    for archivo in Path("comparador").rglob("*.py"):
        assert not envio.search(archivo.read_text(encoding="utf-8")), archivo
