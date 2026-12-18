# Robôs de relatório com um núcleo só: cada novo robô é um arquivo JSON

> Estudo de caso de automação. Código e dados desta pasta são uma **versão pública e higienizada**:
> nomes, caminhos e dados reais foram substituídos por equivalentes genéricos ou fictícios.

| | |
|---|---|
| **Pilar** | Automação |
| **Stack** | Python, Selenium, SMTP, Agendador de Tarefas do Windows |
| **Meu papel** | [o que foi seu: levantamento, desenvolvimento, implantação, sustentação] |
| **Período** | [mês/ano – mês/ano] |
| **Status** | [em produção / encerrado / em andamento] |

## Contexto
Áreas de planejamento e gestão dependem de relatórios que só existem dentro de portais web de terceiros:
bases analíticas exportadas em CSV e relatórios em PDF. Antes da automação, alguém entrava no portal todo
dia útil, escolhia período e filtros, baixava o arquivo e o copiava para a pasta que alimenta os painéis,
ou o enviava por e-mail para a lista de gestores.

## Desafio
- Os robôs precisam rodar sozinhos, antes do expediente, e o agendador só enxerga o **código de saída**.
- Os portais mudam: um XPath absoluto quebra na primeira alteração de layout.
- Na primeira versão em produção, cada robô era uma cópia do anterior: de 58% a 100% de linhas
  idênticas nos módulos de login, navegador, download, utilitários e configuração, e três scripts de e-mail com a mesma estrutura. Uma correção precisava ser feita várias vezes.
- Credenciais e listas de destinatários ficavam no código.

## Solução
```mermaid
flowchart LR
    A[Agendador<br/>executar.bat robo.json] --> B[executor<br/>tentativas, código de saída]
    B --> C[config<br/>JSON + variáveis de ambiente]
    B --> D[Chrome / Selenium<br/>login, passos declarados]
    D -->|CSV / PDF| E[download<br/>só arquivo novo, tamanho estável]
    E --> F{entrega}
    F -->|pasta| G[validação + troca atômica]
    F -->|consolidar por data| H[CSV único sem duplicar datas]
    F -->|e-mail| I[SMTP: PDF anexo]
    B --> J[(log com marcadores<br/>INICIO / RETENTATIVA / SUCESSO / FALHA)]
    J --> K[analise/ler_logs.py<br/>confiabilidade]
```

Um núcleo (`rpa/`) faz tudo que se repetia. Cada robô diz só **o que** fazer:

```json
"passos": [
  {"acao": "clicar", "seletor": "#aba-reversao"},
  {"acao": "periodo", "inicio": "#rv-inicio", "fim": "#rv-fim", "periodo": "mes_ate_hoje"},
  {"acao": "multiselecao", "seletor": "#rv-sites", "valores": ["SITE 02", "NAO INFORMADO"]},
  {"acao": "baixar", "seletor": "#rv-baixar"}
]
```

## Funcionalidades principais
- **Cinco robôs, zero código específico:** três bases analíticas, uma exportação por data e um envio de PDF
  por e-mail, cada um num JSON em `robos/`.
- **Ações de tela que conferem o próprio resultado:** período (calendário), seleção múltipla, "selecionar todos e
  remover alguns", digitação, clique. Se o filtro não ficou como pedido, a etapa falha com o motivo.
- **Login só quando precisa:** com sessão ativa, segue direto, sem esperar o tempo limite inteiro por um campo
  de login que não vai aparecer.
- **Download confiável:** só conta arquivo que apareceu depois do clique, casa com o padrão e parou de crescer.
- **Entrega validada:** colunas obrigatórias e linhas mínimas antes de entregar, conversão de codificação
  (cp1252 → UTF-8) e troca atômica do arquivo de destino.
- **Exportação por data idempotente:** reexportar uma segunda-feira substitui as linhas dela no consolidado.
  Uma data com erro não derruba as outras, e a retentativa refaz só as que falharam.
