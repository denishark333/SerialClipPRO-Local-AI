# Como contribuir com o Serial ClipPRO

[English](CONTRIBUTING.md) | **Português**

Obrigado pelo interesse no Serial ClipPRO! Ele é um app local, gratuito e de código aberto, e toda contribuição é bem-vinda, de qualquer tamanho: relatos de bug, ideias, traduções, testes em outros hardwares e código.

Ao participar, você concorda em seguir o nosso [Código de Conduta](CODE_OF_CONDUCT.md).

Você pode escrever em **português ou inglês**. Os dois idiomas são bem-vindos em Issues, Pull Requests e revisões.

## Por onde começar

Chegou agora? Procure as Issues com o rótulo [`good first issue`](https://github.com/denishark333/SerialClipPRO-Local-AI/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22). Cada uma diz o que mudar, quais arquivos abrir e como testar, então você não precisa conhecer o app inteiro antes. As Issues com [`help wanted`](https://github.com/denishark333/SerialClipPRO-Local-AI/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22help%20wanted%22) são maiores ou precisam de hardware ou de conteúdo que o mantenedor não tem.

Antes de começar, comente na Issue, para ninguém fazer o mesmo trabalho duas vezes. Dúvidas também são bem-vindas lá.

## Como ajudar

- **Relatar bugs** com detalhes suficientes para reproduzir (veja abaixo).
- **Sugerir melhorias** explicando o problema que você quer resolver, não só a solução.
- **Testar em outros hardwares**, principalmente placas AMD e Intel, e contar o resultado.
- **Testar VODs de outras plataformas, idiomas e tipos de conteúdo** e contar como a curadoria e as legendas se comportaram.
- **Melhorar as traduções** da interface (`frontend/src/i18n/`).
- **Enviar código**: correções, desempenho ou funcionalidades combinadas numa Issue.

## Relatando um bug

Abra uma Issue pelo formulário **Bug report**. Ele pede:

- Versão do Serial ClipPRO, versão do Windows, processador, RAM e placa de vídeo.
- O modelo de IA usado no Ollama.
- A origem do vídeo (Twitch, YouTube, Kick ou arquivo local) e o modo de análise.
- A etapa em que o problema aconteceu e a mensagem de erro, com print se possível.
- Os logs relevantes:
  - Instalação: `%LOCALAPPDATA%\Serial ClipPRO\instalacao.log`
  - Atualização pelo app: `%LOCALAPPDATA%\Serial ClipPRO\logs\atualizacao.log`

**Revise os logs antes de publicar** e remova informações pessoais, tokens e URLs privadas.

Encontrou um problema de segurança? **Não** abra uma Issue pública. Siga a [Política de Segurança](SECURITY.md).

## Preparando o ambiente de desenvolvimento

Requisitos: Windows, Python, Node, FFmpeg/ffprobe no PATH e o [Ollama](https://ollama.com) com pelo menos um modelo (`gemma4:12b` recomendado). Com placa NVIDIA, instale `nvidia-cublas-cu12` no ambiente para transcrever na GPU.

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
cd frontend
npm ci
npm run build
cd ..
venv\Scripts\python.exe main.py
```

Abra http://127.0.0.1:8765. Para recarregar a interface automaticamente, deixe o backend rodando e execute `npm run dev` em `frontend`. Reinicie o `main.py` depois de mudar o código do backend.

Você pode gerar o seu próprio instalador com `scripts/build_installer.ps1 -SemAssinatura` (veja a seção Desenvolvimento do README). As versões oficiais são assinadas pelo mantenedor, e o atualizador do app só aceita instaladores com essa assinatura.

## Lendo o código

A maioria dos nomes e comentários do código está em português. A tabela abaixo traz as palavras que mais aparecem, com o equivalente em inglês. Ela existe para quem não lê português; os nomes não precisam ser trocados.

| Português | Inglês | Onde aparece |
|---|---|---|
| `corte`, `cortes` | clip, clips | em todo lugar; um vídeo vertical tirado da VOD |
| `entrada` | input | o link ou arquivo local que o usuário colou |
| `fonte`, `origem` | source | o vídeo original e de onde ele veio |
| `execucao`, `pipeline` | run | uma análise do começo ao fim (`core/pipeline.py`, `core/execution.py`) |
| `cancelamento` | cancellation | parar uma execução (`execucao.verificar()` confere) |
| `curadoria` | curation | a IA escolhendo os melhores momentos (`core/curation.py`) |
| `modo` `picos` / `hibrido` / `contexto` | peaks / hybrid / full context | os três modos de análise |
| `amostra`, `trecho` | sample, excerpt | partes da VOD enviadas à IA |
| `gancho`, `nota` | hook, score | por que um momento foi escolhido e quão bom ele é |
| `transcricao` | transcription | fala em texto com o Whisper (`core/transcription.py`, `core/whisper.py`) |
| `legenda` | subtitle | as legendas no vídeo (`core/subtitles.py`, `frontend/src/legendas.js`) |
| `estudio` | studio | o editor de layout: webcam, podcast, conteúdo |
| `enquadramento`, `plano` | framing, shot | como o quadro vertical acompanha a ação (`core/planos.py`) |
| `rosto`, `rostos` | face, faces | detecção de rosto para o enquadramento (`core/rostos.py`) |
| `divisao` | split | o layout dividido e a posição da legenda entre as metades |
| `foco` | focus | a parte do conteúdo mantida no quadro |
| `marca` | branding, watermark | o logo do usuário nos cortes (`core/branding.py`) |
| `revisao` | review | a tela onde os cortes são conferidos antes de publicar (`core/review.py`) |
| `relatorio` | report | o resumo de uma execução em JSON |
| `registro`, `atividade`, `aviso`, `erro` | log, activity, warning, error | os logs (`core/registro.py`) |
| `textos`, `tr(...)` | texts, translate | mensagens do backend nos dois idiomas (`core/textos.py`) |
| `pasta`, `arquivo`, `caminho` | folder, file, path | manipulação de arquivos |
| `inicio`, `fim`, `duracao` | start, end, duration | tempos em segundos |
| `verificar`, `conferir` | check | validação antes de seguir |
| `salvar`, `carregar`, `limpar` | save, load, clean up | |

## Pull Requests

1. **Abra uma Issue antes** para qualquer coisa maior que uma correção pequena, assim combinamos a abordagem antes de você investir tempo.
2. Faça um fork do repositório e crie uma branch a partir da `main`.
3. **Um assunto por PR.** PRs pequenos e focados são revisados mais rápido.
4. Teste a mudança no app rodando, com mídia real.
5. Antes de abrir o PR, rode na raiz do repositório e em `frontend/`:
   ```powershell
   venv\Scripts\python.exe -m ruff check .
   cd frontend
   npm run lint
   npm run check:i18n
   npm test
   npm run build
   ```
   Os testes de tela clicam e digitam num navegador simulado: comece o arquivo de teste com `// @vitest-environment jsdom` e use a Testing Library (exemplo: `frontend/test/painelConfiguracoes.test.jsx`).
6. Preencha o modelo de Pull Request.

A suíte de testes e os dois lints rodam automaticamente em todo PR (GitHub Actions). O mantenedor também testa a mudança no app antes do merge. Um PR pode ser aceito, devolvido com pedidos de ajuste ou recusado com explicação.

## Regras do projeto

- **Texto da interface nos dois idiomas.** Nunca escreva texto fixo nos componentes: adicione a chave em `frontend/src/i18n/pt.js` **e** em `frontend/src/i18n/en.js`. O `npm run check:i18n` confere se os dois batem. Mensagens do backend para o usuário passam por `core/textos.py`.
- **Nada de dados reais de terceiros.** Não envie links de VODs reais, nomes de canais, transcrições, logs de usuários ou vídeos que não são seus. Use exemplos fictícios.
- **Nada de arquivos locais.** Configurações (`config_*.json`), cortes gerados, caches, logs e marca pessoal ficam fora do git. O `.gitignore` já cobre isso.
- **Nada de segredos.** Nunca envie chaves, tokens ou arquivos `.env`.
- **Tudo local.** O Serial ClipPRO processa tudo na máquina do usuário. Mudanças que enviem dados do usuário para serviços externos não serão aceitas.

## Licença

O Serial ClipPRO é distribuído sob a [Licença MIT](../LICENSE). Ao contribuir, você concorda que a sua contribuição será licenciada sob a mesma licença.
