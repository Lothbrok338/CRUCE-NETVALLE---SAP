"""Excel final simplificado: se entiende de un vistazo.

Responde una sola pregunta: ¿todo lo de NETVALLE está cargado en SAP? No incluye el cruce con el SIAT.
No borra datos: las columnas técnicas de NETVALLE y SAP siguen en el archivo, agrupadas y ocultas
(botón "+" arriba de las columnas o el botón 2 del margen izquierdo para mostrarlas).

El exportador original (core/excel.py) no se toca: sigue siendo la referencia contra el código de Colab.
"""
import re

import pandas as pd

from core.texto import normalizar_texto

AZUL = "#1F4E78"
VERDE_F, VERDE_T = "#E2F0D9", "#20613C"
ROJO_F, ROJO_T = "#FCE4D6", "#9C0006"
AZUL_F = "#DDEBF7"
GRIS_F, GRIS_T = "#EDEDED", "#595959"

# Lo primero que se ve en cada hoja; el resto de columnas queda al final, oculto.
VISIBLES_OBSERVACIONES = [
    "FACTURA", "PUNTO", "FECHA NETVALLE", "TOTAL FACTURA NETVALLE Bs", "QUÉ PASÓ", "QUÉ REVISAR",
    "IVA ESPERADO Bs", "IVA SAP Bs", "IT ESPERADO Bs", "IT SAP Bs", "ASIENTO SAP", "FECHA SAP",
]
VISIBLES_NETVALLE = [
    "PUNTO DE EMISIÓN", "Nº DE FACTURA", "FECHA", "NOMBRE O RAZÓN SOCIAL DEL CLIENTE", "TOTAL FACTURA (A)", "ESTADO",
    "RESULTADO CONTROL", "TRATAMIENTO TRIBUTARIO", "IVA ESPERADO", "IVA SAP ORIGINAL", "DIFERENCIA IVA",
    "IT ESPERADO", "IT SAP ORIGINAL", "DIFERENCIA IT",
]
VISIBLES_SAP = [
    "TIPO REPORTE", "LLAVE CONTROL", "Cuenta de mayor", "Nom.larg.cta.mayor", "Asiento contable", "Fe.contab.",
    "Impte.moneda socied.", "Txt.pos.reg.diario", "Referencia asignac.", "ERROR DE LECTURA",
]

MONETARIOS = (
    "IVA ESPERADO", "IVA SAP", "DIFERENCIA IVA", "SALDO IVA", "IT ESPERADO", "IT SAP", "DIFERENCIA IT", "SALDO IT",
    "TOTAL FACTURA", "TOTAL VENTA", "TOTAL DECLARABLE", "DESCUENTO", "AJUSTE POSTERIOR", "IMPORTE NETO",
    "BASE CREDITO", "BASE PARA DEBITO", "DEBITO FISCAL", "IMPTE.MONEDA", "IMPORTE NORMALIZADO", "IMPORTE BS",
)
TEXTOS = {"CODIGO AUXILIAR", "LLAVE CONTROL", "LLAVE REPORTADA SAP", "CUENTA DE MAYOR"}


def _norm(s) -> str:
    return str(s).strip().upper()


def _tarjetas(ejecutivo: pd.DataFrame) -> dict:
    """CONTROL (en mayúsculas) -> fila. Los nombres llegan como 'NETVALLE vs SAP'."""
    return {_norm(f["CONTROL"]): f for _, f in ejecutivo.iterrows()}


def _num(v):
    return None if v is None or pd.isna(v) else v


def _clave_factura(punto, factura) -> str:
    """'SFC551|8708' sin importar si la factura llegó como 8708, '8708' o 8708.0."""
    f = re.sub(r"\.0+$", "", str(factura).strip())
    return f"{str(punto).strip()}|{f}"


