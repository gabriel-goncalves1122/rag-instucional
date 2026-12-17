# Runbooks Operacionais

Procedimentos rápidos de diagnóstico e recuperação para incidentes comuns em produção ou desenvolvimento.

---

## 1. Ollama indisponível ou modelo não encontrado

**Sintomas:** erro de conexão em `OLLAMA_BASE_URL` (`http://localhost:11434`) ou resposta `model not found` em `responder_duvida_prg`.

**Diagnóstico e Recuperação:**
1. Verificar se o serviço Ollama está ativo e acessível:
   ```bash
   curl http://localhost:11434/api/tags
   ```
2. Garantir que o modelo configurado em `OLLAMA_MODEL` (padrão `qwen2.5:3b`) está baixado:
   ```bash
   ollama pull qwen2.5:3b
   ```
3. Se o servidor rodar em outro host/contêiner, ajustar a variável `OLLAMA_BASE_URL`.

---

## 2. Erro TLS / Certificado RNP ICP-Edu expirado

**Sintomas:** falhas `SSL: CERTIFICATE_VERIFY_FAILED` ao rodar `cli.coletar_bronze` ou `cli.coletar_arquivos` contra domínios `*.unifei.edu.br`.

**Diagnóstico e Recuperação:**
1. Nunca desabilitar verificação TLS no código.
2. Obter a cadeia CA atualizada da RNP/ICP-Edu e substituir `infra/certs/rnp_icpedu_gr46_2025.pem` (ou atualizar `CAMINHO_CERT_ICPEDU` em `src/core/config.py`).
3. Reconstruir a imagem Docker caso rode em contêiner (`docker compose build`).

---

## 3. Reindexação da Camada Ouro (`prg_rag.duckdb`)

**Sintomas:** necessidade de atualizar embeddings ou dados após nova coleta Bronze/Prata sem corromper o banco em uso.

**Procedimento:**
1. Rodar a atualização Prata e Ouro:
   ```bash
   uv run python -m cli.pipeline --a-partir-de prata
   ```
2. Como o servidor MCP abre o banco em `read_only=True`, evite rodar `cli.construir_ouro` simultaneamente a escritas concorrentes; em produção, gere o novo `.duckdb` ou reinicie o serviço MCP após a conclusão do build.
3. Validar após a reconstrução:
   ```bash
   uv run pytest -q
   uv run python -m cli.avaliar_rag
   ```
