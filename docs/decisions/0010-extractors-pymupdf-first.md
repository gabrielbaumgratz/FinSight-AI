# ADR-0010: PyMuPDF e python-docx primeiro, Unstructured opcional

- **Status:** Aceito
- **Data:** 2026-12-01

## Contexto

O Unstructured oferece amplo suporte a formatos, mas traz uma árvore grande de dependências e processamento mais lento; PDFs financeiros precisam, na maioria, de texto, blocos de layout, tabelas e OCR.

## Decisão

Usar PyMuPDF (texto, blocos de layout, `find_tables`, integração com OCR via Tesseract) para PDF, python-docx para DOCX e um decoder simples para TXT, atrás de um protocol `Extractor`. O Unstructured pode ser conectado como extrator opcional.

## Consequências

- **Pró:** Imagens menores, ingestão mais rápida, controle fino sobre os números de página.
- **Contra:** Alguns layouts exóticos são tratados pior; acompanhado por testes de extração e pela avaliação.