def _marcar_para_revisar(netvalle: pd.DataFrame, observaciones: pd.DataFrame) -> pd.DataFrame:
    """Agrega 'PARA REVISAR' = 'SÍ' a las facturas de NETVALLE que figuran en OBSERVACIONES."""
    nv = netvalle.copy()
    if observaciones.empty or "LLAVE CONTROL" not in nv.columns or not {"FACTURA", "PUNTO"} <= set(observaciones.columns):
        nv["PARA REVISAR"] = ""
        return nv
    en_obs = {_clave_factura(p, f) for p, f in zip(observaciones["PUNTO"], observaciones["FACTURA"])}
    base = nv["LLAVE CONTROL"].astype(str).str.rsplit("|", n=1).str[0]  # PUNTO|FACTURA|AAAAMMDD -> PUNTO|FACTURA
    base = base.map(lambda k: _clave_factura(*k.split("|", 1)) if "|" in k else k)
    nv["PARA REVISAR"] = base.isin(en_obs).map({True: "SÍ", False: ""})
    return nv


def _ordenar(df: pd.DataFrame, visibles: list):
    vis = [c for c in visibles if c in df.columns]
    resto = [c for c in df.columns if c not in vis]
    return df[vis + resto], len(vis)


def _escribir_datos(writer, nombre, df, n_visibles, color_tab, color_enc, fijar_cols=0):
    """Escribe una hoja de datos: encabezado de color, anchos, formatos por columna y columnas técnicas agrupadas."""
    df.to_excel(writer, sheet_name=nombre, index=False)
    ws, wb = writer.sheets[nombre], writer.book
    enc = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": color_enc, "align": "center",
                         "valign": "vcenter", "text_wrap": True, "border": 1, "border_color": "#FFFFFF"})
    moneda = wb.add_format({"num_format": "#,##0.00", "align": "right"})
    fecha = wb.add_format({"num_format": "dd/mm/yyyy", "align": "center"})
    texto = wb.add_format({"num_format": "@"})
    envuelto = wb.add_format({"text_wrap": True, "valign": "top"})

    ws.set_tab_color(color_tab)
    ws.hide_gridlines(2)
    ws.set_landscape()          # al imprimir: horizontal, una página de ancho y encabezado repetido
    ws.fit_to_pages(1, 0)
    ws.repeat_rows(0)
    ws.set_row(0, 36)
    ws.freeze_panes(1, fijar_cols)
    for i, c in enumerate(df.columns):
        ws.write(0, i, str(c), enc)
    if len(df.columns):
        ws.autofilter(0, 0, max(len(df), 1), len(df.columns) - 1)

    muestra = df.head(250)
    for i, c in enumerate(df.columns):
        n = normalizar_texto(c)
        largos = muestra[c].dropna().astype(str).map(len)
        ancho = min(max((int(largos.max()) if not largos.empty else 0) + 2, len(str(c)) + 2, 11), 46)
        fmt = None
        if any(p in n for p in MONETARIOS):
            fmt = moneda
        elif "FECHA" in n or n.startswith("FE."):
            fmt = fecha
            ancho = 12
        elif n in TEXTOS or "ASIENTO" in n:
            fmt = texto
        if i < n_visibles:
            ws.set_column(i, i, ancho, fmt)
        else:  # columnas técnicas: siguen en el archivo, agrupadas y ocultas
            ws.set_column(i, i, ancho, fmt, {"level": 1, "hidden": True})
    if n_visibles < len(df.columns):
        ws.set_column(len(df.columns), len(df.columns), None, None, {"collapsed": True})
    return ws, wb, envuelto


