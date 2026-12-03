# OPH Manifest Builder

Editor para crear y revisar manifests OPH antes de incorporarlos al catálogo o al firmware. Vista previa del menú móvil, validación con el linter del repo y exportación del JSON legible y de los bytes compactos.

Desde la raíz de este repositorio:

```bash
python3 -m pip install jsonschema
python3 tools/builder/server.py
```

Abre [127.0.0.1:8765](http://127.0.0.1:8765/). Requiere Python 3.9 o posterior y un navegador moderno. El servidor escucha solo en la interfaz local; usa `--port` si necesitas otro puerto.

1. Empieza un manifest, carga un ejemplo del protocolo o importa un JSON.
2. Usa el formulario para editar identidad, idiomas, icono, transportes, autenticación, estado, opciones, apartados, ajustes y acciones. En campos abiertos como los argumentos del comando puedes editar el valor JSON directamente. La pestaña JSON da acceso al documento completo y a sus extensiones.
3. Interactúa con la vista previa móvil. Los valores son simulados. La vista usa el orden y las etiquetas del manifest y crea controles a partir de sus tipos.
4. Pulsa **Validar**. El servidor usa [`tools/linter/lint.py`](../linter/README.md), muestra los diagnósticos y calcula los bytes y el SHA-256 de la versión compacta. Cada edición exige validar de nuevo.
5. Descarga el JSON legible o los bytes compactos. Si el manifest declara icono, verifica también el PNG junto al manifest mediante `python3 tools/linter/lint.py --package ruta/al/manifest.json`.

El builder comprueba el documento; la simulación no transmite comandos a equipos. Las descargas quedan en el navegador y el editor no escribe archivos en el repositorio.

## Idioma de la interfaz

`locales/{en,es,de,fr,it,ja,ru,zh}.json` con `i18n.js`. El idioma se elige con `?lang=` y, si falta o no está en la lista, cae en español:

```bash
python3 tools/builder/server.py            # http://127.0.0.1:8765/?lang=en
```

```bash
python3 -m unittest discover -s tests -v
```

## Publicar los activos en open-hpa.com

La pestaña web del sitio usa los mismos archivos del editor y el mismo linter Python dentro de un Web Worker. Pyodide y su paquete `jsonschema` se cargan desde jsDelivr al validar por primera vez; el documento se procesa en el navegador.

Regenera los activos estáticos tras modificar el editor, el esquema, los ejemplos, los idiomas o el linter:

```bash
python3 tools/builder/sync-web.py                    # escribe en apps/open-hpa_com/public/oph-builder
python3 tools/builder/sync-web.py --check            # falla si hay activos desactualizados
python3 tools/builder/sync-web.py --destination ruta # checkout fuera del monorepo
```

El destino por supuesto solo existe en el checkout del monorepo; fuera de él hay que pasar `--destination`.
