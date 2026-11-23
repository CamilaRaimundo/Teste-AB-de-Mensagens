"""Correção para comparações múltiplas.

Com dois tratamentos contra o controle e quatro faixas de atraso, são oito
comparações por métrica. A 5% cada, a chance de pelo menos um falso "ganhou"
passa de 30%. Duas correções, para duas perguntas diferentes:

* **Holm** controla a chance de **qualquer** falso positivo (FWER). Usada na
  decisão principal: trocar a mensagem da operação inteira.
* **Benjamini-Hochberg** controla a **proporção** de falsos entre os achados
  (FDR). Usada na leitura por segmento, que é exploratória e gera hipótese
  para o próximo teste, não decisão.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def _validar(p_valores: Sequence[float]) -> np.ndarray:
    p = np.asarray(p_valores, dtype=float)
    if p.size == 0 or np.any((p < 0) | (p > 1)) or np.any(np.isnan(p)):
        raise ValueError("p-valores precisam estar entre 0 e 1")
    return p


def holm(p_valores: Sequence[float]) -> list[float]:
    """p-valores ajustados por Holm, na ordem de entrada."""
    p = _validar(p_valores)
    m = p.size
    ordem = np.argsort(p)
    ajustados = np.empty(m)
    maior = 0.0
    for posicao, indice in enumerate(ordem):
        maior = max(maior, min(1.0, (m - posicao) * p[indice]))
        ajustados[indice] = maior
    return ajustados.tolist()


def benjamini_hochberg(p_valores: Sequence[float]) -> list[float]:
    """p-valores ajustados por Benjamini-Hochberg, na ordem de entrada."""
    p = _validar(p_valores)
    m = p.size
    ordem = np.argsort(p)[::-1]
    ajustados = np.empty(m)
    menor = 1.0
    for posicao, indice in enumerate(ordem):
        rank = m - posicao
        menor = min(menor, p[indice] * m / rank)
        ajustados[indice] = menor
    return ajustados.tolist()
