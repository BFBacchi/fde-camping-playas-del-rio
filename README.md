# fde-camping-playas-del-rio

Motor LLM base y validación estructurada — Pre-Entrega 2 (FDE).

Asistente virtual "Playitas" del **Camping Playas del Río** (Villa Mercedes, San Luis).
Recibe una consulta de un lead, se la pasa a un modelo de lenguaje real (Groq, API
compatible con OpenAI) y devuelve una respuesta ordenada y validada, junto con el
costo en USD y la latencia en milisegundos.

## Estructura del repositorio

```
README.md
requirements.txt
.env.example          # nombres de variables, sin valores
.gitignore            # ignora .env
src/motor.py          # motor LLM (contrato Pydantic, llamada al modelo, medición, errores)
```

## Cómo correrlo desde un clon limpio

1. Cloná el repositorio:

   ```bash
   git clone https://github.com/BFBacchi/fde-camping-playas-del-rio.git
   cd fde-camping-playas-del-rio
   ```

2. Creá un entorno virtual e instalá dependencias:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate      # Windows
   # source .venv/bin/activate  # Linux/Mac

   pip install -r requirements.txt
   ```

3. Copiá el archivo de ejemplo de variables de entorno y completá tu clave:

   ```bash
   copy .env.example .env      # Windows
   # cp .env.example .env        # Linux/Mac
   ```

   Edité `.env` y poné tu clave de Groq:

   ```
   GROQ_API_KEY=tu_clave_aqui
   ```

   > ⚠️ El archivo `.env` está en `.gitignore` y **nunca se sube** al repositorio.

4. Ejecutá el motor:

   ```bash
   python src/motor.py
   ```

## Estructura de prompts (trazabilidad)

Los prompts ya no están embebidos dentro de `src/motor.py`. Viven en la carpeta
`Prompts/`:

- `Prompts/system_prompt.txt` — instrucciones del sistema (reglas obligatorias).
- `Prompts/user_prompt.txt` — plantilla de usuario con placeholders `{consulta}`, `{canal}`, `{id_lead}`.

Esto permite probar distintos prompts sin tocar el código del motor y mantener
trazabilidad de cada cambio de prompt.

## Qué hace el motor

- **Contrato de datos (Pydantic):** clases `Entrada` y `Salida` con al menos 3 reglas de
  validación (Enum, patrón de formato, rango, largo mínimo).
- **Llamada real al modelo:** usa Groq (`qwen/qwen3.8-27b`) con la clave en una
  variable de entorno (`GROQ_API_KEY`). El prompt es una plantilla independiente en la
  carpeta `Prompts/`, no está pegado dentro de la función de llamada.
- **Validación:** la respuesta del modelo se valida contra `Salida`.
- **Medición:** tokens del campo `usage` de la API, costo en USD (precios publicados del
  modelo) y latencia en milisegundos.
- **Manejo de errores:** si la salida es inválida, registra qué campo falló, reintenta
  una vez y, si vuelve a fallar, devuelve un error estructurado. Captura errores de la
  API (límite de uso, falta de conexión).

## Pre-entrega

Etiqueta de Git: `pe2`
