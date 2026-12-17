# Camada Bronze — Ingestão (`src/ingestao/`)

A camada Bronze é responsável por coletar e armazenar os artefatos **em seu formato original** (`HTML`, `PDF`, `DOC`, `DOCX`, imagens de tutoriais), garantindo imutabilidade, isolamento por contexto e rastreabilidade por SHA-256.

---

## 1. Estrutura de Módulos

```text
src/ingestao/
├── comum/
│   ├── cliente_http.py          # Cliente HTTP assíncrono (httpx) com timeout, retry e cert ICP-Edu
│   ├── descoberta_documentos.py # Parser HTML leve para descobrir links de PDF/DOC/OwnCloud/Drive
│   └── escritor_bronze.py       # Escrita atômica (.tmp + .replace()) e gestão de proveniência JSON
└── extratores/
    ├── extrator_cops.py         # Processos seletivos, SISU, Vestibular, Seriado, Transferência
    ├── extrator_cursos.py       # Páginas de cursos de graduação
    ├── extrator_documentos.py   # Normas, portarias e resoluções
    ├── extrator_faqs.py         # FAQs de ingressantes e processos seletivos
    ├── extrator_institucional.py# Calendários e estrutura institucional
    ├── extrator_servicos.py     # Serviços aos discentes, matrículas, diplomas, estágios
    └── extrator_tutoriais.py    # Tutoriais (SIGAA, e-mail institucional)
```

---

## 2. Garantias de Confiabilidade

- **Escrita atômica (`escritor_bronze.py`):** todo arquivo é gravado primeiro em `<destino>.tmp` e substituído via `Path.replace()`, evitando arquivos corrompidos em caso de queda.
- **Deduplicação por SHA-256:** `salvar_fontes_html_bronze` compara o SHA-256 do conteúdo baixado com o último registro em `<contexto>__proveniencia.json`; páginas inalteradas não são regravadas.
- **Certificado Institucional (`cliente_http.py`):** utiliza `CAMINHO_CERT_ICPEDU` (`infra/certs/rnp_icpedu_gr46_2025.pem`) para validar conexões HTTPS com servidores da UNIFEI/RNP sem desabilitar verificação TLS.
- **Descoberta e normalização de anexos (`descoberta_documentos.py`):**
  - Identifica links de `owncloud.unifei.edu.br`, `drive.unifei.edu.br`, `drive.google.com/file/`, `docs.google.com/document/` e `atosnormativos.unifei.edu.br`.
  - Converte URLs de visualização para download direto (`/download`, `uc?export=download`).
  - Filtra termos irrelevantes para o RAG (ex.: gabaritos, cadernos de prova, listas de convocados/homologação).
