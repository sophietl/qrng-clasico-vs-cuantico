# Aleatoriedad clásica vs. cuántica

Proyecto del electivo de Computación Cuántica, Universidad de La Frontera, 2026. Autora: Sophia Torres Lagos.

## Objetivo

El proyecto busca responder qué distingue a una fuente cuántica de una clásica cuando ambas superan las mismas pruebas estadísticas. Para ello separa tres propiedades: la calidad estadística, medida con las pruebas monobit, rachas, χ² por bloques de 8 bits y autocorrelación lag 1; la reproducibilidad, medida comparando el SHA-256 de los bits crudos en dos corridas con la misma semilla; y la impredecibilidad, medida con ataques de recuperación del estado interno.

## Fuentes

Las fuentes implementadas son `java.util.Random` (LCG de 48 bits), MT19937 (`random` de Python), `secrets` (CSPRNG de Python) y el simulador Qiskit Aer. Están pendientes el simulador Strange y el computador cuántico SpinQ Gemini Mini Pro (NMR, 2 cúbits), este último por problemas de calibración del equipo. Las fuentes cuánticas ejecutan un circuito de un cúbit con una compuerta Hadamard y una medición, y obtienen un bit por *shot*.

## Contenido

`harness.py` captura 10^6 bits por fuente en dos corridas con semilla 42, calcula el SHA-256 de los bits crudos, aplica las cuatro pruebas con α = 0,01 y corrección de Bonferroni (k = 16), y exporta `out/results.json` y las tablas LaTeX del informe. `JavaBits.java` es el adaptador de `java.util.Random`. `predict.py` ejecuta los ataques de recuperación de estado sobre el LCG de Java y sobre MT19937, con `secrets` como control. La carpeta `out/` contiene las capturas, los resultados y las tablas reportadas en el informe.

## Ejecución

Requiere Python 3.13 y OpenJDK 21.

```bash
pip install -r requirements.txt
javac JavaBits.java
python3 harness.py
python3 predict.py
```

Con las versiones registradas en `out/results.json`, las fuentes con semilla reproducen exactamente los SHA-256 reportados. `secrets` genera secuencias distintas en cada ejecución, por diseño.

## Resultados

Las cuatro fuentes implementadas superan las cuatro pruebas estadísticas; el menor p-valor observado es 0,054. Con la misma semilla, `java.util.Random`, MT19937 y Qiskit Aer producen secuencias idénticas bit a bit. El estado de `java.util.Random` se recupera con 3 salidas y el de MT19937 con 624, y en ambos casos se predice el 100 % de las 1 000 salidas siguientes. El mismo ataque sobre `secrets` acierta un 50,4 % de los bits, lo que equivale al azar.

## Limitaciones

Superar pruebas estadísticas no acredita seguridad criptográfica, y no se ejecuta la batería NIST SP 800-22 completa. Qiskit Aer es cómputo clásico, por lo que su salida no constituye aleatoriedad cuántica. Antes de analizar los datos del SpinQ se verificará si sus *shots* provienen de medición física o de muestreo por software.