- **Remetente único de relatório:** assunto e corpo com data e hora, anexos, servidor SMTP e destinatários
  vindos do ambiente.
- **Falha visível:** retentativa com espera crescente, captura de tela da falha, marcador `FALHA` no log e
  código de saída `1`. Configuração inválida sai com `2` antes de abrir o navegador.
- **Análise de confiabilidade a partir dos logs** (`analise/ler_logs.py`) e calculadora de ganhos
  (`analise/calculadora_ganhos.py`). Veja [ANALISE_GANHOS.md](ANALISE_GANHOS.md).

## Decisões de projeto
| Decisão | Por quê |
|---|---|
| Robô = JSON, núcleo = código | A correção de um problema (ex.: detecção de download) vale para todos de uma vez. Um robô novo é configuração, não cópia. |
| Seletores CSS por `id`/`data-*`, nunca XPath absoluto | `/html/body/div[3]/div[5]/...` quebra com qualquer mudança de layout. |
| Dia do calendário por data completa (`data-date`) | Escolher o dia pelo texto ("1") confunde o dia 1 deste mês com o do mês vizinho exibido na mesma grade. |
| Foto da pasta antes do clique | "Existe algum CSV na pasta?" responde sim na hora se sobrou arquivo da execução anterior. |
| Pasta de download temporária por execução | Uma execução não enxerga arquivos de outra nem de outro robô. |
| Toda exceção vira `FALHA` + código 1 | Em agendador, exceção sem tratamento some: o processo morre sem rastro útil no log. |
| Marcadores fixos no log | Permitem medir sucesso, falha, retentativa e duração sem interpretar texto livre. |
| Segredos só no ambiente; `${VAR}` no JSON | O JSON pode ir para o repositório. Variável ausente é erro de configuração listado pelo nome. |
| Portal e SMTP fictícios locais | A demo roda de verdade (Chrome real, download real, SMTP real) sem tocar em sistema nenhum. |

## Estrutura do projeto
```
framework-rpa-relatorios/
├── executar.py / executar.bat   ponto de entrada do agendador (código de saída 0/1/2)
├── demo_rpa.py                  demo ponta a ponta com asserts
├── robos/                       um JSON por robô
│   ├── relatorio_atendimento.json   período do mês, entrega em pasta
│   ├── relatorio_reversao.json      + sites e grupos, cp1252 → UTF-8
│   ├── relatorio_nivel1.json        selecionar todos e remover alguns
│   ├── painel_semanal.json          uma exportação por segunda-feira, consolidada
│   └── email_absenteismo.json       PDF por e-mail
├── rpa/
│   ├── config.py                JSON + variáveis de ambiente + validação
│   ├── executor.py              tentativas, marcadores, captura de tela, código de saída
│   ├── navegador.py             Chrome configurado por ambiente
│   ├── passos.py                login e ações de tela com conferência
│   ├── download.py              detecção de arquivo novo e estável
│   ├── entrega.py               validação de CSV, troca atômica, consolidação por data
│   ├── email_relatorio.py       montagem e envio do e-mail
│   ├── datas.py                 períodos e segundas-feiras
│   └── log.py                   log em arquivo e console
├── portal_ficticio/             portal de relatórios e servidor SMTP locais, dados gerados
├── analise/
│   ├── ler_logs.py              indicadores de confiabilidade a partir dos logs
│   ├── calculadora_ganhos.py    horas economizadas e payback
│   ├── evidencia.json           agregados medidos em produção (anonimizados)
│   └── premissas.json           premissas declaradas (três cenários)
└── testes/                      unittest (39 testes, sem navegador)
```

