"""
Demo del flujo completo de reintento ante un error de validación.

Ejecución:
    python demo_reintento.py

Muestra:
  1. Llamada real exitosa (respuesta validada).
  2. Primer intento con error de validación (campo que falló).
  3. Exactamente un reintento.
  4. Error estructurado final.
"""
import json
import sys

from motor import Entrada, Canal, motor, llamar_modelo, Salida
import motor as motor_mod

# --- Caso 1: llamada real exitosa ---
print("=" * 80)
print("CASO 1: Llamada real exitosa (respuesta validada)")
print("=" * 80)
entrada_ok = Entrada(
    consulta="Buenos días, quiero saber los precios de ingreso y del quincho para este fin de semana",
    id_lead="L-0021",
    canal=Canal.whatsapp,
)
res_ok = motor(entrada_ok)
print(json.dumps(res_ok, indent=2, ensure_ascii=False))

# --- Caso 2: flujo completo de reintento ante error de validación ---
print("\n" + "=" * 80)
print("CASO 2: Flujo completo de reintento ante error de validación")
print("=" * 80)

# Monkey-patch: en el primer intento devolvemos un JSON inválido (confianza fuera de rango)
# y en el segundo intento también devolvemos algo inválido para forzar el error final.
_original = motor_mod.llamar_modelo
_call_count = {"n": 0}

def _llamar_modelo_fallo(prompt):
    _call_count["n"] += 1
    if _call_count["n"] == 1:
        # Primer intento: JSON con confianza fuera de rango (>1) -> falla validación
        texto = json.dumps({
            "intencion": "tarifas",
            "servicio_interes": "ingreso",
            "respuesta_sugerida": "Hola",
            "requiere_humano": True,
            "confianza": 1.5,   # fuera de rango [0,1] -> ValidationError
            "datos_completos": False,
        })
        uso = {"tokens_entrada": 410, "tokens_salida": 60, "tokens_total": 470}
        print(f"  [Intento 1] Modelo devuelve JSON inválido (confianza=1.5 > 1) -> falla validación")
        return texto, uso
    else:
        # Segundo intento (reintento): también inválido para forzar el error final
        texto = json.dumps({
            "intencion": "tarifas",
            "servicio_interes": "ingreso",
            "respuesta_sugerida": "Hi",  # muy corto (<10) -> ValidationError
            "requiere_humano": True,
            "confianza": 0.9,
            "datos_completos": False,
        })
        uso = {"tokens_entrada": 410, "tokens_salida": 40, "tokens_total": 450}
        print(f"  [Intento 2 - reintento] Modelo devuelve JSON inválido (respuesta_sugerida='Hi' < 10 chars) -> falla validación")
        return texto, uso

motor_mod.llamar_modelo = _llamar_modelo_fallo

entrada_err = Entrada(
    consulta="Buenos días, quiero saber los precios de ingreso y del quincho para este fin de semana",
    id_lead="L-0022",
    canal=Canal.whatsapp,
)
res_err = motor(entrada_err)
print("\n  Resultado final (error estructurado):")
print(json.dumps(res_err, indent=2, ensure_ascii=False))

# Restaurar
motor_mod.llamar_modelo = _original
print("\n" + "=" * 80)
print("Fin del flujo de reintento.")
print("=" * 80)
sys.exit(0)
