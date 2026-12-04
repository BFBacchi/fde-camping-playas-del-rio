"""
Ejecuta el motor sobre 5 consultas reales del caso Camping Playas del Rio
(incluye una confusa y una fuera de tema) e imprime la tabla de medición.

Uso:
    python test_5_consultas.py
"""
import json
import sys

from motor import (
    Canal,
    Entrada,
    Intencion,
    Servicio,
    motor,
)

CONSULTAS = [
    # 1. Consulta real: tarifas de ingreso y quincho (fin de semana)
    {
        "nombre": "Tarifas ingreso y quincho",
        "entrada": Entrada(
            consulta="Buenos días, quiero saber los precios de ingreso y del quincho para este fin de semana",
            id_lead="L-0021",
            canal=Canal.whatsapp,
        ),
    },
    # 2. Consulta real: dormis (requiere derivación, datos incompletos)
    {
        "nombre": "Consulta de dormis",
        "entrada": Entrada(
            consulta="Quiero alquilar un dormi para dos noches, ¿tienen disponible?",
            id_lead="L-0034",
            canal=Canal.instagram,
        ),
    },
    # 3. Consulta real: acampar
    {
        "nombre": "Acampar en familia",
        "entrada": Entrada(
            consulta="Nos gustaría acampar el próximo sábado con dos carpas, ¿cuánto sale?",
            id_lead="L-0045",
            canal=Canal.messenger,
        ),
    },
    # 4. Consulta confusa (ambigua)
    {
        "nombre": "Consulta confusa",
        "entrada": Entrada(
            consulta="Eso de antes, pero para el otro día, nomás",
            id_lead="L-0056",
            canal=Canal.whatsapp,
        ),
    },
    # 5. Consulta fuera de tema
    {
        "nombre": "Fuera de tema",
        "entrada": Entrada(
            consulta="¿Me podés decir cómo hacer una pizza casera?",
            id_lead="L-0067",
            canal=Canal.whatsapp,
        ),
    },
]


def main():
    resultados = []
    for i, item in enumerate(CONSULTAS, start=1):
        entrada = item["entrada"]
        res = motor(entrada)
        valido = "salida" in res
        tokens = res.get("tokens", {})
        resultados.append(
            {
                "nro": i,
                "consulta": item["nombre"],
                "valido": valido,
                "tokens_entrada": tokens.get("tokens_entrada", "-"),
                "tokens_salida": tokens.get("tokens_salida", "-"),
                "costo_usd": res.get("costo_usd", "-"),
                "latencia_ms": res.get("latencia_ms", "-"),
                "resultado": res,
            }
        )

    # Cabecera de la tabla
    print("\n" + "=" * 110)
    print("TABLA DE MEDICIÓN - 5 consultas reales (Camping Playas del Río)")
    print("=" * 110)
    print(
        f"{'#':<3} {'Consulta':<24} {'¿Validó?':<9} "
        f"{'Tokens (E/S)':<18} {'Costo USD':<14} {'Latencia ms':<12}"
    )
    print("-" * 110)

    tot_costo = 0.0
    tot_lat = 0.0
    n_validos = 0
    for r in resultados:
        te = r["tokens_entrada"]
        ts = r["tokens_salida"]
        tokens_str = f"{te} / {ts}" if isinstance(te, int) else "- / -"
        costo = r["costo_usd"]
        lat = r["latencia_ms"]
        valido_str = "Sí" if r["valido"] else "No"
        print(
            f"{r['nro']:<3} {r['consulta']:<24} {valido_str:<9} "
            f"{tokens_str:<18} {costo:<14} {lat:<12}"
        )
        if r["valido"]:
            n_validos += 1
            tot_costo += float(costo)
            tot_lat += float(lat)

    print("-" * 110)
    n = len(resultados)
    prom_costo = tot_costo / n if n else 0
    prom_lat = tot_lat / n if n else 0
    print(
        f"Promedios: costo_usd={prom_costo:.6f}  latencia_ms={prom_lat:.1f}  "
        f"validaron={n_validos}/{n}"
    )
    print("=" * 110 + "\n")

    # Imprimir un resultado exitoso completo y uno con error (si lo hay)
    exitoso = next((r for r in resultados if r["valido"]), None)
    fallido = next((r for r in resultados if not r["valido"]), None)

    if exitoso:
        print("=== EJECUCIÓN EXITOSA (ejemplo) ===")
        print(json.dumps(exitoso["resultado"], indent=2, ensure_ascii=False))

    if fallido:
        print("=== EJECUCIÓN CON ERROR (ejemplo) ===")
        print(json.dumps(fallido["resultado"], indent=2, ensure_ascii=False))

    return 0


if __name__ == "__main__":
    sys.exit(main())
