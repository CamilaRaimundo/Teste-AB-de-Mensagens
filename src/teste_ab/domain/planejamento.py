"""Planejamento do experimento: quantas pessoas por grupo e por quantos dias.

O erro mais comum em teste A/B de operação é decidir o tamanho depois de ver
o resultado ("rodou uma semana, deu diferença, então acabou"). Aqui o tamanho
sai antes, de quatro números que o negócio precisa escolher:

* a taxa de hoje (taxa base);
* o menor ganho que vale a pena mudar a mensagem (efeito mínimo);
* o risco aceito de ver ganho que não existe (alfa);
* a chance de enxergar o ganho quando ele existe (poder).

Fórmula de duas proporções com variância separada no termo do poder, a mesma
dos livros de experimentação online.
"""

from __future__ import annotations

import math

from scipy.optimize import brentq
from scipy.stats import norm


def _validar(taxa_base: float, efeito_minimo: float, alfa: float, poder: float) -> None:
    if not 0 < taxa_base < 1:
        raise ValueError("a taxa base precisa estar entre 0 e 1")
    if efeito_minimo <= 0 or taxa_base + efeito_minimo >= 1:
        raise ValueError("o efeito mínimo precisa ser positivo e manter a taxa abaixo de 1")
    if not 0 < alfa < 1 or not 0 < poder < 1:
        raise ValueError("alfa e poder precisam estar entre 0 e 1")


def _tamanho_continuo(taxa_base: float, efeito_minimo: float, alfa: float, poder: float) -> float:
    p1, p2 = taxa_base, taxa_base + efeito_minimo
    media = (p1 + p2) / 2
    z_alfa = norm.ppf(1 - alfa / 2)
    z_poder = norm.ppf(poder)
    termo = z_alfa * math.sqrt(2 * media * (1 - media)) + z_poder * math.sqrt(
        p1 * (1 - p1) + p2 * (1 - p2)
    )
    return float(termo**2 / efeito_minimo**2)


def tamanho_por_grupo(
    taxa_base: float,
    efeito_minimo: float,
    alfa: float = 0.05,
    poder: float = 0.80,
    comparacoes: int = 1,
) -> int:
    """Pessoas por grupo para detectar `efeito_minimo` (em pontos, não em %).

    Com mais de um tratamento contra o mesmo controle, o alfa é dividido pelo
    número de comparações (Bonferroni) já no planejamento. Sem isso, o
    experimento é dimensionado para um risco e analisado com outro.
    """
    if comparacoes < 1:
        raise ValueError("é preciso pelo menos uma comparação")
    _validar(taxa_base, efeito_minimo, alfa, poder)
    return math.ceil(_tamanho_continuo(taxa_base, efeito_minimo, alfa / comparacoes, poder))


def efeito_minimo_detectavel(
    pessoas_por_grupo: int,
    taxa_base: float,
    alfa: float = 0.05,
    poder: float = 0.80,
    comparacoes: int = 1,
) -> float:
    """O menor efeito que um grupo desse tamanho enxerga com o poder pedido.

    É a pergunta inversa, e a mais útil quando o tamanho é fixo: "tenho 5 mil
    contratos por mês; que diferença eu consigo provar?".
    """
    if pessoas_por_grupo < 10:
        raise ValueError("grupo pequeno demais para aproximação normal")
    alfa_ajustado = alfa / comparacoes
    teto = 1 - taxa_base - 1e-9

    def falta(efeito: float) -> float:
        return _tamanho_continuo(taxa_base, efeito, alfa_ajustado, poder) - pessoas_por_grupo

    if falta(teto) > 0:
        raise ValueError("nem o maior efeito possível é detectável com esse tamanho")
    return float(brentq(falta, 1e-6, teto))


def dias_de_duracao(pessoas_por_grupo: int, grupos: int, entradas_por_dia: int) -> int:
    """Dias para encher todos os grupos, arredondado para semanas inteiras.

    Semana inteira porque a cobrança tem dia da semana forte (segunda e dia
    de pagamento de salário). Parar na quarta mistura efeito com calendário.
    """
    if entradas_por_dia < 1 or grupos < 2:
        raise ValueError("entradas por dia precisam ser positivas e há pelo menos dois grupos")
    dias = math.ceil(pessoas_por_grupo * grupos / entradas_por_dia)
    return math.ceil(dias / 7) * 7
