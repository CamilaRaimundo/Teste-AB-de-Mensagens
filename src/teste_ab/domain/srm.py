"""Checagem de divisão desbalanceada (Sample Ratio Mismatch).

Se o sorteio era 1/3 para cada grupo e um deles chegou com 4% a menos, alguma
coisa entre o sorteio e o registro perdeu gente: mensagem que falhou e não foi
gravada, filtro aplicado só num grupo, robô que caiu. A pessoa perdida não é
aleatória, então o resultado do experimento não vale, por melhor que pareça.

A regra da área é olhar o SRM **antes** do resultado e parar se ele falhar.
O limiar de 0,001 é o usado na literatura de experimentação online: com
milhares de pessoas, o teste é sensível, e um limiar de 0,05 pararia
experimento bom por acaso uma vez a cada vinte.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.stats import chisquare

LIMIAR_SRM = 0.001


@dataclass(frozen=True)
class ResultadoSrm:
    qui_quadrado: float
    p_valor: float
    proporcoes_observadas: tuple[float, ...]

    @property
    def desbalanceado(self) -> bool:
        return self.p_valor < LIMIAR_SRM


def verificar_srm(contagens: Sequence[int], proporcoes_esperadas: Sequence[float]) -> ResultadoSrm:
    """Qui-quadrado de aderência entre o que chegou e o que o sorteio prometia."""
    if len(contagens) != len(proporcoes_esperadas) or len(contagens) < 2:
        raise ValueError("uma proporção esperada por grupo, com pelo menos dois grupos")
    if any(c < 0 for c in contagens) or sum(contagens) == 0:
        raise ValueError("contagens precisam ser não negativas e somar mais que zero")
    if not np.isclose(sum(proporcoes_esperadas), 1.0):
        raise ValueError("as proporções esperadas precisam somar 1")
    total = sum(contagens)
    esperado = [p * total for p in proporcoes_esperadas]
    estatistica, p_valor = chisquare(list(contagens), esperado)
    return ResultadoSrm(
        qui_quadrado=float(estatistica),
        p_valor=float(p_valor),
        proporcoes_observadas=tuple(c / total for c in contagens),
    )
