# Runbook: lentitud de imágenes en la CDN

## Señales
- Latencia p95 de la CDN superior a 800 ms; las páginas se abren sin imágenes.

## Qué hacer
1. Verifica si hubo una publicación de catálogo en los 30 minutos anteriores.
2. Purga la caché de la CDN. La propagación tarda aproximadamente 20 minutos: avisa al equipo de atención.
