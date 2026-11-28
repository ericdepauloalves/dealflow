# DealFlow — MVP 0.2

Central própria para coletar, revisar e futuramente distribuir ofertas. Hoje existe a API interna e o fluxo de aprovação manual. Nenhuma publicação externa é feita ainda.

## O que mudou na 0.2
- Preços em decimal exato (`Numeric`), sem erros de arredondamento.
- O banco impede ofertas duplicadas (mesma `source` + `external_id`).
- Filtro `status` validado, com paginação (`limit`/`offset`).
- Regras de negócio separadas da API (`app/exceptions.py`).
- Validação de preços (preço atual não pode ser maior que o anterior; moeda normalizada).
- Rotas de ofertas protegidas por chave de API (`X-API-Key`).
- Testes automatizados com `pytest`.

## Requisitos
- Python 3.11+

## Instalação (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
# edite o .env e troque API_KEY por uma chave sua
uvicorn app.main:app --reload
```

> **Atualizando da 0.1?** Apague o arquivo `dealflow.db` antes de rodar. O formato dos preços e a regra de duplicidade mudaram, e o projeto ainda não usa migrações.

Abra `http://127.0.0.1:8000/docs`, clique em **Authorize** e informe a sua `API_KEY` para testar as rotas.

## Testes
```powershell
python -m pytest
```
Os testes usam um banco temporário em memória e não mexem no `dealflow.db`.

## Rotas
Todas, exceto `/health`, exigem o header `X-API-Key`.
- `GET /health` — saúde do serviço
- `POST /offers` — cadastrar oferta (entra em `pending_approval`)
- `GET /offers` — listar ofertas; opcionais `?status=pending_approval&limit=50&offset=0`
- `POST /offers/{id}/approve` — aprovar oferta
- `POST /offers/{id}/reject` — rejeitar oferta (motivo opcional)

## Estados
`pending_approval` → `approved` ou `rejected`. A publicação será uma etapa separada, conectada apenas às ofertas aprovadas.

## Próximas etapas
1. Tabela de publicações (`Publication`) e histórico de preços (`PriceHistory`).
2. Publisher de Telegram com modo `dry-run`.
3. Expiração de ofertas e logs.
4. Dashboard de revisão e de preços.
5. Conectores oficiais/permitidos por marketplace.
6. Publishers WhatsApp Cloud API, Instagram Graph API e Pinterest API.

## Como este projeto foi feito
O MVP inicial foi gerado com o ChatGPT e evoluído com o Claude. Eu defini o objetivo (uma central de curadoria de ofertas com aprovação humana), escolhi as prioridades de cada versão e uso o projeto para aprender FastAPI, SQLAlchemy, testes automatizados e versionamento com Git.

## Segurança
- Nunca coloque tokens ou senhas no código, nem suba o `.env` para o GitHub (já está no `.gitignore`).
- Não faça scraping que viole termos de uso.
- Não publique sem aprovação humana.
- Use apenas links de afiliado emitidos/permitidos pelo respectivo programa.
