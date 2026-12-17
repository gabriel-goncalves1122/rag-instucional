# Infraestrutura, Ambiente `uv` e Docker (`infra/`)

---

## 1. Gerenciamento de Ambiente com Astral `uv`

O projeto proíbe o uso de `python`, `pip` ou `pytest` globais. Todas as dependências estão travadas em `pyproject.toml` e `uv.lock`:

```bash
# Sincronizar ambiente completo (incluindo dev/pytest)
uv sync

# Adicionar nova dependência
uv add <pacote>
```

---

## 2. Certificados Institucionais (`infra/certs/`)

- `infra/certs/rnp_icpedu_gr46_2025.pem` contém a cadeia de Autoridade Certificadora (CA) da **RNP / ICP-Edu**, necessária para validar TLS em servidores da UNIFEI (`prg.unifei.edu.br`, `owncloud.unifei.edu.br`) sem desabilitar verificação SSL.

---

## 3. Containerização (`infra/Dockerfile`)

O `Dockerfile` utiliza `python:3.12-slim` com o binário oficial do `uv`:
- Copia `pyproject.toml`, `uv.lock` e `README.md`.
- Instala dependências de produção com `uv sync --frozen --no-dev`.
- Pré-instala e carrega a extensão `fts` (*Full-Text Search*) do DuckDB na imagem (`INSTALL fts; LOAD fts;`) para evitar downloads em tempo de execução.
- Copia `src/` e `infra/certs/`, configurando `PYTHONPATH=/app/src`.