## Execução do projeto
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m unittest discover -s testes -t .     # 39 testes, sem navegador
python demo_rpa.py                             # precisa do Chrome; CHROME_HEADLESS=0 mostra a janela
python -m analise.ler_logs saida_demo\logs     # indicadores dos logs gerados pela demo
```
Em produção: defina as variáveis do `.env.example` para o usuário da tarefa e agende
`executar.bat robos\<robo>.json`.

## Saída esperada
A demo termina com `OK: todos os cenários conferidos.` e deixa em `saida_demo/`:

```
destino/base_atendimento.csv            protocolo;data_abertura;canal;site;status
                                        PROTOCOLO 000001;2026-12-01;E-mail;SITE 03;Encerrado
destino/painel_headcount_semanal.csv    data_referencia;equipe;headcount_previsto;headcount_real
                                        2026-11-16;Equipe 01;40;34
logs/relatorio_atendimento.log          ... INICIO robo=relatorio_atendimento execucao=280b4f49
                                        ... RETENTATIVA ... etapa=DownloadNaoConcluido ...
                                        ... SUCESSO ... tentativas=2 duracao_s=14.6 linhas=71
logs/falha_relatorio_nivel1_<id>.png    tela no momento da falha de login
```

## Resultado
Medido nos logs de três robôs em produção (até 15/12/2026, detalhes em [ANALISE_GANHOS.md](ANALISE_GANHOS.md)):
680 execuções concluídas com sucesso, cobrindo 130, 266 e 264 dias úteis, sempre em dia útil e
com início mediano entre 8h e 9h.

| | Conservador | Médio | Otimista |
|---|---|---|---|
| Horas economizadas por mês (3 robôs) | 12,1 h | 16,8 h | 21,4 h |
| Horas economizadas no período | 143 h | 198 h | 253 h |
| Payback da construção (40 h) | 3,3 meses | 2,4 meses | 1,9 mês |

Base: 660 dias com entrega [evidência] × (15 / 20 / 25 min manuais − 2 min de supervisão) [estimativa].
A leitura dos logs também mostrou onde a versão em produção perde confiabilidade: execuções que
morrem sem registrar falha. É isso que a versão deste repositório corrige.

## Evolução em relação à versão em produção
O que está **nesta versão pública** e ainda não está nos robôs em produção:
núcleo único parametrizado por JSON, seletores estáveis no lugar de XPath absoluto, detecção de download
que ignora arquivo antigo, validação antes da entrega, troca atômica do arquivo, retentativa por robô,
marcador `FALHA` para toda exceção e código de saída diferente de zero, segredos e destinatários só
em variáveis de ambiente, e exportação por data que não duplica nem esconde datas com erro.
Os números de **Resultado** referem-se à versão em produção, não a esta.

## Manutenção
| Tipo | Descrição |
|------|-----------|
| Portal mudou um campo | Atualizar o seletor no JSON do robô; nenhum código muda. |
| Novo relatório | Copiar um JSON parecido, ajustar `passos`, `download.padrao`, `colunas` e `entrega`. |
| Nova ação de tela | Implementar em `rpa/passos.py`, registrar em `config.ACOES` e cobrir com teste. |
| Troca de senha ou de destinatários | Só a variável de ambiente do usuário da tarefa. |
| Falha recorrente | `python -m analise.ler_logs <pasta de logs>` mostra a etapa dominante; a captura de tela mostra a tela. |

## O que eu faria hoje
- Preferir a API ou a exportação agendada do próprio portal quando existir. Selenium é o último recurso.
- Guardar as credenciais num cofre (Gerenciador de Credenciais do Windows ou similar), não em variável de ambiente.
- Enviar `FALHA` também como alerta (e-mail ou chat), além do código de saída.
- Gravar os indicadores de execução numa tabela, para acompanhar a confiabilidade num painel.

## Fora do recorte público
Uma automação de tela por reconhecimento de imagem (máquina virtual + cliente SQL) ficou de fora:
não dá para demonstrá-la com dados fictícios sem expor o ambiente.

## Responsável
- Desenvolvedor: Vinicius Mello
- Última revisão: 17/12/2026
