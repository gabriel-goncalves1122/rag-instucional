# 01 — Visão Geral da Ideia e Arquitetura Conceitual do RAG

Este documento consolida a proposta inicial para o **Chatbot RAG da PRG/UNIFEI**, desenhado a partir do mapeamento completo do portal [`https://prg.unifei.edu.br/`](https://prg.unifei.edu.br/).

---

## 1. Público-Alvo e Necessidades

O acervo da PRG atende dois grandes perfis que se beneficiam diretamente de um assistente conversacional:

1. **Futuros Alunos (Candidatos)**
   - **Dores principais:** entender modalidades de ingresso (SISU, Vestibular, Seriado, Transferência/Portador de Diploma), regras de cotas (renda, heteroidentificação, PcD), notas de corte, isenção de taxa, cursos disponíveis por campus e benefícios estudantis (gratuidade, moradia, RU, auxílios).
   - **Fontes-chave:** páginas da COPS (`/cops/*`), FAQs de ingresso/SISU/cotas, páginas de cursos (`/cursos/*`) e simuladores.

2. **Alunos Ingressantes (Recém-aprovados e 1º ano)**
   - **Dores principais:** como fazer a matrícula digital (`ps-vagasiniciais.unifei.edu.br`), quais documentos enviar, como criar e acessar o e-mail institucional (`@unifei.edu.br`), como se cadastrar no SIGAA (desktop e celular), como funciona Wi-Fi EDUROAM, biblioteca, trote (proibido), seguro estudantil, ajuste de matrícula e regras básicas da Norma de Graduação (trancamento, regime excepcional, desligamento).
   - **Fontes-chave:** `faq_ingressantes`, `faq-documentacao-para-matricula`, `tutoriais-unifei`, `documentos`, `servicos-aos-discentes` e contatos dos setores (CRA, CPAA, DEG/CAAI/CRAI).

---

## 2. Organização do Conhecimento em Camadas

Para evitar que o RAG misture regras gerais com prazos de editais específicos ou devolva respostas desatualizadas, o acervo deve ser indexado em **4 camadas lógicas**:

| Camada | O que entra | Papel nas respostas | Criticidade temporal |
| :--- | :--- | :--- | :--- |
| **Camada 1: Guias e FAQs (Q&A)** | As 8 páginas do `/faq-geral/` + FAQ do Vestibular + páginas de serviços | Respostas diretas, didáticas e rápidas para dúvidas recorrentes | Média (revisão semestral/anual) |
| **Camada 2: Base Normativa** | Documentos de `/documentos/` (Norma de Graduação, Heteroidentificação, Processos Seletivos, Disciplinar, Monitoria, Extensão) e Instruções Normativas | Fundamentação oficial ("pode ou não pode?", prazos legais, critérios de desligamento/trancamento) | Baixa (muda apenas por nova Resolução CEPEAd) |
| **Camada 3: Sazonal / Editais e Calendários** | Editais da COPS (SISU 2027, Vestibular 2027, Seriado, Transferência 2027.1), Calendários 2026/2027, datas de Ajuste de Matrícula e Notas de Corte | Datas, prazos, chamadas, locais de prova e exigências de um edital vigente | **Alta** (exige filtro por ano/edição) |
| **Camada 4: Catálogo Estruturado e Roteamento** | Os 50 cursos (`/cursos/*`), organograma PRG, e-mails/WhatsApp/horários dos setores e links de formulários/sistemas | Recomendar cursos por campus, indicar PPC no SIGAA e encaminhar para o setor/formulário exato | Baixa/Média |

---

## 3. Estratégia de Ingestão por Formato de Fonte

O levantamento mostrou que o site da PRG é um **hub** que aponta para múltiplos formatos e sistemas externos. Cada formato exige um extrator próprio:

1. **HTML com Acordeões (FAQs)**
   - **Onde aparece:** 8 subpáginas de `/faq-geral/` e `/cops/vestibular-2027/`.
   - **Estratégia:** Parser HTML extraindo cada par `Pergunta + Resposta` como **1 chunk atômico** (sem quebrar respostas ao meio). Preservar links internos da resposta.
2. **HTML Institucional / Páginas de Cursos e Serviços**
   - **Onde aparece:** `/cursos/*`, `/cra/*`, `/cpaa/*`, `/cceae/*`, `/quem_somos/`, `/seguro/`, etc.
   - **Estratégia:** Extração limpa de texto (removendo cabeçalho, menu, barra de acessibilidade e rodapé), segmentando por seções (`h2`/`h3`). Para cursos, extrair também dados estruturados (campus, instituto, duração, turno, link PPC no SIGAA, status de extinção).
3. **Páginas Web de Atos Normativos (`atosnormativos.unifei.edu.br`)**
   - **Onde aparece:** Norma de Graduação e Norma de Curricularização da Extensão.
   - **Estratégia:** Scraping HTML segmentado por Capítulo / Seção / Artigo, mantendo o número da Resolução e do Artigo nos metadados para citação precisa.
4. **Arquivos no OwnCloud e Google Drive (`owncloud.unifei.edu.br`, `drive.unifei.edu.br`, `drive.google.com`)**
   - **Onde aparece:** 4 normas de `/documentos/`, editais/gabaritos da COPS, modelos de requerimentos, calendários, instruções normativas.
   - **Estratégia:** Mapear links diretos de download (`/download` no OwnCloud ou exportação no Drive), extrair texto/tabelas de PDFs e DOCXs, e versionar por hash/data para reindexação.
5. **Tutoriais em Imagens PNG (`/tutoriais-unifei/`)**
   - **Onde aparece:** as 4 páginas de tutoriais (SIGAA desktop, SIGAA celular, e-mail institucional, matrícula veteranos) são **carrosséis de slides PNG** sem texto HTML.
   - **Estratégia:** Aplicar **OCR / modelo multimodal (Visão)** para converter cada sequência de slides em um passo a passo textual indexável, mantendo a URL da página do tutorial como referência.
6. **Aplicações Interativas e Formulários (não indexáveis como texto estático)**
   - **Onde aparece:** Simulador SISU, Simulador Vestibular, Google Forms, LimeSurvey (`formularios.unifei.edu.br`), SIGAA, Portal de Matrícula Digital.
   - **Estratégia:** Não tentar "ler" o sistema; indexar uma **descrição de intenção + URL direta** para que o chatbot saiba indicar a ferramenta certa (ex.: *"Você pode simular suas chances no Simulador SISU da UNIFEI neste link..."*).

---

## 4. Esquema de Metadados Sugerido (Vector Store)

Para suportar filtros híbridos (busca semântica + filtro por metadados), cada chunk indexado deve carregar:

```json
{
  "chunk_id": "string",
  "camada": "faq | norma | edital | curso | servico | tutorial | contato",
  "tipo_dado": "html_qa | html_pagina | pdf_edital | pdf_norma | tutorial_ocr | formulario",
  "publico_alvo": ["futuro_aluno", "ingressante", "veterano", "egresso"],
  "campus": ["itajuba", "itabira", "pouso_alegre", "ead", "semipresencial", "todos"],
  "tema": "matricula | sisu | vestibular | seriado | cotas | sigaa | estagio | diploma | ...",
  "ano_vigencia": 2027,
  "setor_responsavel": "COPS | CRA | CPAA | CCEAE | DEG | CAAI | CRAI | PRG",
  "titulo_fonte": "string",
  "url_fonte": "https://..."
}
```

---

## 5. Casos de Uso Futuros do Chatbot

1. **Tira-dúvidas com citação de fonte:** Responder sobre matrícula digital, documentos de renda/heteroidentificação ou regras da Norma de Graduação sempre exibindo o link oficial da página ou edital.
2. **Triagem e encaminhamento inteligente:** Quando a dúvida exigir ação humana (ex.: recurso indeferido, alteração de nota, matrícula de egresso), informar o e-mail/WhatsApp e horário exato do setor responsável (Itajubá vs. Itabira).
3. **Guia de primeiros passos (Onboarding de Ingressantes):** Fluxo guiado ligando *Matrícula Digital → E-mail Institucional → Cadastro no SIGAA → Acesso ao Wi-Fi EDUROAM / Biblioteca / RU*.
4. **Descoberta de cursos e formas de ingresso:** Ajudar futuros alunos a comparar cursos por campus/modalidade, verificar cursos em extinção e acessar o PPC no SIGAA ou os simuladores de nota.
