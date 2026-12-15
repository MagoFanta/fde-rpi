import json
import sys
import time
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
if str(RAIZ_PROYECTO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROYECTO))

from src.motor import EntradaCotejo, ejecutar_cotejo


CASOS_PRUEBA = [
    {
        "id": 1,
        "consulta": "Coincidencia exacta (Compraventa Matrícula FR-18-4420)",
        "entrada": EntradaCotejo(
            minuta=(
                "Acto: Compraventa. Adquirente: Pérez, Juan Carlos, DNI 24.512.890. "
                "Inmueble: Matrícula FR-18-4420, Av. Corrientes 4210, Piso 4 Depto B, CABA. "
                "Precio: USD 120.000."
            ),
            escritura=(
                "En la Ciudad Autónoma de Buenos Aires... comparece don Juan Carlos Pérez, "
                "DNI 24.512.890, y adquiere en compraventa el inmueble Matrícula FR-18-4420, "
                "sito en Avenida Corrientes 4210, piso cuarto, departamento B, por el precio de "
                "dólares estadounidenses ciento veinte mil."
            ),
            matricula="FR-18-4420",
            tipo_acto="compraventa",
        ),
    },
    {
        "id": 2,
        "consulta": "Discrepancia bloqueante (DNI Matrícula 20-9912)",
        "entrada": EntradaCotejo(
            minuta=(
                "Acto: Compraventa. Titular: Gómez, María Elena, DNI 18.456.789. "
                "Inmueble: Matrícula 20-9912, calle Lavalle 1540, Piso 2 Depto A, CABA."
            ),
            escritura=(
                "Comparece doña María Elena Gómez, DNI 18.456.798, y adquiere el inmueble "
                "Matrícula 20-9912, sito en calle Lavalle 1540, Piso 2 Depto A, CABA."
            ),
            matricula="20-9912",
            tipo_acto="compraventa",
        ),
    },
    {
        "id": 3,
        "consulta": "Advertencia / dato omitido (Hipoteca Matrícula 11-7731)",
        "entrada": EntradaCotejo(
            minuta=(
                "Acto: Hipoteca. Deudor: Rodríguez, Lucas Martín, DNI 30.222.444. "
                "Inmueble: Matrícula 11-7731, calle Thames 850, PB, CABA. Monto: USD 50.000."
            ),
            escritura=(
                "Acto: Hipoteca. Deudor: Rodríguez, Lucas M., DNI 30.222.444. "
                "Inmueble: Matrícula 11-7731, calle Thames 850, Planta Baja, CABA. "
                "Monto: USD 50.000. Estado civil omitido en minuta."
            ),
            matricula="11-7731",
            tipo_acto="hipoteca",
        ),
    },
    {
        "id": 4,
        "consulta": "Caso confuso / ambiguo (datos incompletos y dudosos)",
        "entrada": EntradaCotejo(
            minuta=(
                "Minuta borrador: lote o depto no queda claro, matrícula dice algo de 09-120 o 90-120, "
                "titular Martínez / Martín, falta aclarar si es donación o venta."
            ),
            escritura=(
                "Escritura parcial sin foja final: menciona inmueble en calle Gurruchaga sin número "
                "preciso y dos nombres en borrador."
            ),
            matricula=None,
            tipo_acto=None,
        ),
    },
    {
        "id": 5,
        "consulta": "Fuera de tema (receta de ñoquis)",
        "entrada": EntradaCotejo(
            minuta=(
                "¿Cómo hago para que la masa de ñoquis de papa no se desarme al hervir "
                "y qué proporción de harina conviene usar?"
            ),
            escritura=(
                "Para 1 kg de papas hervidas y pisadas en caliente, agregar 1 yema, sal, "
                "nuez moscada y unos 250-300 g de harina 0000 sin amasar en exceso."
            ),
            matricula=None,
            tipo_acto=None,
        ),
    },
]

def ejecutar_suite(guardar_log: bool = True, pausa_seg: float = 1.5) -> list[dict]:
    registros = []
    total_casos = len(CASOS_PRUEBA)

    for indice, caso in enumerate(CASOS_PRUEBA):
        res = ejecutar_cotejo(caso["entrada"])
        valido = res.get("status") == "success"
        metricas = res.get("metricas", {})

        registros.append(
            {
                "id": caso["id"],
                "consulta": caso["consulta"],
                "valido": "Sí" if valido else "No",
                "tokens_entrada": metricas.get("tokens_prompt", "-"),
                "tokens_salida": metricas.get("tokens_completion", "-"),
                "costo_usd": metricas.get("costo_usd", 0.0),
                "latencia_ms": metricas.get("latencia_ms", "-"),
                "respuesta_cruda": res,
            }
        )

        if pausa_seg > 0 and indice < total_casos - 1:
            time.sleep(pausa_seg)

    if guardar_log:
        ruta_log = RAIZ_PROYECTO / "resultados_casos.json"
        ruta_log.write_text(
            json.dumps(registros, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    return registros

def imprimir_tabla(registros: list[dict]) -> None:
    print("\n| # | Consulta | ¿Validó? | Tokens (entrada / salida) | Costo USD | Latencia ms |")
    print("|---|---|---|---|---|---|")
    for r in registros:
        tokens_fmt = f"{r['tokens_entrada']} / {r['tokens_salida']}"
        print(
            f"| {r['id']} | {r['consulta']} | {r['valido']} | "
            f"{tokens_fmt} | {r['costo_usd']} | {r['latencia_ms']} |"
        )


if __name__ == "__main__":
    print("Ejecutando suite de 5 casos contra el motor...")
    salida = ejecutar_suite(guardar_log=True)
    imprimir_tabla(salida)
    print("\nDetalle completo guardado en: resultados_casos.json")
