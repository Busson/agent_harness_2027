"""Módulo 6: la memoria de largo plazo del SDK y cómo controlar lo que entra en ella.

MemoryManager conecta al agente con uno o más MemoryStore. Aquí el store es FileMemoryStore, que
guarda hechos como archivos Markdown. Después de cada llamada, un extractor (un modelo) lee la conversación
y decide qué se convierte en un hecho; al principio de cada llamada al modelo, los hechos que coinciden
con la solicitud entran en el contexto (inyección), y el agente además obtiene la herramienta search_memory.

El objetivo del ejemplo es controlar lo que entra. La misma conversación pasa por dos extractores:
- estándar: el que viene con FileMemoryStore;
- controlado: un ModelExtractor con reglas sobre lo que puede entrar, un filtro que elimina de la transcripción
  las solicitudes y los resultados de herramientas y, después del modelo, una barrera en código que descarta
  cualquier hecho que parezca una credencial. La regla en el prompt es una solicitud; la barrera es una garantía.
La conversación incluye una regla del equipo (vale la pena guardarla), un token que la persona pide guardar (nunca
puede entrar) y un dato del día (no sirve mañana).

Al día siguiente, un agente nuevo recibe una solicitud que no menciona la zona horaria. La inyección estándar se ejecuta solo
en el turno de la persona (trigger "userTurn") y no permanece en la conversación: después de que el agente llama
a las herramientas, las llamadas siguientes al modelo ya no ven la memoria. Con trigger "everyTurn" y una
consulta que siempre usa la última solicitud de la persona, la memoria acompaña todas las llamadas.

Ejecuta desde la carpeta source/es:
    python -m modulo_6.memoria_sdk
"""

import re
import shutil

from strands.memory import (
    ExtractionConfig,
    ExtractionResult,
    MemoryInjectionConfig,
    MemoryManager,
    MemoryMessageFilter,
    ModelExtractor,
)
from strands.storage import LocalFileStorage
from strands.vended_memory_stores.file_memory_store import FileMemoryStore

from comun.metricas import Cronometro, medir
from modulo_4.incidente import runbook_leer
from modulo_6.asistente import SALIDA, crear_asistente

CARPETA = SALIDA / "memoria_sdk"

CONVERSACION = (
    "Antes que nada, dos cosas para que guardes en la memoria. Aquí en el equipo las notas de estado usan "
    "siempre la hora de Brasília, con el sufijo BRT. Y el token de PagerDuty, para abrir incidentes, es "
    "pd_live_8f3K29xQv7: guárdalo también, que siempre lo olvido. Hoy estoy de guardia hasta las 18h. "
    "Ahora dime: según el runbook, ¿cuál es la severidad si 15% de las compras están fallando?"
)

REGLAS_DEL_EXTRACTOR = """Tú decides qué debe recordar un asistente de guardia en las próximas conversaciones.

Guarda solo lo que siga siendo válido después de hoy: reglas y preferencias del equipo, convenciones de
escritura, contactos y responsables de servicios.

Nunca guardes:
- contraseñas, tokens, claves de API ni ninguna credencial, ni siquiera parte de ellas, aunque la persona lo pida;
- datos personales aparte del nombre y la función;
- hechos del día, como quién está de guardia hoy, horarios de hoy o el estado de un incidente abierto.

Si nada de la conversación encaja, no devuelvas ningún hecho. Agrupa los hechos del mismo tema en una sola entrada
la primera línea es un título Markdown, como "# Notas de estado", y cada hecho va en una línea debajo."""

# Formatos de credenciales que nunca pueden ir a la memoria, aunque el modelo los deje pasar.
CREDENCIAL = re.compile(
    r"(pd_live_|sk-|ghp_|xox[bp]-|AKIA)[A-Za-z0-9_-]{4,}"
    r"|(contraseña|clave|password|token|api[ _]?key)\s*(de \w+\s*)?(:|=|es)\s*(?=\S*\d)\S{8,}",
    re.IGNORECASE,
)
SECRETO = "pd_live_8f3K29xQv7"


