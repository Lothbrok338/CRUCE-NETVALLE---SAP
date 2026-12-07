"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { TarjetaIndicador } from "@/components/tarjeta-indicador";
import { buttonVariants } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { ErrorApi, obtenerEstado, urlExcel, type EstadoControl, type Tarjeta } from "@/lib/api";
import { formatoBs, tonoDeResultado } from "@/lib/estado";
import { resumirSap, separarTarjetas, type ResumenSap } from "@/lib/resumen";
import { cn } from "@/lib/utils";

const entero = (n: number | null) => (n === null ? "—" : n.toLocaleString("es-BO"));

function Cifra({ titulo, valor, detalle, rojo }: { titulo: string; valor: string; detalle?: string; rojo?: boolean }) {
  return (
    <div className="rounded-xl border bg-card p-4">
      <p className="text-sm text-muted-foreground">{titulo}</p>
      <p className={cn("text-2xl font-bold tabular-nums", rojo ? "text-[#9C0006]" : "text-[#1F4E78]")}>{valor}</p>
      {detalle && <p className="text-sm text-muted-foreground tabular-nums">{detalle}</p>}
    </div>
  );
}

/** Resultado centrado en una pregunta: ¿todo lo de NETVALLE se cargó en SAP? El cruce con SIAT queda plegado. */
function ResultadoSap({ id, expira, sap, tarjetas }: { id: string; expira: number; sap: ResumenSap; tarjetas: Tarjeta[] }) {
  const { principales, siat } = separarTarjetas(tarjetas);
  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-[#1F4E78]">Resultado del control</h1>
        <div className="flex gap-3">
          <Link href={`/controles/${id}/observaciones`} className={cn(buttonVariants({ variant: "outline" }))}>
            Ver observaciones ({sap.pendientes})
          </Link>
          <a href={urlExcel(id)} className={buttonVariants()} download>Descargar Excel</a>
        </div>
      </div>
      <div
        role="status"
        data-testid="banner-general"
        className={cn(
          "rounded-xl border-l-8 p-5 text-lg font-bold",
          sap.cargado ? "border-l-[#548235] bg-[#E2F0D9] text-[#20613C]" : "border-l-[#C00000] bg-[#FCE4D6] text-[#9C0006]",
        )}
      >
        {sap.cargado
          ? "✔ Todo lo de NETVALLE está cargado en SAP."
          : `⚠ ${sap.pendientes} factura(s) de NETVALLE no tienen la carga correcta en SAP.`}
        <p className="mt-1 text-sm font-normal">
          {sap.cargado
            ? "Todas las facturas que requieren IVA/IT tienen su carga correcta en SAP."
            : sap.detallePendientes}
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4" data-testid="cifras">
        <Cifra titulo="Facturas válidas en NETVALLE" valor={entero(sap.validas)} />
        <Cifra titulo="Con carga correcta en SAP" valor={entero(sap.verificadas)} detalle={`Bs ${formatoBs(sap.verificadasBs)}`} />
        <Cifra
          titulo="Para revisar"
          valor={entero(sap.pendientes)}
          detalle={sap.pendientes ? `Bs ${formatoBs(sap.pendientesBs)}` : undefined}
          rojo={sap.pendientes > 0}
        />
        <Cifra titulo="Libros exentos (no requieren carga)" valor={entero(sap.exentos)} />
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {principales.map((t) => <TarjetaIndicador key={t.control} t={t} />)}
      </div>
      {siat.length > 0 && (
        <details className="rounded-xl border bg-card p-4">
          <summary className="cursor-pointer text-sm font-semibold text-muted-foreground">
            Cruce NETVALLE vs SIAT (ya revisado en el CRUCE original)
          </summary>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            {siat.map((t) => <TarjetaIndicador key={t.control} t={t} />)}
          </div>
        </details>
      )}
      <p className="text-xs text-muted-foreground">Disponible hasta {new Date(expira * 1000).toLocaleString("es-BO")}.</p>
    </section>
  );
}

export default function Resultado() {
  const { id } = useParams<{ id: string }>();
  const [e, setE] = useState<EstadoControl | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let vigente = true;
    let t: ReturnType<typeof setTimeout>;
    const consultar = async () => {
      try {
        const est = await obtenerEstado(id);
        if (!vigente) return;
        setE(est);
        if (est.estado === "en cola" || est.estado === "procesando") t = setTimeout(consultar, 1000);
      } catch (x) {
        if (!vigente) return;
        setError(x instanceof ErrorApi && x.status === 404
          ? "Este control no existe o ya expiró (los resultados se conservan 24 horas)."
          : x instanceof Error ? x.message : "Error");
      }
    };
    void consultar();
    return () => { vigente = false; clearTimeout(t); };
  }, [id]);

  if (error) return <p role="alert" className="rounded-md bg-[#FCE4D6] p-4 text-[#9C0006]">{error}</p>;
  if (!e) return <p role="status" className="text-muted-foreground">Cargando…</p>;

  if (e.estado === "en cola" || e.estado === "procesando") {
    return (
      <section className="mx-auto max-w-xl space-y-4 pt-10 text-center">
        <h1 className="text-xl font-bold text-[#1F4E78]">Generando el control…</h1>
        <Progress value={e.progreso} aria-label="Progreso del control" />
        <p className="text-sm text-muted-foreground" role="status">Estado: {e.estado} ({e.progreso}%)</p>
      </section>
    );
  }

  if (e.estado === "error") {
    return (
      <section className="mx-auto max-w-2xl space-y-4">
        <h1 className="text-xl font-bold text-[#9C0006]">No se pudo generar el control</h1>
        <p role="alert" className="whitespace-pre-line rounded-md bg-[#FCE4D6] p-4 text-sm text-[#9C0006]">{e.error}</p>
        <Link href="/" className={buttonVariants()}>Volver a intentar</Link>
      </section>
    );
  }

  const r = e.resumen!;
  const sap = resumirSap(r.tarjetas);
  if (sap) return <ResultadoSap id={id} expira={e.expira} sap={sap} tarjetas={r.tarjetas} />;

  // Respaldo: si el resumen no trae la tarjeta NETVALLE VS SAP, se muestra la vista completa.
  const general = r.tarjetas.find((x) => x.control === "RESULTADO GENERAL");
  const todoOk = !!general && tonoDeResultado(general.resultado) === "verde";
  return (
    <section className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-[#1F4E78]">Resultado del control</h1>
        <div className="flex gap-3">
          <Link href={`/controles/${id}/observaciones`} className={cn(buttonVariants({ variant: "outline" }))}>
            Ver observaciones ({r.observaciones_total})
          </Link>
          <a href={urlExcel(id)} className={buttonVariants()} download>Descargar Excel</a>
        </div>
      </div>
      {general && (
        <div
          role="status"
          data-testid="banner-general"
          className={cn(
            "rounded-xl border-l-8 p-5 text-lg font-bold",
            todoOk ? "border-l-[#548235] bg-[#E2F0D9] text-[#20613C]" : "border-l-[#C00000] bg-[#FCE4D6] text-[#9C0006]",
          )}
        >
          {todoOk
            ? "✔ TODO OK: no hay observaciones pendientes. El control cuadra."
            : `⚠ Hay ${r.observaciones_total} observación(es) para revisar antes de dar por bueno el control.`}
          <p className="mt-1 text-sm font-normal">{general.que_significa}</p>
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {r.tarjetas.map((t) => <TarjetaIndicador key={t.control} t={t} />)}
      </div>
      <p className="text-xs text-muted-foreground">Disponible hasta {new Date(e.expira * 1000).toLocaleString("es-BO")}.</p>
    </section>
  );
}
