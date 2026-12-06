# API por etapa

API local, somente leitura, em `http://127.0.0.1:8000` com prefixo `/v1`. O contrato completo (parâmetros, validação, envelope e catálogo de alertas) está em `docs/api.md`. Aqui fica só o que cada etapa da conversa usa.

Toda resposta, exceto `/v1/saude`, traz o mesmo envelope:
- `consulta`: os parâmetros recebidos, `original` e `normalizado`;
- `dados`;
- `total`;
- `alertas[]`: `codigo`, `severidade`, `mensagem`, `evidencias[]` e `contexto`;
- `revisao_humana`: `necessaria` e `motivos`;
- `fonte`: o banco e o SHA-256.

Cada valor da base vem rastreado: `original`, `normalizado` (`null` quando ausente) e `evidencia` (`tabela`, `chave`, `coluna`, `valor_original`).

## Chamadas por etapa

| Etapa | Chamada | O que ler |
|---|---|---|
| Busca do veículo (5) | `GET /v1/veiculos/motorizacoes?modelo={modelo}&ano={ano}`, mais `&combustivel=` e `&fabricante=` quando informados | `dados.identificado`, `dados.candidatos[]`, `dados.atributos_distintivos`, `dados.aplicacoes[]`, `alertas`, `revisao_humana`, `consulta` |
| Motor (6) e combustível (7) | nenhuma nova: use `candidatos[]` da busca | `chave_motor`, `motor` (`codigos`, `cilindrada_l`, `valvulas`, `cilindros`, `comando`), `motorizacoes_originais[]`, `combustiveis[]`, `codigos_aplicacao[]` |
| Combustíveis do veículo (dispensável na v2) | `GET /v1/veiculos/combustiveis?modelo=&ano=` | `dados` (lista distinta, em maiúsculas); alerta `MULTIPLOS_COMBUSTIVEIS` |
| Fabricante (3) | `GET /v1/fabricantes` | `dados[].codigo_fabricante`, `dados[].descricao.normalizado`, `dados[].quantidade_aplicacoes` |
| Modelo (3) | `GET /v1/veiculos?modelo={modelo}` | `total`, `dados[].descricao`, `dados[].correspondencia` (`tipo`, `confianca`) |
| Estado da API | `GET /v1/saude` | `somente_leitura`, SHA-256 |
| Peças do veículo (9) | `POST /v1/veiculos/pecas` com `{"codigos_aplicacao": [...]}` (as aplicações do candidato escolhido; ver "Fase realizar_pedido") | `dados[]`: `codigo_produto`, `grupo`, `descricao`, `numero_produto`, `qtd_embalagem` (unidade ou conjunto de venda), `quantidade_disponivel` (estoque), `preco` (em reais, do conjunto quando `qtd_embalagem` > 1; ver "Preço" em `fluxo-e-mensagens.md`); `alertas` (`PRODUTOS_SEM_PRECO_OCULTOS` (informativo: as peças com preço nulo ficam fora da lista), `QUANTIDADE_SUSPEITA` (revisão)) |

**Não usadas pelo chatbot:** `GET /v1/pecas`, `GET /v1/veiculos/{codigo_aplicacao}/pecas` e `GET /v1/pecas/{codigo_produto}`. O preço apresentado no pedido vem só da busca por veículo (`POST /v1/veiculos/pecas`).

## Como decidir com a resposta da busca

Siga esta ordem:

1. **`candidatos` vazio:** veículo não encontrado (M7).
   - O alerta diz o motivo, e o `contexto` traz o que existe (`modelos_disponiveis`, `faixas_disponiveis`, `combustiveis_disponiveis`).
   - Registre-o como pendência informativa e não mostre essas listas na M7.
2. **Correspondência mista de modelo** (`CORRESPONDENCIA_PARCIAL_MODELO` com aplicações de confiança alta e baixa): aplique a regra P17 de `fluxo-e-mensagens.md` (caso-limite 4) antes de olhar os candidatos.
3. **Motorização informada pelo usuário:** aplique a regra de compatibilidade de `fluxo-e-mensagens.md` aos candidatos, **seja qual for o número deles, inclusive um só**:
   - nenhum compatível: M7 com a motorização informada;
   - um: siga com ele;
   - vários: são esses os que vão para a M8.
   - A rota não filtra por motor. O alerta `MOTOR_NAO_ENCONTRADO` só aparece nas rotas de peças, com `chave_motor`, por isso não espere por ele aqui.
4. **Mais de um candidato restante:** M8 com a lista. **Um só:** o motor está definido.
5. **Combustível:** decida pela lista `combustiveis` do candidato escolhido (ou pelas aplicações mantidas, se a regra P17 tirou alguma). Com mais de um, M9.
   - O alerta `MULTIPLOS_COMBUSTIVEIS` só aparece em `/v1/veiculos/combustiveis`. A v2 não precisa dessa rota; se ela for usada, a M9 continua vindo depois do motor.
