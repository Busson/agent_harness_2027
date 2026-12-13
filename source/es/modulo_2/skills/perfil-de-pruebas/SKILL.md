---
name: perfil-de-pruebas
description: Úsalo cuando la tarea sea encontrar pruebas lentas, medir el tiempo de la suite de pruebas o explicar por qué una prueba tarda en un proyecto Python con pytest.
---

# Perfil de pruebas con pytest

Objetivo: señalar la prueba más lenta y la causa en el código, con evidencia medida, no supuesta.

1. Mide antes de leer el código. Ejecuta la suite una vez con los tiempos:
   `python -m pytest -q --durations=5 -p nodo:cacheprovider`
   El `--durations=5` lista las cinco pruebas más lentas; el resto queda oculto.
2. Abre la prueba más lenta y la función que llama. Busca, en este orden:
   - bucle que busca un elemento en una lista (`x in lista`) dentro de otro bucle: tiempo cuadrático;
   - entrada grande creada en la propia prueba;
   - espera fija (`sleep`), red o disco;
   - fixture costosa que se ejecuta en cada prueba.
3. Confirma la hipótesis con un número, por ejemplo, ejecutando solo esa prueba con la mitad de la entrada.
4. Responde con: nombre de la prueba, tiempo medido, archivo y línea de la causa, y la corrección sugerida
   en una frase. No modifiques archivos del proyecto.
