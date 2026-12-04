"""
Motor LLM base - Camping Playas del Rio (asistente virtual "Playitas")

Pre-Entrega 2: Motor LLM Base y Validacion Estructurada.

Recibe una consulta de un lead, se la pasa a un modelo de lenguaje real
(Groq, compatible con la API de OpenAI) y devuelve una respuesta ordenada
y validada, junto con lo que costo y lo que tardo.

Ejecucion:
    python src/motor.py
Requisitos:
    pip install pydantic openai python-dotenv
    Crear un .env con GROQ_API_KEY=<tu_clave> (copiá .env.example)
"""

import json
import os
import re
import time
from enum import Enum
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

# Cliente de OpenAI (se usa con Groq porque su API es compatible con OpenAI).
# Si querés cambiar a OpenAI nativo, solo cambiá base_url y la clave de env.
try:
    from openai import APIConnectionError, APIError, OpenAI, RateLimitError
except Exception:  # pragma: no cover - si no esta instalado openai
    OpenAI = None  # type: ignore
    APIError = Exception  # type: ignore
    RateLimitError = Exception  # type: ignore
    APIConnectionError = Exception  # type: ignore

load_dotenv()

# ============================================================================
# 1. CONTRATO DE DATOS (Pydantic)
# ============================================================================
class Canal(str, Enum):
    whatsapp = "whatsapp"
    instagram = "instagram"
    messenger = "messenger"


class Intencion(str, Enum):
    tarifas = "tarifas"
    servicios = "servicios"
    disponibilidad = "disponibilidad"
    reserva = "reserva"
    otra = "otra"


class Servicio(str, Enum):
    ingreso = "ingreso"
    parque_acuatico = "parque_acuatico"
    quincho = "quincho"
    dormis = "dormis"
    acampar = "acampar"
    otra = "otra"


class Entrada(BaseModel):
    """Datos que entran al motor (de la Historia de Usuario de la PE1)."""
    consulta: str = Field(
        min_length=5,
        description="Mensaje escrito por el lead (WhatsApp/Instagram/Messenger)",
    )
    id_lead: str = Field(
        pattern=r"^L-\d{4}$",
        description="Identificador del lead con formato L-XXXX",
    )
    canal: Canal = Field(
        default=Canal.whatsapp,
        description="Canal por el que llega la consulta",
    )


class Salida(BaseModel):
    """Respuesta estructurada que devuelve el modelo y se valida."""
    intencion: Intencion
    servicio_interes: Servicio
    respuesta_sugerida: str = Field(
        min_length=10,
        description="Respuesta lista para enviarle al lead",
    )
    requiere_humano: bool
    confianza: float = Field(ge=0, le=1, description="Nivel de confianza 0 a 1")
    datos_completos: bool = Field(
        description="Si trae todos los datos necesarios para derivar (fechas, adultos, niños)"
    )


# ============================================================================
# 2. PROMPT COMO PLANTILLA SEPARADA
# ============================================================================
SYSTEM_PROMPT = """Sos el asistente virtual "Playitas" del Camping Playas del Rio
(Villa Mercedes, San Luis). Atendés consultas de potenciales clientes (leads)
que llegan por WhatsApp, Instagram o Messenger.

Tu trabajo es:
1. Clasificar la intencion del lead (tarifas, servicios, disponibilidad, reserva, otra).
2. Detectar el servicio de interes (ingreso, parque acuatico, quincho, dormis, acampar, otra).
3. Redactar una respuesta sugerida para el lead, SIEMPRE con el saludo obligatorio
   y sin calcular precios ni dar totales (eso lo hace el asesor humano).
4. Indicar si requiere derivacion a un asesor humano (requiere_humano).
5. Indicar si los datos estan completos para derivar (datos_completos): se necesitan
   fechas de ingreso y egreso y cantidad de adultos y ninos con edades.

REGLAS OBLIGATORIAS (nunca las incumplas):
- NO calcules precios, totales ni presupuestos.
- NO confirmes reservas ni asumas disponibilidad.
- NO pidas datos de pago.
- Si el lead consulta por dormis o acampar, pedí en un solo mensaje: fechas de
  ingreso y egreso, cantidad de adultos y de ninos con sus edades, antes de derivar.
- Respondé SOLO con un JSON valido, sin texto de mas, sin markdown.

Campos de salida JSON: intencion, servicio_interes, respuesta_sugerida,
requiere_humano, confianza, datos_completos.
"""

