import { describe, expect, it } from "vitest";
import type { Tarjeta } from "@/lib/api";
import { resumirSap, separarTarjetas } from "@/lib/resumen";

const t = (control: string, resultado: string, cantidad: number | null, total: number | null = null, que_significa: string | null = null): Tarjeta =>
  ({ control, resultado, cantidad, total_facturas_bs: total, dato_clave: null, que_significa, que_hacer: null });

const tarjetas = (pendientes: number): Tarjeta[] => [
  t("RESULTADO GENERAL", "REVISAR", 16137, 22451862.06),
  // Nombres tal como los manda la API (core/control.py): "vs" en minúscula.
  t("NETVALLE vs SIAT", "REVISAR IMPORTES", 16137, 22451862.06),
  t("NETVALLE vs SAP", pendientes ? `REVISAR ${pendientes} CASO(S)` : "TODO CUADRA", 16116, 22451101.93),
  t("FACTURAS PARA REVISAR", pendientes ? `REVISAR ${pendientes} CASO(S)` : "SIN PENDIENTES", pendientes, pendientes ? 760.13 : 0,
    pendientes ? "Queda 1 caso para revisar: factura 123 (SFC103)." : "No quedan diferencias."),
  t("AJUSTES SAP NEUTRALIZADOS", "INFORMATIVO", 0),
  t("LIBROS EXENTOS", "INFORMATIVO", 20, 1000),
];

describe("resumirSap", () => {
  it("la diferencia con el SIAT no impide dar por cargado en SAP", () => {
    const r = resumirSap(tarjetas(0))!;
    expect(r.cargado).toBe(true);
    expect(r.pendientes).toBe(0);
    expect(r.validas).toBe(16137);
    expect(r.verificadas).toBe(16116);
    expect(r.exentos).toBe(20);
  });

  it("con casos pendientes no está cargado y trae el detalle", () => {
    const r = resumirSap(tarjetas(1))!;
    expect(r.cargado).toBe(false);
    expect(r.pendientes).toBe(1);
    expect(r.pendientesBs).toBe(760.13);
    expect(r.detallePendientes).toContain("factura 123");
  });

  it("sin tarjeta NETVALLE VS SAP devuelve null (vista completa de respaldo)", () => {
    expect(resumirSap(tarjetas(0).filter((x) => x.control !== "NETVALLE vs SAP"))).toBeNull();
  });
});

describe("separarTarjetas", () => {
  it("manda RESULTADO GENERAL y NETVALLE VS SIAT al bloque plegado", () => {
    const { principales, siat } = separarTarjetas(tarjetas(0));
    expect(siat.map((x) => x.control)).toEqual(["RESULTADO GENERAL", "NETVALLE vs SIAT"]);
    expect(principales.map((x) => x.control)).toEqual(["NETVALLE vs SAP", "FACTURAS PARA REVISAR", "AJUSTES SAP NEUTRALIZADOS", "LIBROS EXENTOS"]);
  });
});
