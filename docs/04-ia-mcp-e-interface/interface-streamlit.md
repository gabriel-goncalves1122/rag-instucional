# Interface Web Streamlit (`src/ui/chat_streamlit.py`)

A interface de usuário é construída em **Streamlit** (`src/ui/chat_streamlit.py`) e consome o servidor **FastMCP** via HTTP/SSE (`/chat/stream`) ou chamada direta ao pipeline de resposta, exibindo:

- Histórico de mensagens da sessão (`st.session_state`).
- Resposta em tempo real (*streaming* de tokens).
- Fontes oficiais (`url_fonte`) e trechos recuperados para transparência e auditoria pelo aluno ou servidor da PRG.

## Como Executar Localmente

```bash
# 1. Subir o servidor MCP (em um terminal)
uv run python -m ia.mcp_servidor

# 2. Subir a interface Streamlit (em outro terminal)
uv run streamlit run src/ui/chat_streamlit.py
```
