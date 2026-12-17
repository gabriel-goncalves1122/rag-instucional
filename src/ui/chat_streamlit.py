from collections.abc import Iterator
import json
import os
import httpx
import streamlit as st

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000/mcp")
STREAM_URL = MCP_SERVER_URL.removesuffix("/mcp") + "/chat/stream"

st.set_page_config(page_title="Assistente PRG / UNIFEI", page_icon="🎓", layout="centered")
st.title("🎓 Assistente Virtual PRG — UNIFEI")
st.caption("Tire dúvidas sobre ingresso, matrícula, SIGAA, normas, estágios e serviços da graduação.")

with st.sidebar:
    st.header("Filtros")
    contexto_sel = st.selectbox(
        "Filtrar por área (opcional)",
        options=["Todos", "faqs", "normas", "editais", "servicos", "tutoriais", "cursos_individuais"],
    )
    if st.button("Limpar conversa", use_container_width=True):
        st.session_state["mensagens"] = []
        st.rerun()

if "mensagens" not in st.session_state:
    st.session_state["mensagens"] = []


def _stream_resposta(
    pergunta: str,
    contexto: str | None,
    historico: list[dict[str, str]],
    fontes_saida: list[str],
) -> Iterator[str]:
    payload = {"pergunta": pergunta, "contexto": contexto, "historico": historico[-6:]}
    with httpx.Client(timeout=120.0) as cliente:
        with cliente.stream("POST", STREAM_URL, json=payload) as resp:
            resp.raise_for_status()
            for linha in resp.iter_lines():
                if not linha:
                    continue
                evento = json.loads(linha)
                if "token" in evento:
                    yield evento["token"]
                if evento.get("done"):
                    fontes_saida.extend(evento.get("fontes", []))


for msg in st.session_state["mensagens"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("fontes"):
            with st.expander("Fontes oficiais consultadas"):
                for url in msg["fontes"]:
                    st.markdown(f"- [{url}]({url})")

if pergunta := st.chat_input("Digite sua dúvida sobre a UNIFEI..."):
    st.session_state["mensagens"].append({"role": "user", "content": pergunta})
    with st.chat_message("user"):
        st.markdown(pergunta)

    historico_llm = [
        {"role": m["role"], "content": m["content"]}
        for m in st.session_state["mensagens"][:-1]
    ]
    ctx_param = None if contexto_sel == "Todos" else contexto_sel
    fontes: list[str] = []

    with st.chat_message("assistant"):
        try:
            with st.spinner("Consultando fontes oficiais..."):
                resposta = st.write_stream(_stream_resposta(pergunta, ctx_param, historico_llm, fontes))
        except Exception:
            st.error("Não foi possível consultar o assistente no momento. Tente novamente em instantes.")
            st.stop()
        if fontes:
            with st.expander("Fontes oficiais consultadas"):
                for url in fontes:
                    st.markdown(f"- [{url}]({url})")

    st.session_state["mensagens"].append({"role": "assistant", "content": resposta, "fontes": fontes})
