# EPUB Chapter Assigner

Ferramenta em Python para reparar a tabela de conteúdos (TOC) de arquivos EPUB quebrados ou mal convertidos.

## O que faz

- Lê arquivos EPUB (que são ZIPs)
- Analisa a estrutura HTML dos capítulos usando detectores específicos por livro
- Reconstrói o `toc.ncx` com navegação hierárquica em dois níveis:
  - **Nível 1**: Capítulos, Apêndices, Prólogo, Índice
  - **Nível 2**: Seções numeradas dentro de cada capítulo
- Gera um arquivo EPUB corrigido com sufixo `_fixed.epub`

## Arquitetura

```
epub_chapter_assigner.py       # CLI entry point
├── core/
│   ├── models.py              # NavEntry dataclass
│   ├── chapter_detector.py    # ABC: ChapterDetector (interface)
│   ├── epub_reader.py         # Leitura/escrita do EPUB + agrupamento
│   └── toc_builder.py         # Gerador de toc.ncx
└── detectors/
    └── pragmatic_programmer.py # Detector para "O Programador Pragmático"
```

### Conceitos chave

- **ChapterDetector (ABC)**: Cada livro com layout único precisa de sua própria implementação
- **Detector retorna lista plana**: O agrupamento hierárquico (nesting) é feito pelo `EpubReader`
- **Cross-file grouping**: Um capítulo pode começar em `index_split_019.html` e suas seções em `index_split_020.html` — o leitor agrupa automaticamente

## Uso

```bash
# Dry-run para verificar o que será detectado
python3 epub_chapter_assigner.py "livro.epub" --detector pragmatic_programmer --dry-run

# Gerar EPUB corrigido
python3 epub_chapter_assigner.py "livro.epub" --detector pragmatic_programmer

# Output: livro_fixed.epub
```

## Criando um detector para um novo livro

Veja a documentação completa em [`.skills/epub-detector-creator/SKILL.md`](.skills/epub-detector-creator/SKILL.md).

Resumo rápido:

1. Analise a estrutura do EPUB:
```bash
unzip -l "livro.epub"
unzip -p "livro.epub" content.opf
unzip -p "livro.epub" index_split_000.html
```

2. Crie um arquivo em `detectors/<nome_do_livro>.py` extendendo `ChapterDetector`

3. Implemente o método `_detect()` que retorna `list[NavEntry]` com `level=1` para capítulos e `level=2` para seções

4. Teste com `--dry-run`

## Requisitos

- Python 3.10+
- beautifulsoup4

```bash
pip install beautifulsoup4
```

## Exemplo de output

```
Detected 11 top-level entries, 46 sections:

  [index_split_019.html] Prefácio
      [index_split_019.html#page_13] Para quem é este livro?
      [index_split_019.html#page_14] Como este livro está organizado
  [index_split_019.html#page_15] Capítulo 1 – Um Pragmatismo Prático
      [index_split_020.html#page_17] 1. O gato comeu meu código-fonte
      [index_split_020.html#page_19] 2. Engenharia de software é católica
      ...
  [index_split_280.html#page_309] Apêndice A – Recursos
  ...
  [index_split_304.html] Índice
```

## Licença

MIT
