# Vacantes universitarias para mi perfil

Revisa cada semana las páginas de convocatorias de las universidades de `config/universidades.yaml`,
filtra con tu perfil (`config/perfil.yaml`) y publica una página web con las vacantes marcadas como
**alta / media / baja**. Todo gratis: GitHub Actions (revisión) + GitHub Pages (página).

## Puesta en marcha (una sola vez, ~10 minutos)

1. Crea una cuenta en github.com y un repositorio nuevo (por ejemplo `vacantes`). Puede ser privado,
   pero GitHub Pages gratis exige que sea público: no contiene datos personales, solo vacantes.
2. Sube el contenido de esta carpeta al repositorio (botón "Add file → Upload files").
3. Ve a **Settings → Pages**, elige "Deploy from a branch", rama `main`, carpeta `/docs`. Guarda.
4. Ve a **Actions → Revisión semanal de vacantes → Run workflow** para la primera corrida.
5. Abre la página (la dirección aparece en Settings → Pages). Desde ahí se actualiza sola cada lunes, 7:00 a. m.

## Después de la primera corrida
Abre "Estado de la última revisión por universidad" al final de la página. Donde diga
"Sin acceso: revisar URL" o 0 vacantes, hay que corregir la dirección en `config/universidades.yaml`.

## Cómo decide el ajuste
- **Se descarta**: monitorías, prácticas, cargos administrativos, convocatorias ya cerradas, o sin relación con tus temas.
- **Ciudad y modalidad**: remota sirve en cualquier ciudad; presencial solo si es de planta, salvo Bogotá y Cali (todo sirve).
- **Alta**: coincide con varios temas núcleo (antropología, género, enfoque diferencial, desarrollo rural, agrarias…).
- **Media / baja**: coincidencia parcial. Baja automáticamente si parece exigir doctorado; se baja un nivel si pide publicaciones.
- Es una lectura automática de texto: siempre abre la convocatoria para confirmar requisitos.

## Cambiar cosas
- Agregar universidades: copia un bloque en `config/universidades.yaml`.
- Ajustar temas o pesos: `config/perfil.yaml`.
- Probar la lógica: `pip install -r requirements.txt pytest && pytest`.
