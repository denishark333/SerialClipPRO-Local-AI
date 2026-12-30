# Licenças de terceiros

O Serial ClipPRO incorpora ou adapta código, fontes e modelos dos projetos abaixo. Cada um continua sob a própria licença; a licença MIT do aplicativo não substitui essas licenças.

A composição das bibliotecas Python/nativas, do frontend e dos downloads da instalação é descrita em [THIRD_PARTY_COMPONENTS.md](THIRD_PARTY_COMPONENTS.md). Os novos builds incluem `THIRD_PARTY_NOTICES/`, com textos originais de licenças, fontes de obtenção e índice de hashes. Isso não altera retroativamente o instalador 3.2.4 já publicado.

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

- Bangers Regular: https://github.com/google/fonts/tree/main/ofl/bangers. Arquivo original distribuído sem alterações.
- Licença: SIL Open Font License 1.1, em [assets/fonts/Bangers/OFL.txt](assets/fonts/Bangers/OFL.txt).

## Fontes Anton e Oswald

- Anton Regular: https://github.com/google/fonts/tree/main/ofl/anton. Arquivo original distribuído sem alterações.
- Oswald SemiBold: https://github.com/googlefonts/OswaldFont/tree/main/fonts/ttf. Arquivo original distribuído sem alterações.
- Licença: SIL Open Font License 1.1, incluída em [assets/fonts/Anton/OFL.txt](assets/fonts/Anton/OFL.txt) e [assets/fonts/Oswald/OFL.txt](assets/fonts/Oswald/OFL.txt).

## Fontes Space Grotesk, Orbitron, Audiowide e Freckle Face

- Space Grotesk Bold: https://github.com/floriankarsten/space-grotesk/tree/master/fonts/ttf/static.
- Orbitron SemiBold: https://github.com/googlefonts/orbitron-vf/tree/master/fonts/ttf.
- Audiowide Regular: https://github.com/google/fonts/tree/main/ofl/audiowide.
- Freckle Face Regular: https://github.com/google/fonts/tree/main/ofl/freckleface.
- Arquivos originais distribuídos sem alterações, sob a SIL Open Font License 1.1. Créditos e licenças incluídos em [assets/fonts/SpaceGrotesk/OFL.txt](assets/fonts/SpaceGrotesk/OFL.txt), [assets/fonts/Orbitron/OFL.txt](assets/fonts/Orbitron/OFL.txt), [assets/fonts/Audiowide/OFL.txt](assets/fonts/Audiowide/OFL.txt) e [assets/fonts/FreckleFace/OFL.txt](assets/fonts/FreckleFace/OFL.txt).

## Fontes Sora e Edu QLD Hand

- Sora Bold: https://fonts.google.com/specimen/Sora. Copyright 2019 The Sora Project Authors.
- Edu QLD Hand Bold: https://fonts.google.com/specimen/Edu+QLD+Hand. Copyright 2023 The QLD School Hand Australia Project Authors.
- Arquivos do Google Fonts distribuídos sem alterações, sob a SIL Open Font License 1.1, incluída em [assets/fonts/Sora/OFL.txt](assets/fonts/Sora/OFL.txt) e [assets/fonts/EduQLDHand/OFL.txt](assets/fonts/EduQLDHand/OFL.txt).

## Fontes Permanent Marker e Schoolbell

- Famílias distribuídas: Permanent Marker Regular e Schoolbell Regular.
- Projetos: https://github.com/google/fonts/tree/main/apache/permanentmarker e https://github.com/google/fonts/tree/main/apache/schoolbell.
- Copyright (c) 2010 by Font Diner, Inc. All rights reserved.
- Arquivos originais distribuídos sem alterações, sob a Apache License 2.0. Licenças completas incluídas em [assets/fonts/PermanentMarker/LICENSE.txt](assets/fonts/PermanentMarker/LICENSE.txt) e [assets/fonts/Schoolbell/LICENSE.txt](assets/fonts/Schoolbell/LICENSE.txt).

## YuNet (detecção de rostos)

- Projeto: https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet
- Arquivo: `assets/modelos/yunet/yunet_2023mar_dinamico.onnx`, gerado por `scripts/modelo_rostos.py` a partir de `face_detection_yunet_2023mar.onnx`. A única mudança é declarar a entrada com tamanho dinâmico; os pesos são os originais.
- Licença: MIT, em [assets/modelos/yunet/LICENSE](assets/modelos/yunet/LICENSE).

## MODNet (recorte da pessoa)

- Projeto: https://github.com/ZHKKKe/MODNet, de Zhanghan Ke, Jiayu Sun, Kaican Li, Qiong Yan e Rynson W. H. Lau.
- Arquivo: `assets/modelos/modnet/modnet.onnx`, a conversão para ONNX publicada em https://huggingface.co/Xenova/modnet (`onnx/model.onnx`). Arquivo distribuído sem alterações, com SHA-256 `07c308cf0fc7e6e8b2065a12ed7fc07e1de8febb7dc7839d7b7f15dd66584df9`.
- Uso no app: o Texto animado, para o texto passar por trás da pessoa. Roda no computador do usuário.
- Licença: Apache License 2.0, em [assets/modelos/modnet/LICENSE](assets/modelos/modnet/LICENSE).

## PP-HumanSeg (a cabeça sem a cadeira)

- Projeto: https://github.com/PaddlePaddle/PaddleSeg, dos PaddlePaddle Authors.
- Arquivo: `assets/modelos/pphumanseg/human_segmentation_pphumanseg_2023mar.onnx`, a conversão para ONNX publicada em https://github.com/opencv/opencv_zoo/tree/main/models/human_segmentation_pphumanseg. Arquivo distribuído sem alterações, com SHA-256 `552d8a984054e59b5d773d24b9b12022b22046ceb2bbc4c9aaeaceb36a9ddf24`.
- Uso no app: refaz de perto o recorte da cabeça, para a cadeira não ir junto com a pessoa. Roda no computador do usuário.
- Licença: Apache License 2.0, em [assets/modelos/pphumanseg/LICENSE](assets/modelos/pphumanseg/LICENSE).

## With Icons (os ícones das cenas do Modo Livre)

- Projeto: https://www.npmjs.com/package/@withicons/soft3d, versão 0.7.3.
- Arquivos: os 22 PNG de `assets/cenas/` (`barco`, `bussola`, `caveira`, `comentar`, `compartilhar`, `controle`, `coroa`, `estrela`, `filme`, `fone`, `gostei`, `joia`, `local`, `mapa`, `medalha`, `moedas`, `navio`, `nuvem`, `regua`, `sino`, `trofeu` e `tv`), ícones do conjunto Soft 3D convertidos de SVG para PNG. O desenho é o original.
- Licença: MIT, em [assets/cenas/LICENSE.txt](assets/cenas/LICENSE.txt).

## Logos das redes (as cenas de "me segue" do Modo Livre)

- Arquivos: os PNG de `assets/cenas/redes/` e os ícones das plataformas na tela.
- Twitch, YouTube, Kick, Instagram, TikTok e Facebook são marcas dos seus donos e não fazem parte da licença deste projeto. Elas aparecem na forma e nas cores originais, só para indicar o canal da própria pessoa, sem parceria nem aprovação dessas empresas.
