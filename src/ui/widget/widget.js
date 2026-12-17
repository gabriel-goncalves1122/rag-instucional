(() => {
  const scriptAtual = document.currentScript;
  const origemScript = scriptAtual?.src ? new URL(scriptAtual.src).origin : window.location.origin;

  const SUGESTOES_INICIAIS = [
    "Como funciona o Seriado?",
    "Qual a nota de corte de Ciência da Computação em Itajubá?",
    "Como funciona o Restaurante Universitário?",
    "Como faço cadastro no SIGAA?",
  ];

  function escaparHtml(texto) {
    return texto
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function renderizarMarkdownSeguro(texto) {
    const escapado = escaparHtml(texto || "");
    const comLinks = escapado.replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>',
    );
    const comNegrito = comLinks.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    const linhas = comNegrito.split("\n");
    let html = "";
    let emLista = false;

    for (const linha of linhas) {
      const mHeading = linha.match(/^\s*#{1,4}\s+(.+)$/);
      const mLista = linha.match(/^\s*[-*]\s+(.+)$/);
      if (mHeading) {
        if (emLista) {
          html += "</ul>";
          emLista = false;
        }
        html += `<h4>${mHeading[1]}</h4>`;
      } else if (mLista) {
        if (!emLista) {
          html += "<ul>";
          emLista = true;
        }
        html += `<li>${mLista[1]}</li>`;
      } else {
        if (emLista) {
          html += "</ul>";
          emLista = false;
        }
        if (linha.trim()) {
          html += `<p>${linha}</p>`;
        }
      }
    }
    if (emLista) {
      html += "</ul>";
    }
    return html || "<p></p>";
  }

  class PrgChatWidget extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.aberto = false;
      this.carregando = false;
      this.mensagens = [];
      this.apiBase = this.getAttribute("api-url") || scriptAtual?.getAttribute("data-api-url") || origemScript;
    }

    connectedCallback() {
      this._render();
    }

    _toggle() {
      this.aberto = !this.aberto;
      const painel = this.shadowRoot.querySelector(".painel");
      const launcher = this.shadowRoot.querySelector(".launcher");
      painel.classList.toggle("aberto", this.aberto);
      launcher.setAttribute("aria-expanded", String(this.aberto));
      if (this.aberto) {
        setTimeout(() => this.shadowRoot.querySelector(".campo")?.focus(), 80);
      }
    }

    _limpar() {
      if (this.carregando) return;
      this.mensagens = [];
      this._atualizarMensagens();
    }

    async _enviar(textoOpcional) {
      if (this.carregando) return;
      const campo = this.shadowRoot.querySelector(".campo");
      const pergunta = (textoOpcional ?? campo.value).trim();
      if (!pergunta) return;
      if (!textoOpcional) campo.value = "";

      const historico = this.mensagens.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      this.mensagens.push({ role: "user", content: pergunta, fontes: [] });
      const msgBot = { role: "assistant", content: "", fontes: [], carregando: true };
      this.mensagens.push(msgBot);

      this.carregando = true;
      this._atualizarEstadoBotao();
      this._atualizarMensagens();

      try {
        const resp = await fetch(`${this.apiBase.replace(/\/$/, "")}/chat/stream`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pergunta, historico }),
        });

        if (!resp.ok) {
          let detalhe = "Não foi possível consultar o assistente no momento.";
          try {
            const errJson = await resp.json();
            if (errJson?.erro) detalhe = errJson.erro;
          } catch {}
          msgBot.content = detalhe;
          msgBot.carregando = false;
          this._atualizarMensagens();
          return;
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder("utf-8");
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const linhas = buffer.split("\n");
          buffer = linhas.pop() || "";

          for (const linha of linhas) {
            if (!linha.trim()) continue;
            const evento = JSON.parse(linha);
            if (evento.token) {
              msgBot.carregando = false;
              msgBot.content += evento.token;
              this._atualizarUltimaBolha(msgBot);
            }
            if (evento.done) {
              msgBot.carregando = false;
              msgBot.fontes = Array.isArray(evento.fontes) ? evento.fontes : [];
              this._atualizarMensagens();
            }
            if (evento.erro) {
              msgBot.carregando = false;
              msgBot.content = evento.erro;
              this._atualizarMensagens();
            }
          }
        }
      } catch {
        msgBot.carregando = false;
        msgBot.content = "Falha de conexão com o assistente da PRG. Tente novamente em instantes.";
        this._atualizarMensagens();
      } finally {
        if (msgBot.carregando) {
          msgBot.carregando = false;
          if (!msgBot.content) {
            msgBot.content = "Não foi possível concluir a resposta. Tente novamente.";
          }
          this._atualizarMensagens();
        }
        this.carregando = false;
        this._atualizarEstadoBotao();
      }
    }

    _atualizarEstadoBotao() {
      const btn = this.shadowRoot.querySelector(".enviar");
      const campo = this.shadowRoot.querySelector(".campo");
      if (btn) btn.disabled = this.carregando;
      if (campo) campo.disabled = this.carregando;
    }

    _atualizarUltimaBolha(msgBot) {
      const lista = this.shadowRoot.querySelector(".mensagens");
      const ultima = lista?.querySelector(".msg.assistant:last-child .bolha");
      if (ultima) {
        ultima.innerHTML = renderizarMarkdownSeguro(msgBot.content);
        lista.scrollTop = lista.scrollHeight;
      }
    }

    _atualizarMensagens() {
      const lista = this.shadowRoot.querySelector(".mensagens");
      if (!lista) return;

      if (!this.mensagens.length) {
        lista.innerHTML = `
          <div class="boas-vindas">
            <p><strong>Olá! Sou o Assistente Virtual da PRG/UNIFEI.</strong></p>
            <p>Tire dúvidas sobre ingresso (SISU, Vestibular, Seriado), matrícula, SIGAA, normas, estágios e serviços.</p>
            <div class="chips">
              ${SUGESTOES_INICIAIS.map((s) => `<button type="button" class="chip" data-q="${escaparHtml(s)}">${escaparHtml(s)}</button>`).join("")}
            </div>
          </div>`;
        lista.querySelectorAll(".chip").forEach((el) => {
          el.addEventListener("click", () => this._enviar(el.getAttribute("data-q")));
        });
        return;
      }

      lista.innerHTML = this.mensagens
        .map((m) => {
          const corpo = m.carregando
            ? '<span class="digitando">Consultando fontes oficiais...</span>'
            : renderizarMarkdownSeguro(m.content);
          const fontesHtml =
            m.fontes && m.fontes.length
              ? `<details class="fontes"><summary>Fontes oficiais (${m.fontes.length})</summary><ul>${m.fontes
                  .map((u) => `<li><a href="${escaparHtml(u)}" target="_blank" rel="noopener noreferrer">${escaparHtml(u)}</a></li>`)
                  .join("")}</ul></details>`
              : "";
          return `<div class="msg ${m.role}"><div class="bolha">${corpo}</div>${fontesHtml}</div>`;
        })
        .join("");

      lista.scrollTop = lista.scrollHeight;
    }

    _render() {
      this.shadowRoot.innerHTML = `
        <style>
          :host {
            --azul: #003B71;
            --azul-claro: #0056A6;
            --dourado: #D4AF37;
            --fundo: #F4F7FB;
            --borda: #DCE3EE;
            font-family: "Segoe UI", system-ui, -apple-system, Roboto, sans-serif;
            position: fixed;
            bottom: 20px;
            right: 20px;
            z-index: 2147483000;
          }
          * { box-sizing: border-box; }
          .launcher {
            display: flex;
            align-items: center;
            gap: 8px;
            background: linear-gradient(135deg, var(--azul), var(--azul-claro));
            color: #fff;
            border: 2px solid rgba(255,255,255,0.22);
            border-radius: 999px;
            padding: 12px 18px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            box-shadow: 0 8px 24px rgba(0, 59, 113, 0.35);
            transition: transform .18s ease, box-shadow .18s ease;
          }
          .launcher:hover { transform: translateY(-2px); box-shadow: 0 12px 28px rgba(0, 59, 113, 0.45); }
          .painel {
            display: none;
            flex-direction: column;
            width: 390px;
            max-width: calc(100vw - 24px);
            height: 560px;
            max-height: calc(100vh - 96px);
            background: #fff;
            border: 1px solid var(--borda);
            border-radius: 16px;
            box-shadow: 0 18px 48px rgba(0, 28, 61, 0.24);
            overflow: hidden;
            margin-bottom: 12px;
          }
          .painel.aberto { display: flex; }
          .topo {
            background: linear-gradient(135deg, var(--azul), var(--azul-claro));
            color: #fff;
            padding: 14px 16px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 3px solid var(--dourado);
          }
          .topo h2 { margin: 0; font-size: 15px; font-weight: 700; }
          .topo small { display: block; font-size: 11px; opacity: .88; margin-top: 2px; }
          .acoes { display: flex; gap: 6px; }
          .acoes button {
            background: rgba(255,255,255,0.16);
            color: #fff;
            border: none;
            border-radius: 8px;
            padding: 6px 9px;
            font-size: 12px;
            cursor: pointer;
          }
          .acoes button:hover { background: rgba(255,255,255,0.28); }
          .mensagens {
            flex: 1;
            overflow-y: auto;
            padding: 14px;
            background: var(--fundo);
            display: flex;
            flex-direction: column;
            gap: 10px;
          }
          .boas-vindas {
            background: #fff;
            border: 1px solid var(--borda);
            border-radius: 12px;
            padding: 14px;
            font-size: 13px;
            color: #1F2937;
            line-height: 1.45;
          }
          .boas-vindas p { margin: 0 0 8px; }
          .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
          .chip {
            background: #EDF3FA;
            color: var(--azul);
            border: 1px solid #C8D9EC;
            border-radius: 999px;
            padding: 6px 11px;
            font-size: 12px;
            cursor: pointer;
            text-align: left;
          }
          .chip:hover { background: #DCE8F6; }
          .msg { display: flex; flex-direction: column; max-width: 88%; }
          .msg.user { align-self: flex-end; }
          .msg.assistant { align-self: flex-start; }
          .bolha {
            padding: 10px 13px;
            border-radius: 14px;
            font-size: 13.5px;
            line-height: 1.48;
            word-break: break-word;
          }
          .msg.user .bolha {
            background: var(--azul);
            color: #fff;
            border-bottom-right-radius: 4px;
          }
          .msg.assistant .bolha {
            background: #fff;
            color: #111827;
            border: 1px solid var(--borda);
            border-bottom-left-radius: 4px;
          }
          .bolha p { margin: 0 0 6px; }
          .bolha p:last-child { margin-bottom: 0; }
          .bolha h4 { margin: 8px 0 4px; font-size: 13.5px; color: var(--azul); }
          .bolha ul { margin: 4px 0 6px 18px; padding: 0; }
          .bolha a { color: var(--azul-claro); text-decoration: underline; }
          .digitando { color: #6B7280; font-style: italic; font-size: 12.5px; }
          .fontes { margin-top: 4px; font-size: 11.5px; color: #4B5563; }
          .fontes summary { cursor: pointer; font-weight: 600; color: var(--azul); }
          .fontes ul { margin: 4px 0 0 14px; padding: 0; }
          .fontes a { color: var(--azul-claro); word-break: break-all; }
          .rodape {
            display: flex;
            gap: 8px;
            padding: 10px;
            background: #fff;
            border-top: 1px solid var(--borda);
          }
          .campo {
            flex: 1;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
            padding: 9px 12px;
            font-size: 13.5px;
            outline: none;
          }
          .campo:focus { border-color: var(--azul-claro); }
          .enviar {
            background: var(--azul);
            color: #fff;
            border: none;
            border-radius: 10px;
            padding: 0 15px;
            font-size: 13.5px;
            font-weight: 600;
            cursor: pointer;
          }
          .enviar:disabled { opacity: .55; cursor: wait; }
          @media (max-width: 480px) {
            :host { bottom: 12px; right: 12px; }
            .painel { width: calc(100vw - 24px); height: calc(100vh - 84px); }
          }
        </style>
        <section class="painel" aria-label="Assistente Virtual PRG UNIFEI">
          <header class="topo">
            <div>
              <h2>🎓 Assistente Virtual PRG</h2>
              <small>Pró-Reitoria de Graduação • UNIFEI</small>
            </div>
            <div class="acoes">
              <button type="button" class="limpar" title="Nova conversa">Limpar</button>
              <button type="button" class="fechar" title="Fechar">✕</button>
            </div>
          </header>
          <div class="mensagens"></div>
          <form class="rodape">
            <input class="campo" type="text" maxlength="500" placeholder="Digite sua dúvida sobre a UNIFEI..." />
            <button class="enviar" type="submit">Enviar</button>
          </form>
        </section>
        <button type="button" class="launcher" aria-expanded="false">🎓 Dúvidas PRG</button>
      `;

      this.shadowRoot.querySelector(".launcher").addEventListener("click", () => this._toggle());
      this.shadowRoot.querySelector(".fechar").addEventListener("click", () => this._toggle());
      this.shadowRoot.querySelector(".limpar").addEventListener("click", () => this._limpar());
      this.shadowRoot.querySelector(".rodape").addEventListener("submit", (e) => {
        e.preventDefault();
        this._enviar();
      });
      this._atualizarMensagens();
    }
  }

  if (!customElements.get("prg-chat-widget")) {
    customElements.define("prg-chat-widget", PrgChatWidget);
  }
  if (!document.querySelector("prg-chat-widget")) {
    const montar = () => {
      if (!document.querySelector("prg-chat-widget")) {
        document.body.appendChild(document.createElement("prg-chat-widget"));
      }
    };
    if (document.body) montar();
    else document.addEventListener("DOMContentLoaded", montar);
  }
})();
