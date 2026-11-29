# DealFlow — MVP 0.3.1

Central própria para coletar, revisar e futuramente distribuir ofertas. Hoje existe a API interna e o fluxo de aprovação manual. Nenhuma publicação externa é feita ainda.

## O que mudou na 0.3.1
- Rotas separadas por assunto em `app/routers/` (`offers.py` e `prices.py`); o `main.py` ficou só com a montagem do app.
- Tradução de erros do negócio para HTTP isolada em `app/errors.py`.
- Testes automáticos no GitHub (GitHub Actions): a cada pull request e a cada push na `main`, os testes rodam em Python 3.11 e 3.12.
- Nenhuma rota ou comportamento mudou. A única diferença visível no `/docs` é que as rotas de preço agora aparecem num grupo próprio, `prices`.

## O que mudou na 0.3
- Histórico de preços (`PriceHistory`): o preço inicial da oferta já entra no histórico, e novos preços são registrados por uma rota própria.
- Só **mudanças** de preço viram registro (o mesmo preço duas vezes seguidas não duplica).
- Estatísticas por oferta: menor, maior e média de preço numa janela de dias (padrão 90) e se o preço atual é o menor do período.
- Novo erro de negócio (`InconsistentPrice`): preço novo maior que o `previous_price` em vigor é recusado.

> **Atualizando da 0.2?** Não precisa apagar o banco: a tabela nova é criada sozinha. As ofertas antigas começam sem histórico, e ele passa a existir quando você registrar um preço novo para elas.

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

## Estrutura do projeto
```
app/
  main.py            monta o app (rotas, erros, banco)
  routers/           uma rota por assunto: offers.py, prices.py
  services/          regras de negócio: workflow.py, pricing.py
  models.py          tabelas
  schemas.py         formatos de entrada e saída da API
  exceptions.py      erros do negócio (sem HTTP)
  errors.py          traduz esses erros para respostas HTTP
  security.py        chave de API
  connectors/        contratos para fontes de ofertas (futuro)
  publishers/        contratos para canais de distribuição (futuro)
tests/               testes automatizados (pytest)
.github/workflows/   testes automáticos no GitHub
```
Para criar uma funcionalidade nova, o caminho normal é: um arquivo em `routers/`, outro em `services/` se houver regra de negócio, e testes em `tests/`.

## Rotas
Todas, exceto `/health`, exigem o header `X-API-Key`.
- `GET /health` — saúde do serviço
- `POST /offers` — cadastrar oferta (entra em `pending_approval`)
- `GET /offers` — listar ofertas; opcionais `?status=pending_approval&limit=50&offset=0`
- `POST /offers/{id}/approve` — aprovar oferta
- `POST /offers/{id}/reject` — rejeitar oferta (motivo opcional)
- `POST /offers/{id}/prices` — registrar novo preço (`201` se mudou, `200` se era igual ao último)
- `GET /offers/{id}/prices` — histórico de preços (do mais antigo ao mais novo); opcionais `limit`/`offset`
- `GET /offers/{id}/price-stats` — menor/maior/média no período; opcional `?days=90`

## Estados
`pending_approval` → `approved` ou `rejected`. A publicação será uma etapa separada, conectada apenas às ofertas aprovadas.

## Próximas etapas
1. Tabela de publicações (`Publication`) e estados `published`/`expired`.
2. Publisher de Telegram com modo `dry-run`.
3. Expiração de ofertas e logs.
4. Dashboard de revisão e de preços (gráficos do histórico).
5. Conectores oficiais/permitidos por marketplace.
6. Publishers WhatsApp Cloud API, Instagram Graph API e Pinterest API.
7. Migrações com Alembic (necessárias quando uma tabela existente mudar).

## Como este projeto foi feito
O MVP inicial foi gerado com o ChatGPT e evoluído com o Claude. Eu defini o objetivo (uma central de curadoria de ofertas com aprovação humana), escolhi as prioridades de cada versão e uso o projeto para aprender FastAPI, SQLAlchemy, testes automatizados e versionamento com Git.

## Segurança
- Nunca coloque tokens ou senhas no código, nem suba o `.env` para o GitHub (já está no `.gitignore`).
- Não faça scraping que viole termos de uso.
- Não publique sem aprovação humana.
- Use apenas links de afiliado emitidos/permitidos pelo respectivo programa.
