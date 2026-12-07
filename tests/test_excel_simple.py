"""Excel simplificado (core/excel_simple.py): se entiende de un vistazo y no pierde datos."""
import pandas as pd
import pytest
from openpyxl import load_workbook

from core.control import generar_control
from core.excel_simple import escribir_excel_simple


@pytest.fixture(scope="module")
def libro(archivos_sinteticos, tmp_path_factory):
    cruce, sap = archivos_sinteticos
    resultado = generar_control(cruce, [sap])
    ruta = tmp_path_factory.mktemp("simple") / "simple.xlsx"
    escribir_excel_simple(resultado, str(ruta))
    return resultado, ruta, load_workbook(ruta)


def test_hojas_en_orden_y_sin_siat(libro):
    _, ruta, wb = libro
    assert wb.sheetnames == ["RESUMEN", "OBSERVACIONES", "NETVALLE", "SAP"]
    texto = " ".join(str(c.value) for fila in wb["RESUMEN"].iter_rows() for c in fila if c.value is not None).upper()
    assert "SIAT" not in texto and "RESULTADO GENERAL" not in texto


def test_resumen_responde_si_todo_esta_cargado(libro):
    resultado, _, wb = libro
    ws = wb["RESUMEN"]
    veredicto = str(ws["A4"].value)
    pendientes = resultado.pendientes_sap
    if pendientes:
        assert f"{pendientes} FACTURA(S) DE NETVALLE NO TIENEN LA CARGA CORRECTA EN SAP" in veredicto
    else:
        assert "TODO LO DE NETVALLE ESTÁ CARGADO EN SAP" in veredicto
    etiquetas = {str(ws.cell(f, 1).value): ws.cell(f, 2).value for f in range(8, 14) if ws.cell(f, 1).value}
    tarjetas = {str(f["CONTROL"]).upper(): f for _, f in resultado.ejecutivo.iterrows()}
    assert etiquetas["Facturas válidas en NETVALLE"] == tarjetas["RESULTADO GENERAL"]["CANTIDAD"]
    assert etiquetas["Con carga correcta en SAP"] == tarjetas["NETVALLE VS SAP"]["CANTIDAD"]
    assert etiquetas["Para revisar (detalle en la hoja OBSERVACIONES)"] == pendientes
    assert etiquetas["Libros exentos (no requieren carga)"] == tarjetas["LIBROS EXENTOS"]["CANTIDAD"]


@pytest.mark.parametrize("hoja,attr", [("OBSERVACIONES", "observaciones"), ("NETVALLE", "netvalle"), ("SAP", "sap")])
def test_no_pierde_filas_ni_columnas(libro, hoja, attr):
    resultado, ruta, _ = libro
    original = getattr(resultado, attr)
    leido = pd.read_excel(ruta, sheet_name=hoja, dtype=object, keep_default_na=False)
    if hoja == "NETVALLE":
        leido = leido.drop(columns=["PARA REVISAR"])
    assert len(leido) == len(original)
    assert set(leido.columns) == set(original.columns)


def test_columnas_tecnicas_ocultas_pero_presentes(libro):
    _, _, wb = libro
    ws = wb["NETVALLE"]
    cab = {c.value: c.column_letter for c in ws[1]}
    assert ws.column_dimensions[cab["LLAVE CONTROL"]].hidden            # técnica: oculta
    assert ws.column_dimensions[cab["SALDO IVA SAP"]].hidden
    assert not ws.column_dimensions[cab["RESULTADO CONTROL"]].hidden    # lo importante: visible
    assert not ws.column_dimensions[cab["Nº DE FACTURA"]].hidden
    assert list(cab)[:3] == ["PUNTO DE EMISIÓN", "Nº DE FACTURA", "FECHA"]  # lo primero que se lee


def test_observadas_quedan_marcadas_para_revisar(libro):
    resultado, ruta, _ = libro
    nv = pd.read_excel(ruta, sheet_name="NETVALLE", dtype=object, keep_default_na=False)
    marcadas = nv[nv["PARA REVISAR"] == "SÍ"]
    obs = resultado.observaciones
    limpio = lambda f: str(f).strip().removesuffix(".0")
    en_netvalle = {(str(p), limpio(f)) for p, f in zip(nv["PUNTO DE EMISIÓN"], nv["Nº DE FACTURA"])}
    esperadas = {(str(p), limpio(f)) for p, f in zip(obs["PUNTO"], obs["FACTURA"]) if limpio(f) not in ("", "None", "nan")} & en_netvalle
    assert esperadas, "el caso sintético debe tener al menos una observación ligada a NETVALLE"
    reales = {(str(p), limpio(f)) for p, f in zip(marcadas["PUNTO DE EMISIÓN"], marcadas["Nº DE FACTURA"])}
    assert esperadas <= reales


def test_fechas_sin_horas(libro):
    _, _, wb = libro
    ws = wb["NETVALLE"]
    cab = {c.value: c.column_letter for c in ws[1]}
    celda = ws[f"{cab['FECHA']}2"]
    assert celda.number_format == "dd/mm/yyyy"


def test_sin_observaciones_muestra_mensaje_verde(archivos_sinteticos, tmp_path):
    cruce, sap = archivos_sinteticos
    r = generar_control(cruce, [sap])
    r.observaciones = r.observaciones.iloc[0:0]
    ruta = tmp_path / "vacio.xlsx"
    escribir_excel_simple(r, str(ruta))
    ws = load_workbook(ruta)["OBSERVACIONES"]
    assert "Sin observaciones" in str(ws["A2"].value)