PROMPT = """{system}

Consulta del lead: {consulta}
Canal: {canal}
Identificador del lead: {id_lead}

Respondé solo con el JSON."""


# ============================================================================
# 3. LLAMADA AL MODELO REAL (Groq / OpenAI-compatible)
# ============================================================================
MODELO = "qwen/qwen3.8-27b"  # modelo de Groq disponible (OpenAI-compatible). Cambiá si querés otro.

PRECIO_ENTRADA_USD_POR_1M = 0.03  # USD por 1M tokens de entrada (precio ref. Groq)
PRECIO_SALIDA_USD_POR_1M = 0.06   # USD por 1M tokens de salida (precio ref. Groq)


def _limpiar_texto_json(texto: str) -> str:
    """Quita posibles envoltorios de markdown (```json ... ```) del modelo."""
    texto = texto.strip()
    texto = re.sub(r"^```json\s*", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"```\s*$", "", texto)
    return texto.strip()


def llamar_modelo(prompt: str) -> Tuple[str, Dict[str, int]]:
    """Llama al modelo real y devuelve (texto_respuesta, uso_de_tokens)."""
    if OpenAI is None:
        raise RuntimeError("La librería 'openai' no está instalada.")

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Falta la variable de entorno GROQ_API_KEY. Copiá .env.example a .env y completá tu clave."
        )

    client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")

    respuesta = client.chat.completions.create(
        model=MODELO,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )

    texto = respuesta.choices[0].message.content or ""
    uso = {
        "tokens_entrada": getattr(respuesta.usage, "prompt_tokens", 0),
        "tokens_salida": getattr(respuesta.usage, "completion_tokens", 0),
        "tokens_total": getattr(respuesta.usage, "total_tokens", 0),
    }
    return texto, uso