6. **Combustível informado pelo usuário** vai no filtro `combustivel`. Inexistente para o veículo: `COMBUSTIVEL_NAO_ENCONTRADO`, e a resposta é M7 com o combustível informado.

## Alerta → ação

| Alerta | Severidade | Na conversa | Pendência |
|---|---|---|---|
| `MODELO_NAO_ENCONTRADO` | atenção | M7 | informativa (veículo fora da base) |
| `ANO_FORA_DO_INTERVALO` | atenção | M7 | informativa, com `faixas_disponiveis` |
| `COMBUSTIVEL_NAO_ENCONTRADO` | atenção | M7 com o combustível informado | informativa |
| `FABRICANTE_NAO_ENCONTRADO`, `FABRICANTE_SEM_VEICULOS` | atenção | M7 com o fabricante informado | informativa |
| `MOTOR_NAO_IDENTIFICADO` | atenção | M8 | ambiguidade e escolha do usuário |
| `COMBUSTIVEL_CONFLITANTE` | revisão | M9, se o candidato tiver mais de um combustível | **sim**, mesmo depois da resposta: o conflito é da base |
| `CORRESPONDENCIA_PARCIAL_MODELO` | revisão | regra P17 (caso-limite 4): havendo confiança alta, descarta as de baixa | **sim**, com as aplicações descartadas |
| `ANO_FIM_AUSENTE`, `FAIXA_ANO_DIVERGENTE`, `FAIXA_ANO_NAO_INTERPRETADA` | revisão | nada muda | **sim** |
| `MOTORIZACAO_SEM_CODIGO`, `MOTORIZACAO_COMPOSTA`, `MOTORIZACAO_NAO_INTERPRETADA` | revisão | o item aparece na lista com o texto original | **sim** |
| `DADO_AUSENTE`, `REFERENCIA_INEXISTENTE` | revisão | nada muda | **sim** |
| `DESCRICAO_COMPOSTA` | atenção | nada muda | não |

Regra geral: todo alerta com `severidade: "revisao"` nas respostas usadas vai para as pendências, com a evidência. É o mesmo que `revisao_humana.necessaria`.

## Exemplo trabalhado: March 2015

Dados reais da base com SHA-256 `8a700b84…cd2a`, consultados em 2026-11-20.

**Pedido:** `Preciso de anel de pistão do March 2015.` Os obrigatórios estão presentes: modelo `march`, ano `2015`, peça `anel de pistão`.

**Chamada:** `GET /v1/veiculos/motorizacoes?modelo=march&ano=2015`. O resultado é `identificado: false`, com 5 candidatos, todos FLEX:

| # | `chave_motor` | `motorizacoes_originais[0].original` | `codigos_aplicacao` |
|---|---|---|---|
| 1 | `D4D HI-POWER\|1.0\|16V\|L4\|SOHC` | `D4D HI-POWER 1.0 16V L4 SOHC` | 12962, 12963, 12965 |
| 2 | `D4D\|1.0\|16V\|L4\|DOHC` | `D4D 1.0 L 16V DOHC L4` | 34513 |
| 3 | `HR10\|1.0\|12V\|L3\|DOHC` | `HR10 1.0 12V L3 DOHC` | 14616, 14618 |
| 4 | `HR16DE\|1.6\|16V\|L4\|DOHC` | `HR16DE - 1.6L 16V DOHC L4` | 31483, 32111, 34600 |
| 5 | `HR16\|1.6\|16V\|L4\|DOHC` | `HR16 - 1.6L 16V DOHC L4` | 31819, 31890, 32112, 34601, 34602 |

Alertas: `DESCRICAO_COMPOSTA` (atenção), `MOTOR_NAO_IDENTIFICADO` (atenção) e `ANO_FIM_AUSENTE` (revisão; evidência `APLICACAO` 31483, `AnoFimFabricacao` = `''`).

**Resposta:**
```
O motor do seu veículo é um destes da lista?
1. D4D HI-POWER 1.0 16V L4 SOHC
2. D4D 1.0 L 16V DOHC L4
3. HR10 1.0 12V L3 DOHC
4. HR16DE - 1.6L 16V DOHC L4
5. HR16 - 1.6L 16V DOHC L4
```

**O usuário responde `3`.** O candidato `HR10|1.0|12V|L3|DOHC` tem um único combustível (FLEX), então não há M9. O fabricante das aplicações 14616 e 14618 é NISSAN.

```
Veículo encontrado com sucesso: NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX.
A consulta da peça anel de pistão ainda não está disponível nesta versão. Posso ajudar em algo mais?
```

**Pendências:**
- `ANO_FIM_AUSENTE` (revisão): APLICACAO 31483, `AnoFimFabricacao` vazio. Essa aplicação é do candidato 4, não do escolhido, mas estava na resposta usada.
- Ambiguidade de motor: 5 candidatos; o usuário escolheu o 3 (`HR10|1.0|12V|L3|DOHC`, aplicações 14616 e 14618).
- Peça não consultada: anel de pistão (consulta de peças fora da v2).