def _hoja_resumen(writer, resultado):
    wb = writer.book
    ws = wb.add_worksheet("RESUMEN")
    writer.sheets["RESUMEN"] = ws
    t = _tarjetas(resultado.ejecutivo)
    sap, revisar = t.get("NETVALLE VS SAP"), t.get("FACTURAS PARA REVISAR")
    general, exentos, ajustes = t.get("RESULTADO GENERAL"), t.get("LIBROS EXENTOS"), t.get("AJUSTES SAP NEUTRALIZADOS")

    ws.hide_gridlines(2)
    ws.set_column("A:A", 50)
    ws.set_column("B:B", 16)
    ws.set_column("C:C", 24)
    ws.set_landscape()
    ws.fit_to_pages(1, 1)

    if sap is None or revisar is None:  # respaldo: sin las tarjetas esperadas se escribe la tabla tal cual
        resultado.ejecutivo.to_excel(writer, sheet_name="RESUMEN", index=False, startrow=0)
        ws.set_tab_color(AZUL)
        return

    pendientes = int(revisar["CANTIDAD"] or 0)
    ok = pendientes == 0 and "REVISAR" not in _norm(sap["RESULTADO"])
    f_titulo = wb.add_format({"bold": True, "font_size": 18, "font_color": AZUL})
    f_sub = wb.add_format({"italic": True, "font_color": GRIS_T, "font_size": 11})
    f_veredicto = wb.add_format({
        "bold": True, "font_size": 17, "align": "center", "valign": "vcenter", "text_wrap": True,
        "bg_color": VERDE_F if ok else ROJO_F, "font_color": VERDE_T if ok else ROJO_T,
    })
    f_detalle = wb.add_format({
        "font_size": 12, "align": "center", "valign": "vcenter", "text_wrap": True,
        "bg_color": VERDE_F if ok else ROJO_F, "font_color": VERDE_T if ok else ROJO_T,
    })
    f_enc = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": AZUL, "align": "center", "valign": "vcenter"})
    f_enc_izq = wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": AZUL, "valign": "vcenter"})
    borde = {"bottom": 1, "bottom_color": "#D9D9D9", "valign": "vcenter", "font_size": 12}
    f_et = wb.add_format(dict(borde))
    f_et_rojo = wb.add_format(dict(borde, bold=True, font_color=ROJO_T))
    f_cant = wb.add_format(dict(borde, num_format="#,##0", align="right", bold=True))
    f_cant_rojo = wb.add_format(dict(borde, num_format="#,##0", align="right", bold=True, font_color=ROJO_T))
    f_bs = wb.add_format(dict(borde, num_format="#,##0.00", align="right"))
    f_bs_rojo = wb.add_format(dict(borde, num_format="#,##0.00", align="right", font_color=ROJO_T))
    f_pie = wb.add_format({"font_color": GRIS_T, "font_size": 10, "text_wrap": True, "valign": "top"})

    ws.set_tab_color("#548235" if ok else "#C00000")
    ws.write("A1", "Control NETVALLE vs SAP", f_titulo)
    ws.write("A2", "¿Todo lo que está en NETVALLE se cargó en SAP?", f_sub)
    ws.set_row(0, 28)

    ws.set_row(3, 46)
    ws.set_row(4, 40)
    if ok:
        ws.merge_range("A4:C4", "✔ TODO LO DE NETVALLE ESTÁ CARGADO EN SAP", f_veredicto)
        ws.merge_range("A5:C5", "Todas las facturas que requieren IVA/IT tienen su carga correcta en SAP.", f_detalle)
    else:
        ws.merge_range("A4:C4", f"⚠ {pendientes} FACTURA(S) DE NETVALLE NO TIENEN LA CARGA CORRECTA EN SAP", f_veredicto)
        ws.merge_range("A5:C5", str(revisar["QUÉ SIGNIFICA"] or "El detalle está en la hoja OBSERVACIONES."), f_detalle)

    ws.set_row(6, 24)
    ws.write("A7", "", f_enc_izq)
    ws.write("B7", "CANTIDAD", f_enc)
    ws.write("C7", "TOTAL Bs", f_enc)
    filas = [
        ("Facturas válidas en NETVALLE", general, False),
        ("Con carga correcta en SAP", sap, False),
        ("Para revisar (detalle en la hoja OBSERVACIONES)", revisar, pendientes > 0),
        ("Libros exentos (no requieren carga)", exentos, False),
    ]
    if ajustes is not None and int(ajustes["CANTIDAD"] or 0) > 0:
        filas.append(("Ajustes SAP neutralizados (original + reverso = 0)", ajustes, False))
    fila = 7
    for etiqueta, f, rojo in filas:
        ws.set_row(fila, 26)
        ws.write(fila, 0, etiqueta, f_et_rojo if rojo else f_et)
        cant, total = (_num(f["CANTIDAD"]), _num(f["TOTAL FACTURAS Bs"])) if f is not None else (None, None)
        ws.write(fila, 1, "—" if cant is None else cant, f_cant_rojo if rojo else f_cant)
        ws.write(fila, 2, "—" if total is None else total, f_bs_rojo if rojo else f_bs)
        fila += 1

    ws.set_row(fila + 1, 46)
    ws.merge_range(
        fila + 1, 0, fila + 1, 2,
        "Hojas: OBSERVACIONES = lo que hay que revisar · NETVALLE = detalle por factura · "
        "SAP = movimientos leídos de SAP. Las columnas técnicas están agrupadas y ocultas (botón + arriba de las columnas).",
        f_pie,
    )


