import type { Tarjeta } from "@/lib/api";
import { tonoDeResultado } from "@/lib/estado";

/** Tarjetas que hablan del cruce NETVALLE vs SIAT (ya validado en el CRUCE original). */
const CONTROLES_SIAT = ["RESULTADO GENERAL", "NETVALLE VS SIAT"];

export interface ResumenSap {
  /** true si todas las facturas que requieren IVA/IT tienen su carga correcta en SAP. */
  cargado: boolean;
  validas: number | null;
  verificadas: number | null;
  verificadasBs: number | null;
  pendientes: number;
  pendientesBs: number | null;
  exentos: number | null;
  detallePendientes: string | null;
}

/** La API manda "NETVALLE vs SAP" (con "vs" en minúscula); la pantalla lo muestra en mayúsculas solo por estilo. */
const norm = (s: string) => s.trim().toUpperCase();
const esSiat = (t: Tarjeta) => CONTROLES_SIAT.includes(norm(t.control));
const buscar = (tarjetas: Tarjeta[], control: string) => tarjetas.find((t) => norm(t.control) === control);

/**
 * Responde a la pregunta del control: ¿todo lo que está en NETVALLE se cargó en SAP?
 * Solo usa las tarjetas de SAP; la diferencia con el SIAT no influye en la respuesta.
 * Devuelve null si falta la tarjeta NETVALLE VS SAP (se muestra la vista completa).
 */
export function resumirSap(tarjetas: Tarjeta[]): ResumenSap | null {
  const sap = buscar(tarjetas, "NETVALLE VS SAP");
  if (!sap) return null;
  const revisar = buscar(tarjetas, "FACTURAS PARA REVISAR");
  const pendientes = revisar?.cantidad ?? 0;
  return {
    cargado: tonoDeResultado(sap.resultado) === "verde" && pendientes === 0,
    validas: buscar(tarjetas, "RESULTADO GENERAL")?.cantidad ?? null,
    verificadas: sap.cantidad,
    verificadasBs: sap.total_facturas_bs,
    pendientes,
    pendientesBs: revisar?.total_facturas_bs ?? null,
    exentos: buscar(tarjetas, "LIBROS EXENTOS")?.cantidad ?? null,
    detallePendientes: revisar?.que_significa ?? null,
  };
}

/** Separa las tarjetas del SIAT (se muestran plegadas) del resto. */
export function separarTarjetas(tarjetas: Tarjeta[]) {
  return {
    principales: tarjetas.filter((t) => !esSiat(t)),
    siat: tarjetas.filter(esSiat),
  };
}
