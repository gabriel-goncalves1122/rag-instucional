# Guia Geral: Como Projetos de Software Evoluem no Mundo Real

Este documento é um guia prático e reutilizável para conduzir **qualquer projeto de software ou portfólio** (web, dados, IA, automação, APIs) com o mesmo método usado por times de engenharia em empresas — evitando código desorganizado, perda de foco e projetos inacabados.

---

## 1. O Princípio Central: Crescimento por Fatias Verticais

O erro mais comum em projetos pessoais é trabalhar por **camadas horizontais** (passar 2 semanas só no banco de dados, depois 2 semanas só na API, depois tentar ligar tudo no front-end — e descobrir que nada se encaixa).

Em empresas, projetos evoluem por **fatias verticais (*Vertical Slices*)**: cada ciclo entrega uma funcionalidade completa de ponta a ponta, mesmo que simples, que já pode ser testada e demonstrada.

```text
Errado (Horizontal):  [Todo o Banco] -> [Toda a API] -> [Todo o Front] -> (Só funciona no final)
Certo  (Vertical):    [Fatia 1: Ponta a Ponta mínimo] -> [Fatia 2] -> [Fatia 3] -> (Funciona desde o dia 1)
```

---

## 2. As 5 Etapas de Qualquer Projeto Real

### Etapa 1 — Discovery e Escopo (Antes do Código)
Objetivo: entender **o problema**, **quem usa** e **o que NÃO será feito agora**.

- **Entregáveis:**
  - `README.md` com problema, público-alvo e objetivo em 1 parágrafo.
  - Lista de requisitos do **MVP (Mínimo Produto Viável)** vs. **Backlog Futuro**.
  - Mapeamento de riscos e dependências externas (APIs, dados, custos, autenticação).

### Etapa 2 — Prototipagem (Validar Barato Antes de Construir)
Prototipar não é fazer o sistema final com código ruim — é **reduzir incertezas gastando o mínimo de tempo**. Existem 3 tipos de protótipo usados em empresas:

1. **Protótipo de Risco Técnico / PoC (*Proof of Concept*)**
   - **Quando usar:** quando você não tem certeza se uma tecnologia ou integração funciona (ex.: *"Consigo extrair texto desse PDF?"*, *"Essa API gratuita tem limite de requisições?"*).
   - **Como fazer:** script isolado e descartável (ex.: em `notebooks/` ou `scratch/`). Se funcionou, você descarta o rascunho e implementa limpo no projeto.
2. **Protótipo Visual / Fluxo (Wireframe)**
   - **Quando usar:** em projetos com interface ou fluxo conversacional.
   - **Como fazer:** desenho simples no papel, Excalidraw ou Figma mostrando as telas e o caminho do usuário (entrada → processamento → saída). Evita refazer interface inteira depois.
3. **Walking Skeleton (Esqueleto Funcional)**
   - **Quando usar:** transição do protótipo para o código real do projeto.
   - **Como fazer:** construir a menor versão integrada possível atravessando todas as camadas (ex.: um endpoint que recebe texto, consulta 1 dado fixo/simples e devolve resposta; ou uma CLI que lê 1 arquivo e imprime o resultado).

### Etapa 3 — Construção do MVP (Primeira Entrega de Valor)
Objetivo: colocar o núcleo do sistema funcionando com qualidade mínima de produção (código limpo, testes básicos e documentação de uso).

- **Regra de ouro:** congele o escopo. Se surgir uma ideia nova durante o MVP, anote no Backlog Futuro em vez de implementar na hora (*evitar Scope Creep*).

### Etapa 4 — Evolução Incremental (Novas Fatias)
Com o MVP estável e testado, o projeto cresce adicionando uma capacidade por vez:
- Novas fontes de dados / novas rotas / novas regras de negócio.
- Melhorias de performance, cache ou interface visual.
- Cada nova fatia passa pelo ciclo: **Planejar → Implementar → Testar → Documentar**.

### Etapa 5 — Estabilização, Observabilidade e Entrega
- Testes automatizados rodando em CI (ex.: GitHub Actions).
- Logs estruturados e tratamento de erros claros.
- `README.md` final com arquitetura, decisões técnicas, como rodar localmente e demonstração (prints/GIF).

---

## 3. Como Montar um Cronograma Realista

Em empresas, cronogramas não são datas chutadas no calendário: são **Marcos (*Milestones*)** divididos em **Ciclos curtos (*Sprints* de 1 a 2 semanas)**.

### Regras para um bom cronograma de portfólio
- **Estime em blocos de foco**, não em dias corridos (ex.: se você estuda/trabalha, considere de 6h a 10h reais por semana).
- **Cada semana termina com algo demonstrável** (um documento aprovado, um script rodando, uma tela funcionando).
- **Inclua margem de 20%** para imprevistos (bugs, ambiente, bibliotecas).

