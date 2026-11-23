"""Comparação entre tratamento e controle.

Toda comparação devolve a diferença **com intervalo de confiança**, não só o
p-valor. "Deu significativo" não diz se o ganho é de 0,1 ou de 3 pontos, e é
o tamanho que decide se vale trocar a mensagem.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats


@dataclass(frozen=True)
class Comparacao:
    controle: float
    tratamento: float
    diferenca: float
    ic_baixo: float
    ic_alto: float
    p_valor: float

    @property
    def lift_relativo(self) -> float:
        """Ganho em relação ao controle. Indefinido quando o controle é zero."""
        return self.diferenca / self.controle if self.controle else math.nan


def comparar_proporcoes(
    sucessos_controle: int,
    total_controle: int,
    sucessos_tratamento: int,
    total_tratamento: int,
    alfa: float = 0.05,
) -> Comparacao:
    """Teste z de duas proporções.

    O p-valor usa a variância combinada (sob a hipótese de que não há
    diferença) e o intervalo usa a variância de cada grupo, que é o
    tratamento padrão e o que o teste à mão confere.
    """
    if min(total_controle, total_tratamento) <= 0:
        raise ValueError("cada grupo precisa de pelo menos uma pessoa")
    if not (
        0 <= sucessos_controle <= total_controle and 0 <= sucessos_tratamento <= total_tratamento
    ):
        raise ValueError("sucessos precisam estar entre zero e o total do grupo")
    pa = sucessos_controle / total_controle
    pb = sucessos_tratamento / total_tratamento
    diferenca = pb - pa

    combinada = (sucessos_controle + sucessos_tratamento) / (total_controle + total_tratamento)
    erro_nulo = math.sqrt(combinada * (1 - combinada) * (1 / total_controle + 1 / total_tratamento))
    p_valor = 1.0 if erro_nulo == 0 else float(2 * stats.norm.sf(abs(diferenca) / erro_nulo))

    erro = math.sqrt(pa * (1 - pa) / total_controle + pb * (1 - pb) / total_tratamento)
    z = stats.norm.ppf(1 - alfa / 2)
    return Comparacao(pa, pb, diferenca, diferenca - z * erro, diferenca + z * erro, p_valor)


def comparar_medias(controle: ArrayLike, tratamento: ArrayLike, alfa: float = 0.05) -> Comparacao:
    """Teste t de Welch, que não supõe variâncias iguais.

    Valor recuperado tem cauda longa e muito zero, mas com milhares de pessoas
    por grupo a média amostral é aproximadamente normal (teorema central do
    limite), e é a média que importa para a receita.
    """
    a = np.asarray(controle, dtype=float)
    b = np.asarray(tratamento, dtype=float)
    if len(a) < 2 or len(b) < 2:
        raise ValueError("cada grupo precisa de pelo menos duas observações")
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    erro = math.sqrt(va + vb)
    diferenca = float(b.mean() - a.mean())
    if erro == 0:
        return Comparacao(float(a.mean()), float(b.mean()), diferenca, diferenca, diferenca, 1.0)
    graus = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    t = stats.t.ppf(1 - alfa / 2, graus)
    p_valor = float(2 * stats.t.sf(abs(diferenca) / erro, graus))
    return Comparacao(
        float(a.mean()),
        float(b.mean()),
        diferenca,
        diferenca - t * erro,
        diferenca + t * erro,
        p_valor,
    )


@dataclass(frozen=True)
class NaoInferioridade:
    diferenca: float
    limite_superior: float
    margem: float

    @property
    def aprovado(self) -> bool:
        return self.limite_superior < self.margem


def nao_inferioridade(
    eventos_controle: int,
    total_controle: int,
    eventos_tratamento: int,
    total_tratamento: int,
    margem: float,
    alfa: float = 0.05,
) -> NaoInferioridade:
    """Métrica de proteção: o tratamento não pode piorar além da margem.

    Usada para o descadastro. A pergunta não é "piorou?", que um teste comum
    responderia com "não deu significativo" por falta de amostra. É "dá para
    afirmar que não piorou mais que a margem?". Só aprova se o limite superior
    unilateral do aumento ficar abaixo da margem.
    """
    if margem <= 0:
        raise ValueError("a margem precisa ser positiva")
    comparacao = comparar_proporcoes(
        eventos_controle, total_controle, eventos_tratamento, total_tratamento, alfa=2 * alfa
    )
    return NaoInferioridade(comparacao.diferenca, comparacao.ic_alto, margem)
