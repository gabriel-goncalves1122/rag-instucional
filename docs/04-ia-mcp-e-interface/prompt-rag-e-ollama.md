# Prompt RAG e Cliente Ollama (`src/ia/prompt_rag.py` e `cliente_ollama.py`)

---

## 1. Engenharia de Prompt (`src/ia/prompt_rag.py`)

A função `montar_mensagens_rag(pergunta, trechos, historico)` constrói a lista de mensagens no formato `/api/chat` do Ollama:

1. **System Prompt rígido anti-alucinação:**
   - Restringe a resposta exclusivamente aos trechos recuperados.
   - Exige citação das URLs oficiais presentes nos metadados dos trechos.
   - Instrui o modelo a declarar explicitamente quando a informação não constar na base recuperada, evitando invenção de prazos, notas ou regras.
2. **Histórico de conversa filtrado:** preserva turnos recentes mantendo coerência contextual (ex.: anáforas como *"e em Itabira?"*).
3. **Bloco de contexto numerado:** cada trecho inclui `titulo`, `secao`, `contexto`, `campus`, `url_fonte` e `texto`.

---

## 2. Cliente Ollama (`src/ia/cliente_ollama.py`)

- **`gerar_resposta_ollama(...)`:** chamada síncrona ao endpoint `/api/chat` do Ollama (`OLLAMA_BASE_URL`, `OLLAMA_MODEL`), com timeout explícito e tratamento de erro.
- **`gerar_resposta_ollama_stream(...)`:** gerador (*streaming*) que emite tokens incrementais para a rota `/chat/stream` e para a interface Streamlit.