def escribir_excel_simple(resultado, ruta):
    """Escribe el libro simplificado a partir de un ResultadoControl."""
    obs = resultado.observaciones.reset_index(drop=True)
    netvalle = _marcar_para_revisar(resultado.netvalle, obs)
    # PARA REVISAR va junto al resultado del control
    visibles_nv = list(VISIBLES_NETVALLE)
    if "RESULTADO CONTROL" in visibles_nv:
        visibles_nv.insert(visibles_nv.index("RESULTADO CONTROL") + 1, "PARA REVISAR")

    with pd.ExcelWriter(
        ruta, engine="xlsxwriter", engine_kwargs={"options": {"strings_to_urls": False}},
        datetime_format="dd/mm/yyyy", date_format="dd/mm/yyyy",  # sin horas "00:00:00"
    ) as writer:
        _hoja_resumen(writer, resultado)

        # ---- OBSERVACIONES
        df_obs, n_obs = _ordenar(obs, VISIBLES_OBSERVACIONES)
        ws, wb, envuelto = _escribir_datos(writer, "OBSERVACIONES", df_obs, n_obs, "#C00000", "#C00000")
        for nombre in ("QUÉ PASÓ", "QUÉ REVISAR"):
            if nombre in df_obs.columns:
                i = list(df_obs.columns).index(nombre)
                ws.set_column(i, i, 52, envuelto)
        for fila in range(1, len(df_obs) + 1):
            ws.set_row(fila, 48)
        if df_obs.empty:
            ws.merge_range(1, 0, 1, max(n_obs - 1, 1), "✔ Sin observaciones: todo lo de NETVALLE está cargado en SAP.",
                           wb.add_format({"bold": True, "font_color": VERDE_T, "bg_color": VERDE_F, "font_size": 12}))
            ws.set_row(1, 30)

        # ---- NETVALLE
        df_nv, n_nv = _ordenar(netvalle, visibles_nv)
        ws, wb, _ = _escribir_datos(writer, "NETVALLE", df_nv, n_nv, AZUL, AZUL, fijar_cols=2)
        cols = list(df_nv.columns)
        ultimo = len(df_nv)
        if "RESULTADO CONTROL" in cols and ultimo:
            i = cols.index("RESULTADO CONTROL")
            col = lambda c: chr(ord("A") + c) if c < 26 else None
            verde = wb.add_format({"bg_color": VERDE_F, "font_color": VERDE_T})
            rojo = wb.add_format({"bg_color": ROJO_F, "font_color": ROJO_T, "bold": True})
            azul = wb.add_format({"bg_color": AZUL_F, "font_color": AZUL})
            gris = wb.add_format({"bg_color": GRIS_F, "font_color": GRIS_T})
            # el color de la celda sigue el texto del resultado; las filas observadas se pintan completas
            if "PARA REVISAR" in cols and col(cols.index("PARA REVISAR")):
                j = col(cols.index("PARA REVISAR"))
                ws.conditional_format(1, 0, ultimo, n_nv - 1, {
                    "type": "formula", "criteria": f'=${j}2="SÍ"', "format": rojo, "stop_if_true": True})
            for texto, fmt in (("CORRECT", verde), ("EXENTO", azul), ("ANULADA", gris), ("INCOMPLETA", gris)):
                ws.conditional_format(1, i, ultimo, i, {
                    "type": "text", "criteria": "containing", "value": texto, "format": fmt})

        # ---- SAP
        df_sap, n_sap = _ordenar(resultado.sap, VISIBLES_SAP)
        _escribir_datos(writer, "SAP", df_sap, n_sap, "#7F7F7F", "#5B9BD5")

    return ruta
