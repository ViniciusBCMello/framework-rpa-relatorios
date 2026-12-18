"""Ponto de entrada para o agendador de tarefas.

Uso:  python executar.py robos/relatorio_atendimento.json
Código de saída: 0 sucesso, 1 falha, 2 configuração inválida.
"""
import sys

from rpa.executor import rodar

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(rodar(sys.argv[1]))
