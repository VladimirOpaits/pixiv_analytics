# Dibujar en el ordenador de Boba

Guía para Boba, o para Codex si trabaja en ese ordenador con el permiso de Boba. Hace falta Windows
10 u 11, la RTX 4050 y unos 20 GB libres. No hay que instalar Python.

Los pasos salen de la documentación oficial, pero todavía no los hemos probado en este equipo.

## 1. Instalar ComfyUI

1. Actualiza el controlador de la tarjeta gráfica desde https://www.nvidia.com/drivers
2. Descarga ComfyUI portátil (unos 2 GB):
   https://github.com/Comfy-Org/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z
3. Descomprímelo en `C:\manga` con [7-Zip](https://7-zip.org). Debe quedar
   `C:\manga\ComfyUI_windows_portable`.

## 2. Descargar el modelo

1. Descarga Animagine XL 4.0 (6,94 GB):
   https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0-opt.safetensors
2. Guárdalo en `C:\manga\ComfyUI_windows_portable\ComfyUI\models\checkpoints`.

## 3. Descargar este proyecto

1. Descarga https://github.com/VladimirOpaits/pixiv_analytics/archive/refs/heads/main.zip
2. Descomprímelo en `C:\manga`. Debe quedar `C:\manga\pixiv_analytics-main\manga.py`.

## 4. Dibujar la página de prueba

1. Abre `run_nvidia_gpu.bat`, en `C:\manga\ComfyUI_windows_portable`. Deja abierta la ventana negra.
   Está listo cuando se abre ComfyUI en el navegador.
2. Abre PowerShell y pega estas dos líneas, una a una:

```
cd C:\manga\pixiv_analytics-main
..\ComfyUI_windows_portable\python_embeded\python.exe manga.py ejemplos\capitulo.json --motor comfyui --modelo animagine-xl-4.0-opt.safetensors --pasos 28 --cfg 5
```

Son cuatro viñetas. La primera tarda más porque carga el modelo. El resultado queda en
`C:\manga\pixiv_analytics-main\salida\pagina_001.png`. Si se corta, repite el comando: sigue por
donde iba.

## 5. Devolver el resultado

Envía a Aslam la carpeta `salida` comprimida en un zip, y dile cuánto tardó cada viñeta. Aslam se la
pasa a Claude. No la subas aquí: el repositorio es público.

## 6. Dibujar una página de vuestra novela

Copia `ejemplos\capitulo.json` con otro nombre, cambia personajes, prompts y textos, y repite el
comando del paso 4 con ese archivo. Tampoco lo subas aquí si no quieres que se vea la novela.

## Si algo falla

| Qué ves | Qué hacer |
|---|---|
| «No se puede conectar con el generador» | ComfyUI no está abierto, o su dirección no es `http://127.0.0.1:8188`. Si es otra, añade `--url` y esa dirección. |
| «El generador respondió 400» y nombra el modelo | El archivo no está en `checkpoints` o tiene otro nombre. Reinicia ComfyUI después de moverlo. |
| `out of memory` | Cierra juegos, navegador y otros programas, reinicia ComfyUI y repite el comando. |
| ComfyUI no arranca | Actualiza el controlador de NVIDIA y copia el error de la ventana negra. |

Para cualquier otra cosa, copia el error completo y pásaselo a Aslam o escríbelo en `PARA_CODEX.md`.
