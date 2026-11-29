# Licenças de terceiros

O Serial ClipPRO incorpora ou adapta código dos projetos abaixo. Cada um continua sob a própria licença.

## AutoClip

- Projeto: https://github.com/artbyjazi/autoclip
- Partes adaptadas: `core/boundaries.py` (ajuste dos limites dos cortes, a partir de `pipeline/boundaries.py`) e `core/whisper.py` (registro das DLLs CUDA e escolha da precisão, a partir de `cuda.py` e `system.py`).
- Ideias também aproveitadas: lembrar encoders indisponíveis e normalização de áudio a -14 LUFS (`core/encoders.py`).

```
MIT License

Copyright (c) 2026 Jad Ghazi

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Fonte Bangers

- Licença: SIL Open Font License 1.1, em [assets/fonts/Bangers/OFL.txt](assets/fonts/Bangers/OFL.txt).

## YuNet (detecção de rostos)

- Projeto: https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet
- Arquivo: `assets/modelos/yunet/yunet_2023mar_dinamico.onnx`, gerado por `scripts/modelo_rostos.py` a partir de `face_detection_yunet_2023mar.onnx`. A única mudança é declarar a entrada com tamanho dinâmico; os pesos são os originais.
- Licença: MIT, em [assets/modelos/yunet/LICENSE](assets/modelos/yunet/LICENSE).