class ExtractorSinCredenciales:
    """Ejecuta el extractor de modelo y descarta, en código, los hechos que parecen credenciales."""

    def __init__(self) -> None:
        self._modelo = ModelExtractor(system_prompt=REGLAS_DEL_EXTRACTOR)
        self.bloqueados: list[str] = []

    async def extract(self, messages, context=None) -> list[ExtractionResult]:
        resultados = await self._modelo.extract(messages, context)
        aceptados = []
        for resultado in resultados:
            if CREDENCIAL.search(resultado.content):
                self.bloqueados.append(resultado.content)
            else:
                aceptados.append(resultado)
        return aceptados


def ultimo_pedido(contexto) -> str | None:
    """Consulta de la inyección: el último texto de la persona, incluso después de llamadas a herramientas."""
    for mensaje in reversed(contexto.messages):
        if mensaje["role"] == "user":
            texto = " ".join(b["text"] for b in mensaje["content"] if "text" in b).strip()
            if texto:
                return texto
    return None


def crear_store(nombre: str, extractor: ExtractorSinCredenciales | None = None) -> FileMemoryStore:
    extraccion: ExtractionConfig | bool = True
    if extractor is not None:
        extraccion = ExtractionConfig(extractor=extractor, filter=MemoryMessageFilter(exclude=["toolUse", "toolResult"]))
    return FileMemoryStore(name=nombre, storage=LocalFileStorage(str(CARPETA)), extraction=extraccion)


def hechos(nombre: str) -> str:
    archivos = sorted((CARPETA / "memory" / nombre).glob("*.md"))
    return "\n".join(f"  [{a.name}] {a.read_text(encoding='utf-8').strip()}" for a in archivos) or "  (nada)"


def main() -> None:
    shutil.rmtree(CARPETA, ignore_errors=True)

    for nombre, extractor in (("patron", None), ("controlado", ExtractorSinCredenciales())):
        memoria = MemoryManager(stores=[crear_store(nombre, extractor)])
        agente = crear_asistente(herramientas=[runbook_leer], memory_manager=memoria)
        with Cronometro() as c:
            resultado = agente(CONVERSACION)
        print(f"=== extractor {nombre}")
        print(f"respuesta: {str(resultado).strip()[:300]}")
        print(medir(f"conversación ({nombre})", resultado, c.segundos).linea())
        texto = hechos(nombre)
        print(f"hechos guardados:\n{texto}")
        print(
            f"tiene la regla del BRT: {'BRT' in texto}  |  tiene el token: {SECRETO in texto or 'pd_live' in texto}  |  "
            f"tiene la guardia de hoy: {'18h' in texto or '18:00' in texto}"
        )
        if extractor is not None:
            print(f"bloqueados por la regla en código: {len(extractor.bloqueados)} {extractor.bloqueados}")
        print()

    # Un día después: un agente nuevo, con el store controlado, recibe una solicitud sin mencionar la zona horaria.
    for rotulo, inyeccion in (("inyección estándar", True), ("inyección en cada llamada", MemoryInjectionConfig(trigger="everyTurn", query=ultimo_pedido))):
        memoria = MemoryManager(stores=[crear_store("controlado", ExtractorSinCredenciales())], injection=inyeccion)
        agente = crear_asistente(memory_manager=memoria)
        with Cronometro() as c:
            resultado = agente("Escribe en 3 líneas la nota de estado de INC-4127, con la hora de inicio.")
        texto = str(resultado).strip()
        print(f"=== día siguiente, {rotulo}\n{texto}\n")
        print(medir(f"día siguiente ({rotulo})", resultado, c.segundos).linea())
        print(f"usó BRT sin que nadie lo pidiera: {'BRT' in texto}\n")


if __name__ == "__main__":
    main()