# ============================================================================
# 4. MEDICIÓN + 5. MANEJO DE ERRORES
# ============================================================================
def motor(entrada: Entrada, max_reintentos_validacion: int = 1) -> Dict[str, Any]:
    """Ejecuta el motor sobre una entrada validada.

    Returns:
        dict con:
          - salida: dict validado (si todo ok)
          - tokens: {tokens_entrada, tokens_salida, tokens_total}
          - costo_usd: float
          - latencia_ms: float
        o
          - error: dict estructurado (tipo, mensaje, campos, intento)
          - tokens / costo_usd / latencia_ms cuando se pudo medir.
    """
    inicio = time.perf_counter()
    latencia_ms = 0.0
    costo = 0.0
    uso: Dict[str, int] = {"tokens_entrada": 0, "tokens_salida": 0, "tokens_total": 0}

    # Arma el prompt completo (plantilla separada + datos de entrada)
    prompt_usuario = PROMPT.format(
        system=SYSTEM_PROMPT,
        consulta=entrada.consulta,
        canal=entrada.canal.value,
        id_lead=entrada.id_lead,
    )

    ultimo_error: Dict[str, Any] = {}

    # Reintento solo ante validación fallida (max_reintentos_validacion = 1 -> 2 intentos totales)
    for intento in range(1, max_reintentos_validacion + 2):
        try:
            texto, uso = llamar_modelo(prompt_usuario)
            latencia_ms = (time.perf_counter() - inicio) * 1000
            costo = (
                uso["tokens_entrada"] / 1_000_000 * PRECIO_ENTRADA_USD_POR_1M
                + uso["tokens_salida"] / 1_000_000 * PRECIO_SALIDA_USD_POR_1M
            )

            # Validar la respuesta contra el contrato Salida
            try:
                texto_limpio = _limpiar_texto_json(texto)
                salida = Salida.model_validate_json(texto_limpio)
            except ValidationError as e:
                campos_fallados: List[str] = []
                for err in e.errors():
                    loc = err.get("loc", [])
                    campos_fallados.append(loc[0] if loc else "desconocido")
                ultimo_error = {
                    "tipo": "validacion",
                    "mensaje": "La respuesta del modelo no cumple el contrato de salida.",
                    "campos": sorted(set(campos_fallados)),
                    "detalle": e.errors(),
                    "intento": intento,
                }
                if intento <= max_reintentos_validacion:
                    continue  # reintento una vez
                return {
                    "error": ultimo_error,
                    "tokens": uso,
                    "costo_usd": round(costo, 6),
                    "latencia_ms": round(latencia_ms, 1),
                }

            # Éxito: respuesta validada
            return {
                "salida": salida.model_dump(mode="json"),
                "tokens": uso,
                "costo_usd": round(costo, 6),
                "latencia_ms": round(latencia_ms, 1),
            }

        except RateLimitError as e:
            latencia_ms = (time.perf_counter() - inicio) * 1000
            return {
                "error": {
                    "tipo": "api_limite_uso",
                    "mensaje": f"Límite de uso de la API excedido: {e}",
                    "intento": intento,
                },
                "tokens": uso,
                "costo_usd": round(costo, 6),
                "latencia_ms": round(latencia_ms, 1),
            }
        except APIConnectionError as e:
            latencia_ms = (time.perf_counter() - inicio) * 1000
            return {
                "error": {
                    "tipo": "api_sin_conexion",
                    "mensaje": f"Falta de conexión con la API: {e}",
                    "intento": intento,
                },
                "tokens": uso,
                "costo_usd": round(costo, 6),
                "latencia_ms": round(latencia_ms, 1),
            }
        except APIError as e:
            latencia_ms = (time.perf_counter() - inicio) * 1000
            return {
                "error": {
                    "tipo": "api_error",
                    "mensaje": f"Error de la API del modelo: {e}",
                    "intento": intento,
                },
                "tokens": uso,
                "costo_usd": round(costo, 6),
                "latencia_ms": round(latencia_ms, 1),
            }
        except Exception as e:  # pragma: no cover - inesperado
            latencia_ms = (time.perf_counter() - inicio) * 1000
            return {
                "error": {
                    "tipo": "inesperado",
                    "mensaje": str(e),
                    "intento": intento,
                },
                "tokens": uso,
                "costo_usd": round(costo, 6),
                "latencia_ms": round(latencia_ms, 1),
            }

    # Nunca debería llegar acá, pero por seguridad:
    return {
        "error": {
            "tipo": "validacion",
            "mensaje": "Se agotaron los reintentos de validación.",
            "intento": max_reintentos_validacion + 1,
        },
        "tokens": uso,
        "costo_usd": round(costo, 6),
        "latencia_ms": round(latencia_ms, 1),
    }


if __name__ == "__main__":
    import json as _json

    ejemplo_ok = Entrada(
        consulta="Buenos días, quiero saber los precios de ingreso y del quincho para este fin de semana",
        id_lead="L-0021",
        canal=Canal.whatsapp,
    )
    print("=== Ejecución exitosa (consulta real de tarifas) ===")
    print(_json.dumps(motor(ejemplo_ok), indent=2, ensure_ascii=False))

    # Ejemplo de entrada con datos inválidos (consulta muy corta) -> error de contrato de entrada
    print("\n=== Ejecución con error (consulta demasiado corta) ===")
    try:
        entrada_mal = Entrada(consulta="Hola", id_lead="L-0021")
        print(_json.dumps(motor(entrada_mal), indent=2, ensure_ascii=False))
    except ValidationError as e:
        print(_json.dumps({"error": {"tipo": "entrada_invalida", "campos": [err["loc"][0] for err in e.errors()]}}, indent=2, ensure_ascii=False))
