import os
import time
import json
from enum import Enum
from typing import List, Optional
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError, field_validator
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(".env")


client = OpenAI(
    api_key=os.getenv("GEMINI_API_KEY"), 
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
)

MODELO_GEMINI = "models/gemini-3.1-flash-lite"


# --- 1. MODELO DE ENTRADA TIPADO ---

class EntradaCotejo(BaseModel):
    minuta: str = Field(min_length=5, description="Texto de la minuta registral")
    escritura: str = Field(min_length=5, description="Texto de la escritura notarial")
    matricula: Optional[str] = Field(default=None, description="Matrícula del inmueble si se conoce")
    tipo_acto: Optional[str] = Field(default=None, description="Tipo de acto jurídico, ej. compraventa")

    @field_validator("minuta", "escritura", mode="before")
    @classmethod
    def limpiar_texto_documental(cls, v: str) -> str:
        if isinstance(v, str):
            lineas = [" ".join(linea.split()) for linea in v.splitlines() if linea.strip()]
            return "\n".join(lineas)
        return v


# --- 2. ESQUEMAS DE SALIDA PYDANTIC ---

class DecisionSugerida(str, Enum):
    inscribir = "inscribir"
    observar = "observar"
    revision_humana = "revision_humana"


class SeveridadDiscrepancia(str, Enum):
    bloqueante = "bloqueante"
    advertencia = "advertencia"


class Discrepancia(BaseModel):
    campo: str
    valor_minuta: str
    valor_escritura: str
    severidad: SeveridadDiscrepancia
    motivo: str = Field(min_length=10, description="Explicación jurídica de la discrepancia")


class SalidaCalificacion(BaseModel):
    decision_sugerida: DecisionSugerida
    coincidencia_exacta: bool
    discrepancias: List[Discrepancia] = Field(default_factory=list)
    borrador_volante: Optional[str] = Field(None, description="Texto sugerido si se observa el trámite")
    confianza: float = Field(ge=0.0, le=1.0, description="Índice de confianza entre 0 y 1")


# --- 3. MOTOR CON ESQUEMA AUTOGENERADO Y ENTRADA TIPADA ---

def construir_prompt_sistema() -> str:
    esquema_json = json.dumps(SalidaCalificacion.model_json_schema(), ensure_ascii=False)
    return (
        "Sos un asistente técnico especializado en calificación registral inmobiliaria (RPI). "
        "Cotejá la MINUTA contra la ESCRITURA y devolvé EXCLUSIVAMENTE un objeto JSON válido "
        "que respete exactamente este JSON Schema (usá únicamente los valores permitidos en cada enum):\n"
        f"{esquema_json}"
    )


def construir_prompt_usuario(entrada: EntradaCotejo) -> str:
    cabecera = []
    if entrada.matricula:
        cabecera.append(f"MATRÍCULA REFERENCIA: {entrada.matricula}")
    if entrada.tipo_acto:
        cabecera.append(f"ACTO: {entrada.tipo_acto}")

    prefijo = ("\n".join(cabecera) + "\n\n") if cabecera else ""
    return (
        f"{prefijo}"
        f"--- MINUTA ---\n{entrada.minuta}\n\n"
        f"--- ESCRITURA ---\n{entrada.escritura}\n\n"
        f"Devolvé exclusivamente el JSON sin bloques markdown."
    )


def ejecutar_cotejo(entrada: EntradaCotejo, reintentos: int = 1) -> dict:
    prompt_sistema = construir_prompt_sistema()
    prompt_usuario = construir_prompt_usuario(entrada)

    inicio = time.perf_counter()

    for intento in range(reintentos + 1):
        try:
            respuesta = client.chat.completions.create(
                model=MODELO_GEMINI,
                messages=[
                    {"role": "system", "content": prompt_sistema},
                    {"role": "user", "content": prompt_usuario},
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
            )
            latencia_ms = (time.perf_counter() - inicio) * 1000

            contenido_raw = respuesta.choices[0].message.content
            datos_validados = SalidaCalificacion.model_validate_json(contenido_raw)

            tokens_prompt = respuesta.usage.prompt_tokens if respuesta.usage else 0
            tokens_completion = respuesta.usage.completion_tokens if respuesta.usage else 0

            return {
                "status": "success",
                "resultado": datos_validados.model_dump(),
                "metricas": {
                    "latencia_ms": round(latencia_ms, 2),
                    "tokens_prompt": tokens_prompt,
                    "tokens_completion": tokens_completion,
                    "costo_usd": 0.0,
                },
            }

        except ValidationError as ve:
            if intento < reintentos:
                prompt_usuario += (
                    f"\n\nATENCIÓN: Tu respuesta anterior falló la validación:\n"
                    f"{ve.errors()}\nCorregí los valores para cumplir exactamente el JSON Schema."
                )
                continue
            return {
                "status": "error_validacion",
                "detalle": ve.errors(),
                "latencia_ms": round((time.perf_counter() - inicio) * 1000, 2),
            }
        except Exception as e:
            return {
                "status": "error_api",
                "detalle": str(e),
            }


if __name__ == "__main__":
    entrada_prueba = EntradaCotejo(
        minuta="Comprador: Juan Perez, DNI 28.111.222. Inmueble: Matrícula 14-5555. Monto: USD 100.000.",
        escritura="En la ciudad de Buenos Aires... comparece don Juan Perez, DNI 28.111.333, y adquiere el inmueble Matrícula 14-5555...",
        matricula="14-5555",
        tipo_acto="compraventa",
    )

    print("Ejecutando cotejo con Gemini...")
    resultado = ejecutar_cotejo(entrada_prueba)
    print(json.dumps(resultado, indent=2, ensure_ascii=False))
