"""
Demo de manejo de errores (salida real de terminal para el PE2).

Muestra:
1. Entrada invalida: consulta demasiado corta (< 5 caracteres) -> ValidationError de Entrada.
2. Salida invalida del modelo: JSON que no cumple el contrato Salida
   (confianza fuera de rango [0,1]) -> ValidationError de Salida con campo que falló.
"""
import json
import sys

from pydantic import ValidationError

from motor import Canal, Entrada, Salida


def demo_entrada_invalida():
    print("=== ERROR: entrada invalida (consulta demasiado corta) ===")
    try:
        Entrada(consulta="Hi", id_lead="L-0001", canal=Canal.whatsapp)
    except ValidationError as e:
        campos = [err["loc"][0] for err in e.errors()]
        print(json.dumps(
            {"error": {"tipo": "entrada_invalida", "campos": campos,
                       "detalle": e.errors()}},
            indent=2, ensure_ascii=False))


def demo_salida_invalida():
    print("\n=== ERROR: salida del modelo invalida (confianza fuera de rango) ===")
    json_invalido = json.dumps({
        "intencion": "tarifas",
        "servicio_interes": "ingreso",
        "respuesta_sugerida": "Hola",
        "requiere_humano": True,
        "confianza": 1.5,   # fuera de rango [0,1] -> falla
        "datos_completos": False,
    })
    try:
        Salida.model_validate_json(json_invalido)
    except ValidationError as e:
        campos = [err["loc"][0] for err in e.errors()]
        print(json.dumps(
            {"error": {"tipo": "validacion_salida", "campos": campos,
                       "detalle": e.errors()}},
            indent=2, ensure_ascii=False))


if __name__ == "__main__":
    demo_entrada_invalida()
    demo_salida_invalida()
    sys.exit(0)