### Modelo de Cronograma Padrão (Projeto de 6 Semanas)

| Fase / Ciclo | Foco Principal | Entregáveis Concretos | Critério de Pronto (*Definition of Done*) |
| :--- | :--- | :--- | :--- |
| **Semana 1**<br>*Discovery & Prototipagem* | Entender problema, mapear dados/APIs e validar riscos técnicos | `README.md`, `docs/arquitetura.md`, PoCs descartáveis, wireframe de fluxo | Escopo do MVP fechado; principais riscos técnicos validados; backlog priorizado |
| **Semana 2**<br>*Walking Skeleton* | Subir estrutura do repositório, ambiente e fluxo mínimo ponta a ponta | Estrutura de pastas, gerenciamento de dependências (`uv`/Poetry/npm), pipeline mínimo rodando no terminal | Um comando executa o fluxo completo com 1 caso de exemplo sem erros |
| **Semana 3**<br>*MVP — Núcleo* | Implementar regras principais com dados reais e cobertura inicial de testes | Módulo core completo, testes unitários principais, tratamento básico de erros | Funcionalidades essenciais do MVP funcionando e testes passando |
| **Semana 4**<br>*Qualidade & Avaliação* | Medir se o sistema entrega o resultado esperado e corrigir gargalos | Suite de testes/avaliação (ex.: casos de borda ou *golden dataset*), refatoração | Métrica ou critérios de aceitação atingidos; código organizado e sem duplicação |
| **Semana 5**<br>*Interface & Integração* | Expor o núcleo via API ou interface amigável ao usuário final | API (ex.: FastAPI) e/ou UI (web/CLI avançada), variáveis de ambiente (`.env.example`) | Usuário consegue usar o sistema sem mexer no código |
| **Semana 6**<br>*Polimento & Portfólio* | Empacotamento, documentação final, CI e publicação | CI (GitHub Actions), Docker (se aplicável), `README.md` com diagrama e demo | Qualquer pessoa consegue clonar, instalar e rodar seguindo o README |

---

## 4. Padrões de Organização que Empresas Usam (e Valorizam no GitHub)

1. **Estrutura de Diretórios por Responsabilidade**
   Separe documentação, código de produção, testes e experimentos:
   ```text
   projeto/
   ├── docs/               # Arquitetura, cronograma, ADRs
   ├── notebooks/          # PoCs e explorações (não vai para produção)
   ├── src/                # Código principal modularizado por domínio
   ├── tests/              # Testes automatizados (unitários e integração)
   ├── .env.example        # Modelo de variáveis de ambiente (nunca suba .env real!)
   ├── pyproject.toml      # Dependências travadas e reproduzíveis
   └── README.md           # Porta de entrada do projeto
   ```

2. **Gestão Simples de Tarefas (Kanban / Issues)**
   - Use o **GitHub Projects / Issues** com 3 colunas: `A Fazer`, `Em Progresso` (máximo 1 ou 2 itens!) e `Concluído`.
   - Quebre tarefas grandes em subtarefas de **2 a 4 horas**. Tarefa grande demais trava o progresso.

3. **Histórico de Git Limpo (Commits Semânticos)**
   Use prefixos padrão para contar a evolução do projeto:
   - `docs:` criação ou atualização de documentação
   - `feat:` nova funcionalidade
   - `fix:` correção de bug
   - `refactor:` melhoria interna sem mudar comportamento
   - `test:` adição ou ajuste de testes
   - `chore:` configuração de ambiente, dependências, CI

4. **ADRs (*Architecture Decision Records*)**
   Sempre que fizer uma escolha técnica importante (banco, framework, estratégia de cache, modelo), registre em poucas linhas:
   - **Contexto:** qual era o problema?
   - **Decisão:** o que foi escolhido?
   - **Alternativas descartadas e por quê:** o que ficou de fora?
   - **Consequências:** o que ganhamos e o que aceitamos como limitação?

---

## 5. Checklist Rápido Antes de Iniciar Qualquer Projeto

- [ ] Sei explicar o problema e quem é o usuário em 3 frases?
- [ ] Defini o que é **MVP** e o que fica para **depois**?
- [ ] Validei a parte mais arriscada com um protótipo rápido antes de construir o resto?
- [ ] Tenho um cronograma com entregáveis semanais claros?
- [ ] Separei uma pasta para experimentos (`notebooks/` ou `scratch/`) longe do código principal (`src/`)?
- [ ] O projeto já roda com 1 comando documentado no `README.md`?
