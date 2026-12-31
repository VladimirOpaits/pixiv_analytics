# Dibujar en el ordenador de Vova (Ubuntu)

Guía para Vova, o para Codex si trabaja en ese ordenador con el permiso de Vova. Hace falta Ubuntu
24.04 o posterior, la RTX 4050 y unos 25 GB libres. Los bloques se pegan en la terminal.

Probado en Ubuntu 24.04 sin tarjeta gráfica: la instalación de ComfyUI y la conexión con `manga.py`
funcionan. Falta probar el controlador de NVIDIA y el dibujo con el modelo real.

## 1. Controlador de NVIDIA

Comprueba si ya funciona:

```
nvidia-smi
```

Si aparece la RTX 4050, pasa al paso 2. Si no, instálalo y reinicia:

```
sudo apt update && sudo apt upgrade
sudo ubuntu-drivers install
sudo reboot
```

## 2. Instalar ComfyUI

```
sudo apt install -y git wget python3-venv
mkdir -p ~/manga && cd ~/manga
git clone https://github.com/Comfy-Org/ComfyUI.git
cd ComfyUI
python3 -m venv venv
./venv/bin/pip install torch torchvision torchaudio --extra-index-url https://download.pytorch.org/whl/cu130
./venv/bin/pip install -r requirements.txt
./venv/bin/python -c "import torch; print(torch.cuda.is_available())"
```

La última línea debe mostrar `True`.

## 3. Descargar el modelo (6,94 GB)

```
cd ~/manga/ComfyUI/models/checkpoints
wget -c https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0-opt.safetensors
```

Si se corta, repite el comando y continúa por donde iba.

## 4. Descargar este proyecto

```
cd ~/manga
git clone https://github.com/VladimirOpaits/pixiv_analytics.git
```

## 5. Dibujar la página de prueba

En una terminal, arranca ComfyUI y déjala abierta. Está listo cuando muestra
`To see the GUI go to: http://127.0.0.1:8188`.

```
cd ~/manga/ComfyUI && ./venv/bin/python main.py
```

En otra terminal:

```
cd ~/manga/pixiv_analytics
time ../ComfyUI/venv/bin/python manga.py ejemplos/capitulo.json --motor comfyui --modelo animagine-xl-4.0-opt.safetensors --pasos 28 --cfg 5
```

Son cuatro viñetas. La primera tarda más porque carga el modelo. El resultado queda en
`salida/pagina_001.png`. Si se corta, repite el comando: las viñetas ya hechas se reutilizan.

## 6. Devolver el resultado

```
cd ~/manga/pixiv_analytics && tar czf ~/manga/salida.tar.gz salida
```

Envía a Aslam `~/manga/salida.tar.gz` y el tiempo `real` que mostró el comando del paso 5. Aslam se
lo pasa a Claude. No lo subas aquí: el repositorio es público.

## 7. Dibujar una página de vuestra novela

Prepara tu versión de `ejemplos/beat_sheet.json` en `~/manga/plan.json`. Ejecuta
`../ComfyUI/venv/bin/python compilar.py ~/manga/plan.json --salida ~/manga/pagina1.json` y repite el segundo comando del paso 5 con `~/manga/pagina1.json`. Al estar fuera del proyecto, no se
sube por error.

## Si algo falla

| Qué ves | Qué hacer |
|---|---|
| `nvidia-smi` falla después de reiniciar | Abre «Controladores adicionales» y elige el controlador de NVIDIA marcado como privativo y probado. |
| El paso 2 termina en `False` | Comprueba que `nvidia-smi` funciona. Si funciona, envía a Aslam el error de `./venv/bin/python -c "import torch; torch.cuda.init()"`. |
| «No se puede conectar con el generador» | ComfyUI no está abierto o usa otra dirección. Si es otra, añade `--url` y esa dirección. |
| «El generador respondió 400» y `ckpt_name` | El modelo no está en `checkpoints` o tiene otro nombre. |
| `out of memory` o `Killed` | Cierra navegador, juegos y otros programas, reinicia ComfyUI y repite el comando. |

Para cualquier otra cosa, copia el error completo y pásaselo a Aslam o escríbelo en `PARA_CODEX.md`.
