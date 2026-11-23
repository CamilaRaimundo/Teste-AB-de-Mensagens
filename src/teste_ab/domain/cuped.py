"""CUPED: redução de variância com dado de antes do experimento.

Parte da diferença de valor recuperado entre duas pessoas já existia antes da
mensagem: quem pagava muito continua pagando muito. CUPED tira essa parte
usando uma variável medida **antes** do sorteio (aqui, o valor pago nos 90
dias anteriores):

    y_ajustado = y - theta * (x - média de x),  com theta = cov(x, y) / var(x)

Como x é anterior ao sorteio, ele não depende do tratamento, e a diferença
entre os grupos continua sem viés. A variância cai na proporção do quadrado
da correlação entre x e y, e com ela cai a amostra necessária.

A variável precisa ser de antes do sorteio. Usar algo medido durante o
experimento (contatos feitos, por exemplo) remove parte do próprio efeito.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from teste_ab.domain.inferencia import Comparacao, comparar_medias


@dataclass(frozen=True)
class ResultadoCuped:
    theta: float
    bruta: Comparacao
    ajustada: Comparacao
    reducao_de_variancia: float


def calcular_theta(y: ArrayLike, x: ArrayLike) -> float:
    ya, xa = np.asarray(y, dtype=float), np.asarray(x, dtype=float)
    if len(ya) != len(xa) or len(ya) < 2:
        raise ValueError("y e x precisam ter o mesmo tamanho, com pelo menos dois valores")
    variancia = xa.var(ddof=1)
    if variancia == 0:
        return 0.0
    return float(np.cov(xa, ya, ddof=1)[0, 1] / variancia)


def comparar_com_cuped(
    y_controle: ArrayLike,
    x_controle: ArrayLike,
    y_tratamento: ArrayLike,
    x_tratamento: ArrayLike,
    alfa: float = 0.05,
) -> ResultadoCuped:
    """Compara as médias antes e depois do ajuste.

    O theta e a média de x vêm dos dois grupos juntos. Calcular um theta por
    grupo deixaria o ajuste depender do tratamento.
    """
    yc, xc = np.asarray(y_controle, dtype=float), np.asarray(x_controle, dtype=float)
    yt, xt = np.asarray(y_tratamento, dtype=float), np.asarray(x_tratamento, dtype=float)
    y = np.concatenate([yc, yt])
    x = np.concatenate([xc, xt])
    theta = calcular_theta(y, x)
    media_x = x.mean()
    ajuste_c = yc - theta * (xc - media_x)
    ajuste_t = yt - theta * (xt - media_x)
    variancia_bruta = y.var(ddof=1)
    variancia_ajustada = np.concatenate([ajuste_c, ajuste_t]).var(ddof=1)
    reducao = 0.0 if variancia_bruta == 0 else float(1 - variancia_ajustada / variancia_bruta)
    return ResultadoCuped(
        theta=theta,
        bruta=comparar_medias(yc, yt, alfa),
        ajustada=comparar_medias(ajuste_c, ajuste_t, alfa),
        reducao_de_variancia=reducao,
    )
