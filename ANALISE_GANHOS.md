# Análise de ganhos: robôs de relatório

Todo número leva um rótulo. **[evidência]** foi medido nos logs de produção. **[estimativa]** é uma
premissa declarada pelo responsável e confirmada antes do cálculo. A conta pode ser refeita com
`python -m analise.calculadora_ganhos`. A entrada está em [analise/evidencia.json](analise/evidencia.json)
e em [analise/premissas.json](analise/premissas.json).

> Os números são dos **três robôs em produção** (a primeira versão, um script por robô), não da versão
> reescrita deste repositório. Os robôs estão anonimizados como A, B e C.

## 1. Evidência: o que os logs mostram [evidência]
Logs de execução agregados por script, corte em 15/12/2026. Nenhuma linha de log foi copiada.

| Robô | Período | Inícios | Sucesso | Falha | Interrompido | Duração com sucesso (mediana / p90) | Dias com entrega |
|---|---|---|---|---|---|---|---|
| A | 13/05/2026 a 15/12/2026 | 145 | 134 (92,4%) | 2 (1,4%) | 9 (6,2%) | 0,5 / 0,6 min | 130 |
| B | 17/10/2025 a 15/12/2026 | 401 | 271 (67,6%) | 13 (3,2%) | 117 (29,2%) | 2,5 / 4,4 min | 266 |
| C | 09/10/2025 a 15/12/2026 | 503 | 275 (54,7%) | 20 (4,0%) | 208 (41,4%) | 4,4 / 7,5 min | 264 |
| **Total** | | **1.049** | **680** | **35** | **334** | | **660** |

- Todas as execuções começaram em dia útil. A hora de início mediana fica entre 8h e 9h: o arquivo está
  pronto antes ou no começo do expediente.
- O robô mais lento leva até 7,5 minutos (p90) para fazer, sem ninguém operando, o que levava cerca de
  20 minutos de trabalho manual.
- Os três somam 660 dias com entrega, o que cobre de 84% a 88% dos dias de segunda a sexta de cada
  período. Os feriados não foram descontados, então a cobertura real dos dias úteis é maior.

## 2. Premissas [estimativa]
| Premissa | Conservador | Médio | Otimista | Origem |
|---|---|---|---|---|
| Tempo manual por entrega (cada robô) | 15 min | 20 min | 25 min | Responsável: cerca de 20 min de ponta a ponta (portal, filtros, extração, tratamento, carga). Mais ou menos 5 min para mostrar a sensibilidade. |
| Supervisão por entrega | 2 min | 2 min | 2 min | Responsável: conferir se o arquivo chegou e o painel atualizou. |
| Construção dos três robôs originais | 40 h | 40 h | 40 h | Responsável: cerca de 40 h somando os três. |

Não há custo por hora real disponível, então o resultado é apresentado só em horas.

## 3. Cálculo
`horas economizadas = dias com entrega [evidência] × (tempo manual − supervisão) [estimativa] ÷ 60`

O cálculo conta **dias com entrega**, não execuções com sucesso. O trabalho manual acontecia uma vez por
dia, então um segundo sucesso no mesmo dia não economiza nada. Contar execuções daria 680 em vez de 660,
uma superestimativa de 3%.

| Robô | Meses | Conservador | Médio | Otimista |
|---|---|---|---|---|
| A | 7,1 | 4,0 h/mês | 5,5 h/mês | 7,0 h/mês |
| B | 14,0 | 4,1 h/mês | 5,7 h/mês | 7,3 h/mês |
| C | 14,2 | 4,0 h/mês | 5,6 h/mês | 7,1 h/mês |
| **Total por mês** | | **12,1 h** | **16,8 h** | **21,4 h** |
| **Total no período** | | **143 h** | **198 h** | **253 h** |

No cenário médio, as 198 horas equivalem a cerca de 25 dias de trabalho de 8 horas.

## 4. Payback [estimativa]
`payback = horas de construção ÷ horas economizadas por mês (os três robôs juntos)`

| | Conservador | Médio | Otimista |
|---|---|---|---|
| Construção | 40 h | 40 h | 40 h |
| Economia mensal | 12,1 h | 16,8 h | 21,4 h |
| **Payback** | **3,3 meses** | **2,4 meses** | **1,9 mês** |

Somando os três robôs, mesmo o cenário conservador paga a construção em pouco mais de 3 meses. Considerando só B e C, que já rodavam antes de A, o conservador leva 4,9 meses (veja Limitações).

## 5. Confiabilidade [evidência]
- **Falhas registradas:** 35. Todas são "download não detectado" dentro do tempo limite. O log não diz se a
  causa foi lentidão do portal ou outro problema.
- **Interrompidos:** 334 execuções começaram e não gravaram nem sucesso nem falha. Pela leitura dos
  logs, a maioria não foi abortada à mão. São exceções não tratadas: o processo morre sem registrar a
  falha e o robô roda de novo pouco depois.
  - Novo início em menos de 1 hora no mesmo dia: 5 de 9 (A), 87 de 117 (B), 166 de 208 (C).
  - Pararam logo depois de "download concluído", ou seja, na cópia para a pasta de rede ou no tratamento:
    38 (B) e 40 (C).
- **Leitura:** a taxa de sucesso por execução de B e C (68% e 55%) é baixa, mas a de entrega por dia é alta,
  porque a reexecução cobre a falha. O custo fica escondido: mais tempo de máquina e nenhum alerta quando a
  última tentativa do dia também falha.

## 6. Ganhos não monetários (qualitativos)
- **Disponibilidade antes do expediente:** as bases estão prontas quando a equipe começa.
- **Padronização:** os mesmos filtros e o mesmo período todo dia, sem variação de quem opera.
- **Rastreabilidade:** cada execução fica registrada com horário e resultado.
- **Menos erro humano:** sem filtro esquecido, data errada ou arquivo salvo no lugar errado.
- **Pessoas livres para análise:** o tempo deixa de ir para baixar e copiar arquivo.

## 7. O que a versão deste repositório muda nesses números
Os indicadores acima expõem dois problemas que a versão pública resolve por desenho:
1. **Toda exceção vira `FALHA` no log e código de saída 1**, então "interrompido" deixa de esconder erro.
2. **Retentativa dentro da própria execução**, registrada como `RETENTATIVA`. A taxa de sucesso por execução
   passa a medir de fato a confiabilidade.

Essas melhorias **não estão em produção**, e nenhum número desta análise pode ser atribuído a elas.

## 8. Limitações
- **O log não diz por que uma execução parou sem marcador.** A leitura "exceção não tratada seguida de nova
  execução" vem do padrão do log (última mensagem e novo início em seguida), não de um registro do erro.
- **Supomos que o trabalho manual aconteceria em todos os dias com entrega.** Se em algum dia a base não fosse
  usada, o ganho real seria menor.
- **Os 20 minutos manuais são uma estimativa do responsável, não uma cronometragem.** Os cenários de
  15 e 25 minutos mostram o efeito de errar em 5 minutos para cada lado.
- **O payback soma a economia dos três robôs desde o início de cada um.** O robô A entrou em produção sete
  meses depois dos outros. Contando só B e C, a economia mensal é de 8,1 h (conservador) a 14,4 h (otimista),
  com 11,3 h no médio, e o payback seria de 4,9 meses (conservador), 3,5 meses (médio) e 2,8 meses (otimista).
- **A cobertura de dias úteis não desconta feriados** e não sabe em quais dias a base era de fato necessária.
- **O custo de construção (40 h) é estimado** e não inclui a manutenção ao longo do período.
