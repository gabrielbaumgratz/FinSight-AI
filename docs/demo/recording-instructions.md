# Instruções de gravação

## Gravação automatizada (o que gerou `finsight-demo.mp4`)

```bash
# 1. Start the stack locally (no Docker needed)
cd backend && uv run python scripts/run_local.py --worker        # API + Celery worker
cd frontend && npm run dev                                        # UI on :5173
cd backend && uv run python scripts/seed_demo.py                  # demo account + 7 fictional reports

# 2. Record the walkthrough (Playwright drives installed Chrome, 1440×900)
cd frontend && node scripts/record-demo.mjs                       # writes docs/demo/build/walkthrough.webm + captions.srt

# 3. Assemble title cards + walkthrough + burned-in captions (FFmpeg)
node scripts/build-demo-video.mjs                                 # writes docs/demo/finsight-demo.mp4
```

O script de gravação executa as ações reais (upload, pergunta, clique na citação, PDF, comparação) contra o app em execução; nada é simulado no navegador. Ele registra o horário de início de cada cena e gera as legendas a partir da narração em [video-script.md](video-script.md).

## Adicionando uma narração em voz

O MP4 tem legendas e não tem voz. Para gravar a narração:

1. Leia as falas de [video-script.md](video-script.md) nos tempos de cada cena; 140–150 palavras por minuto funciona bem.
2. Grave em WAV de 48 kHz.
3. Faça a mixagem: `ffmpeg -i docs/demo/finsight-demo.mp4 -i narration.wav -c:v copy -c:a aac -shortest finsight-demo-voice.mp4`

## Gravando manualmente (OBS ou similar)

- Janela de 1440×900, tema claro, zoom do navegador em 100%, barra de favoritos oculta.
- Rode o seed antes; arquive as conversas antigas para que a lista de pesquisas comece vazia.
- Siga o [storyboard.md](storyboard.md); pause cerca de um segundo após cada clique.
- Mantenha o selo "Mock provider" visível nas cenas 6 a 10, ou configure um LLM real antes e grave de novo.
