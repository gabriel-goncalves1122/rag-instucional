# 02 — Inventário Completo por Tipo de Dado (`prg.unifei.edu.br`)

Este documento cataloga todo o acervo levantado em `https://prg.unifei.edu.br/`, agrupado por **tipo de dado**, com os links exatos das fontes, o contexto de cada conjunto e como ele deve ser usado no chatbot RAG.

---

## Tipo 1: Perguntas Frequentes (FAQs em Acordeão HTML)

São **126 pares de Pergunta e Resposta** já estruturados em acordeões HTML. É a fonte de maior retorno imediato para o MVP do RAG.

| Subtema | Qtd. | Contexto | URL da Fonte |
| :--- | :---: | :--- | :--- |
| **Informações para Ingressantes** | 10 | Trote, moradia estudantil, imóveis, bolsas, RU, Calendário Didático, SIGAA, biblioteca, e-mail, Wi-Fi EDUROAM | [`/faq_ingressantes/`](https://prg.unifei.edu.br/faq_ingressantes/) |
| **Documentos para Matrícula** | 14 | Matrícula digital (`ps-vagasiniciais.unifei.edu.br`), lista de documentos, ENCCEJA, título/reservista, Atestado de Matrícula | [`/faq-documentacao-para-matricula/`](https://prg.unifei.edu.br/faq-documentacao-para-matricula/) |
| **SISU UNIFEI** | 21 | Funcionamento do SISU/ENEM, cotas, bolsistas/filantrópicas, troca de curso, dispensa de disciplinas, Lista de Espera | [`/faq-sisu/`](https://prg.unifei.edu.br/faq-sisu/) |
| **Opções de Ingresso** | 6 | Cursinhos sociais (`familiacats.com.br`, `cursocaai.com.br`), gratuidade, moradia, RU, bolsas | [`/cops/faq-opcoes-de-ingresso/`](https://prg.unifei.edu.br/cops/faq-opcoes-de-ingresso/) |
| **Perguntas Frequentes (CRA)** | 13 | Matrícula inicial e em disciplinas, trancamento/suspensão, desligamento, colação de grau, diploma, histórico, revalidação | [`/cra/perguntas-frequentes-cra/`](https://prg.unifei.edu.br/cra/perguntas-frequentes-cra/) |
| **Análise de Autodeclarados (Heteroidentificação)** | 13 | Critérios fenotípicos, comissão, convocação, indeferimento, recursos, indígena/quilombola | [`/faq_heteroidentificacao/`](https://prg.unifei.edu.br/faq_heteroidentificacao/) |
| **Análise de Deficiência (PcD)** | 11 | Cotas `LB_PCD` e `LI_PCD`, deficiências aceitas, entrevista da comissão, laudo, recursos | [`/faq_pessoas_com_deficiencia/`](https://prg.unifei.edu.br/faq_pessoas_com_deficiencia/) |
| **Análise de Renda** | 19 | Cálculo da renda bruta, renda informal, extratos, CTPS, não declarantes de IR, modelos, recursos | [`/faq_comprovacao_renda/`](https://prg.unifei.edu.br/faq_comprovacao_renda/) |
| **FAQ Vestibular 2027** | 19 | Inscrições, isenção/CadÚnico, treineiros, portadores de diploma, simultaneidade com SISU, prova, bolsas | [`/cops/vestibular-2027/`](https://prg.unifei.edu.br/cops/vestibular-2027/) |

- **Índice geral de FAQs:** [`https://prg.unifei.edu.br/faq-geral/`](https://prg.unifei.edu.br/faq-geral/)
- **Uso futuro no RAG:** Cada acordeão vira 1 chunk atômico (`Pergunta + Resposta`), com alta prioridade na recuperação para perguntas diretas de candidatos e ingressantes.

---

## Tipo 2: Normas, Resoluções e Documentos Oficiais (`/documentos/`)

A página [`https://prg.unifei.edu.br/documentos/`](https://prg.unifei.edu.br/documentos/) reúne **7 documentos normativos centrais** (sem categorias ou paginação na página), todos apontando para repositórios externos:

| Documento | Referência / Descrição | Plataforma / Tipo | URL da Fonte |
| :--- | :--- | :--- | :--- |
| **Norma de Graduação** | Alterada pela Resolução Nº 10/2026 - CEPEAd | `atosnormativos.unifei.edu.br` (HTML) | [`Resolução CEPEAd nº 17/2025`](https://atosnormativos.unifei.edu.br/sem-categoria/resolucao-cepead-no-17-de-29-de-dezembro-de-2025/) |
| **Norma Disciplinar do Corpo Discente** | Alterada em 19/02/2020 | `owncloud.unifei.edu.br` | [`OwnCloud (RBO6Ji0xALAnpMQ)`](https://owncloud.unifei.edu.br/index.php/s/RBO6Ji0xALAnpMQ) |
| **Norma de Heteroidentificação da Unifei** | Criada pela Resolução Nº 09/2025 - CEPEAd | `owncloud.unifei.edu.br` | [`OwnCloud (sHC72WSjBa1zk1u)`](https://owncloud.unifei.edu.br/index.php/s/sHC72WSjBa1zk1u) |
| **Norma dos Processos Seletivos** | Criada pela Resolução Nº 4/2025 - CEPEAd | `owncloud.unifei.edu.br` | [`OwnCloud (s2dE1ewR00TdkHN)`](https://owncloud.unifei.edu.br/index.php/s/s2dE1ewR00TdkHN) |
| **Norma de Regulamentação de Monitoria** | Alterada em 22/07/2020 | `owncloud.unifei.edu.br` | [`OwnCloud (sd07zTWMm7f8xED)`](https://owncloud.unifei.edu.br/index.php/s/sd07zTWMm7f8xED) |
| **Termo de Compromisso de Monitoria** | *(sem descrição na página)* | `docs.google.com` (Google Docs) | [`Google Docs`](https://docs.google.com/document/d/1B_k8ejGARryJQ0gKlE95MUOPKasF2kTX/edit) |
| **Norma para Curricularização da Extensão** | *(sem descrição na página)* | `atosnormativos.unifei.edu.br` (HTML) | [`Resolução CEPEAd nº 66/2020`](https://atosnormativos.unifei.edu.br/todas/resolucao-cepead-no-66-2020-de-16-de-junho-de-2020/) |

- **Outras normas encontradas fora de `/documentos/`:**
  - Instrução Normativa de Regime de Exercícios Domiciliares (Google Drive): [`drive.google.com`](https://drive.google.com/file/d/1LaKYqK2kaaxEBl1vB-HBRBdQcpChjE6W/view)
  - Instruções Normativas e Modelos de Estágio (Bacharelado/Licenciatura) e Relatórios Anuais em [`/cceae/estagios/`](https://prg.unifei.edu.br/cceae/estagios/) (hospedados no `drive.unifei.edu.br`).
  - Política de Acompanhamento do Egresso e Relatório de Pesquisa em [`/cceae/servicos-aos-ex-alunos/`](https://prg.unifei.edu.br/cceae/servicos-aos-ex-alunos/) (`drive.unifei.edu.br`).
- **Uso futuro no RAG:** Base de autoridade máxima para validar regras acadêmicas (trancamento, desligamento, regime excepcional, cotas, monitoria, extensão). Deve ser segmentada por artigos/capítulos.

---

## Tipo 3: Processos Seletivos, Editais, Notas de Corte e Simuladores (`/cops/`)

Dados altamente sazonais voltados a futuros alunos. A maioria dos editais e resultados fica hospedada em `drive.unifei.edu.br` ou `owncloud.unifei.edu.br`.

| Recurso | Contexto e Conteúdo | URL da Fonte |
| :--- | :--- | :--- |
| **Portal COPS** | Visão geral dos processos seletivos e formulário de aviso de abertura de inscrições | [`/cops/`](https://prg.unifei.edu.br/cops/) |
| **SISU 2027** | Edital SISU nº 86/2026, Portarias MEC nº 796/2026, 772/2026, 21/2012 e 18/2012 (`drive.unifei.edu.br`), Canal WhatsApp COPS | [`/cops/sisu-2027/`](https://prg.unifei.edu.br/cops/sisu-2027/) |
| **Vestibular 2027** | Edital nº 47/2026 (original e retificado), Conteúdo Programático, Caderno de Prova, Gabaritos Preliminar/Final, locais de prova, isenção e 19 FAQs | [`/cops/vestibular-2027/`](https://prg.unifei.edu.br/cops/vestibular-2027/) |
| **Seriado UNIFEI** | Explicação das 3 etapas (1ª e 2ª com 40 questões; 3ª conforme edital), comunicados, gabaritos e provas | [`/cops/seriado/`](https://prg.unifei.edu.br/cops/seriado/) |
| **Seriado Triênio 2025–2027** | 2ª Etapa/2026 (Edital nº 49/2026) e 1ª Etapa/2025 (Edital nº 53/2025) | [`/cops/seriado/trienio-2025-2027/etapas/`](https://prg.unifei.edu.br/cops/seriado/trienio-2025-2027/etapas/) |
| **Seriado Triênio 2026–2028** | 1ª Etapa/2026 (Edital nº 50/2026), Conteúdo Programático, locais e isenções | [`/cops/seriado/trienio-2026-2028/etapas/`](https://prg.unifei.edu.br/cops/seriado/trienio-2026-2028/etapas/) |
| **Transferência 2027.1** | Transferência Interna/Externa e Portador de Diploma (Edital nº 54/2026 e resultados) | [`/cops/transferencia-2027-1/`](https://prg.unifei.edu.br/cops/transferencia-2027-1/) |
| **Candidato/Vaga e Nota de Corte** | Arquivos de 2026 (`drive.unifei.edu.br`), 2025, 2024 e 2023 (`owncloud.unifei.edu.br`) + histórico | [`/cops/candidato-vaga-nota-de-corte/`](https://prg.unifei.edu.br/cops/candidato-vaga-nota-de-corte/) |
| **Simulador SISU** | Aplicação interativa na página para calcular média ponderada do ENEM e comparar com notas de corte | [`/cops/sisu/simulador-sisu-unifei/`](https://prg.unifei.edu.br/cops/sisu/simulador-sisu-unifei/) |
| **Simulador Vestibular** | Aplicação interativa na página para comparar notas das provas do Vestibular com notas de corte | [`/cops/vestibular/simulador-vestibular-unifei/`](https://prg.unifei.edu.br/cops/vestibular/simulador-vestibular-unifei/) |

- **Uso futuro no RAG:** Indexar editais vigentes com metadado obrigatório de `ano` e `processo`. Para os simuladores, indexar a descrição + link direto para orientar o candidato a simular sua nota.

---

## Tipo 4: Catálogo de Cursos e Projetos Pedagógicos (`/cursos/`)

São **50 cursos de graduação** distribuídos em 5 páginas de listagem por campus/modalidade. Cada curso possui página própria (`/cursos/<slug>/`) contendo: formas de ingresso, unidade acadêmica, coordenação, ato de criação, duração, turno, e-mail, link para e-MEC e **link direto para o PPC no SIGAA**.

- **Páginas índice:**
  - Itajubá (29 cursos): [`/cursos/cursos-itajuba/`](https://prg.unifei.edu.br/cursos/cursos-itajuba/)
  - Itabira (14 cursos): [`/cursos/cursos-itabira/`](https://prg.unifei.edu.br/cursos/cursos-itabira/)
  - Pouso Alegre (3 cursos): [`/cursos/cursos-pouso-alegre/`](https://prg.unifei.edu.br/cursos/cursos-pouso-alegre/)
  - EaD (3 cursos): [`/cursos/cursos-distancia/`](https://prg.unifei.edu.br/cursos/cursos-distancia/)
  - Semipresencial (1 curso): [`/cursos/cursos-semipresencial/`](https://prg.unifei.edu.br/cursos/cursos-semipresencial/)
- **Detalhamento completo:** ver [03-mapeamento-cursos-e-contatos.md](03-mapeamento-cursos-e-contatos.md).
- **Uso futuro no RAG:** Responder dúvidas como *"Quais engenharias existem em Itabira?"*, *"Tem curso de IA em Pouso Alegre?"*, *"Onde vejo a grade/PPC de Ciência da Computação?"* e alertar sobre cursos em extinção.

---

## Tipo 5: Serviços Acadêmicos, Solicitações, Requerimentos e Calendários

Conjunto de páginas operacionais (HTML) que explicam procedimentos da vida acadêmica e apontam para **formulários (Google Forms / LimeSurvey / Google Docs / OwnCloud)** e **sistemas externos (SIGAA / Calendários)**:

| Serviço / Página | Contexto e Destinos Externos | URL da Fonte |
| :--- | :--- | :--- |
| **Serviços aos Discentes** | Hub com 9 cards (Transferência, Trancamento, RU, Diploma, PET, Colação, Requerimentos, Documentos, Regime Excepcional) | [`/servicos-aos-discentes/`](https://prg.unifei.edu.br/servicos-aos-discentes/) |
| **Requerimentos** | 12 formulários/modelos: Aproveitamento de Estudos (3 Google Docs), Matrícula TFG/Estágio/Mobilidade (OwnCloud `/download`), BOU, Reposição, Solicitação Diversa, Reserva de Sala (Forms/OwnCloud), Alteração de nota/frequência | [`/requerimentos/`](https://prg.unifei.edu.br/requerimentos/) |
| **Ajuste de Matrícula** | Orientações, prazos (ex.: 2026.2), Google Forms, acompanhamento de pedido, link para SIGAA e e-mail institucional | [`/cpaa/ajuste-de-matricula/`](https://prg.unifei.edu.br/cpaa/ajuste-de-matricula/) |
| **Trancamento (Suspensão)** | Elegibilidade (ATIVO/FORMANDO), limite de 4 semestres, links para Norma de Graduação, Calendário 2026 (Drive) e Google Forms | [`/cra/suspensao-do-programa-de-graduacao/`](https://prg.unifei.edu.br/cra/suspensao-do-programa-de-graduacao/) |
| **Desligamento** | Cancelamento definitivo de vínculo (por Edital ou a pedido) | [`/desligamento/`](https://prg.unifei.edu.br/desligamento/) |
| **Colação de Grau** | Hub para Colação Oficial e Extraordinária (Itajubá) | [`/cra/colacao/`](https://prg.unifei.edu.br/cra/colacao/) |
| **Diplomas** | Hub para 1ª via (atual e até 2017), 2ª via, revalidação de diploma estrangeiro e registro de IES | [`/cra/diplomas/`](https://prg.unifei.edu.br/cra/diplomas/) |
| **Solicitação de Documentos (Itajubá)** | Histórico/Declarações via SIGAA (alunos ativos) ou e-mail/presencial (egressos) | [`/cra/solicitacao-de-documentos-itajuba/`](https://prg.unifei.edu.br/cra/solicitacao-de-documentos-itajuba/) |
| **Regime de Exercícios Domiciliares** | Arts. 86 e 87 da Res. CEPEAD 17/2025, Formulário RTE (LimeSurvey `formularios.unifei.edu.br`) e Instrução Normativa | [`/regime-de-exercicios-domiciliares/`](https://prg.unifei.edu.br/regime-de-exercicios-domiciliares/) |
| **Estágios (Itajubá)** | Passo a passo (5 etapas, assinatura Gov.br), modelos de TCE/Aditivo/Rescisão e Instruções Normativas (`drive.unifei.edu.br`) | [`/cceae/estagios/`](https://prg.unifei.edu.br/cceae/estagios/) |
| **Serviços aos Ex-Alunos (Egressos)** | Política de Egressos, relatórios e formulário de atualização cadastral | [`/cceae/servicos-aos-ex-alunos/`](https://prg.unifei.edu.br/cceae/servicos-aos-ex-alunos/) |
| **Projetos PRG** | Projetos de Ensino, Apoio às Ciências Básicas, Projeto Semestral, PIBID e Desenvolvimento de Ferramentas | [`/projetos-prg/`](https://prg.unifei.edu.br/projetos-prg/) |
| **Seguro Estudantil** | Seguro de vida gratuito para discentes (morte acidental, invalidez, despesas médico-hospitalares/odontológicas) | [`/seguro/`](https://prg.unifei.edu.br/seguro/) |
| **Softwares Institucionais** | Passo a passo para ativação gratuita do **Mathematica** com e-mail `@unifei.edu.br` | [`/softwares-institucionais/`](https://prg.unifei.edu.br/softwares-institucionais/) |
| **Calendários (Didático e Administrativo)** | Links no rodapé/home para 2026 e 2027 (hospedados fora da PRG, em `unifei.edu.br`) | [`unifei.edu.br/institucional/calendarios/`](https://unifei.edu.br/institucional/calendarios/) |

- **Uso futuro no RAG:** Responder "como faço para..." entregando o passo a passo resumido + link direto para o formulário ou sistema (SIGAA, LimeSurvey, Google Forms).

---

## Tipo 6: Tutoriais Ilustrados em Imagens (`/tutoriais-unifei/`)

**Atenção técnica:** Todas as 4 páginas de tutoriais são compostas por **carrosséis/galerias de imagens PNG** (sem texto passo a passo em HTML). Para que o chatbot responda sobre o conteúdo interno das telas, será necessário **OCR ou extração via modelo de Visão**.

| Tutorial | Formato Observado | URL da Fonte |
| :--- | :--- | :--- |
| **Como se Matricular nas Disciplinas (Veteranos)** | 24 slides PNG em carrossel + link para SIGAA | [`/tutoriais-unifei/matricula-veteranos/`](https://prg.unifei.edu.br/tutoriais-unifei/matricula-veteranos/) |
| **Acesso ao E-mail Institucional** | 8 slides PNG em carrossel | [`/tutoriais-unifei/acesso-ao-email-institucional/`](https://prg.unifei.edu.br/tutoriais-unifei/acesso-ao-email-institucional/) |
| **INGRESSANTE: Cadastro no SIGAA (Computador)** | 5 slides PNG em carrossel | [`/tutoriais-unifei/cadastro-no-sigaa/`](https://prg.unifei.edu.br/tutoriais-unifei/cadastro-no-sigaa/) |
| **Cadastro no SIGAA pelo Celular** | 7 slides PNG em carrossel + link SIGAA Mobile | [`/tutoriais-unifei/cadastro-no-sigaa-pelo-celular/`](https://prg.unifei.edu.br/tutoriais-unifei/cadastro-no-sigaa-pelo-celular/) |

- **Índice:** [`https://prg.unifei.edu.br/tutoriais-unifei/`](https://prg.unifei.edu.br/tutoriais-unifei/)
- **Uso futuro no RAG:** Crucial para o onboarding de ingressantes (primeiro acesso ao SIGAA e e-mail `@unifei.edu.br`).

---

## Tipo 7: Estrutura Institucional e Contatos

Páginas HTML que descrevem as competências de cada diretoria e coordenação da PRG em Itajubá e Itabira, incluindo e-mails, telefones, WhatsApp e horários de atendimento:

- **PRG Geral / Quem Somos:** [`/quem_somos/`](https://prg.unifei.edu.br/quem_somos/) *(Nota técnica: na página `/quem_somos/`, o link para a CPAA aponta incorretamente para `/cca/` em vez de `/cpaa/`).*
- **DGQE (Gestão e Qualidade de Ensino):** [`/dgqe/`](https://prg.unifei.edu.br/dgqe/) → [`/cpaa/`](https://prg.unifei.edu.br/cpaa/) e [`/cra/`](https://prg.unifei.edu.br/cra/)
- **DPAP (Prospecção Acadêmica e Profissional):** [`/dpap/`](https://prg.unifei.edu.br/dpap/) → [`/cceae/`](https://prg.unifei.edu.br/cceae/) e [`/cops/`](https://prg.unifei.edu.br/cops/)
- **DEG (Ensino de Graduação – Campus Itabira):** [`/deg/`](https://prg.unifei.edu.br/deg/) → [`/deg/caai/`](https://prg.unifei.edu.br/deg/caai/) e [`/deg/crai/`](https://prg.unifei.edu.br/deg/crai/)
- **Uso futuro no RAG:** Roteamento de atendimento humano (saber diferenciar se o aluno deve procurar a CRA/CPAA em Itajubá ou a CRAI/CAAI em Itabira).
