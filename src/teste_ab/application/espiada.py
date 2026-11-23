"""O custo de espiar o resultado todo dia.

Simula experimentos A/A, em que os dois grupos recebem a mesma mensagem e
qualquer "diferença significativa" é falso positivo. Compara três políticas:

* **horizonte fixo**: olha uma vez, no dia planejado;
* **espiada diária**: para no primeiro dia com p < 0,05, que é o que acontece
  quando o painel do experimento fica aberto para a gestão;
* **espiada com Bonferroni**: olha todo dia, mas exige p < 0,05 / dias.

O horizonte fixo fica perto de 5%, como prometido. A espiada diária passa
bem disso. A versão com Bonferroni volta para baixo de 5%, ao custo de poder:
é conservadora. Testes sequenciais próprios (alpha spending, mSPRT) existem
para isso e são o passo seguinte.

Tudo vetorizado com numpy: cada linha é um experimento, cada coluna um dia.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

from shared.semente import Semente


@dataclass(frozen=True)
class TaxasDeFalsoPositivo:
    experimentos: int
    dias: int
    horizonte_fixo: float
    espiada_diaria: float
    espiada_com_bonferroni: float


def simular(
    experimentos: int = 4000,
    dias: int = 20,
    entradas_por_dia: int = 400,
    taxa: float = 0.10,
    alfa: float = 0.05,
    semente: int = 20261016,
) -> TaxasDeFalsoPositivo:
    if experimentos < 100 or dias < 2 or entradas_por_dia < 10:
        raise ValueError("simulação pequena demais para estimar a taxa")
    rng = Semente(semente).numpy()
    forma = (experimentos, dias)
    sucessos_a = np.cumsum(rng.binomial(entradas_por_dia, taxa, size=forma), axis=1)
    sucessos_b = np.cumsum(rng.binomial(entradas_por_dia, taxa, size=forma), axis=1)
    n = entradas_por_dia * np.arange(1, dias + 1)

    pa, pb = sucessos_a / n, sucessos_b / n
    combinada = (sucessos_a + sucessos_b) / (2 * n)
    erro = np.sqrt(combinada * (1 - combinada) * (2 / n))
    z = np.divide(np.abs(pb - pa), erro, out=np.zeros(forma), where=erro > 0)
    p = 2 * norm.sf(z)

    return TaxasDeFalsoPositivo(
        experimentos=experimentos,
        dias=dias,
        horizonte_fixo=float((p[:, -1] < alfa).mean()),
        espiada_diaria=float((p < alfa).any(axis=1).mean()),
        espiada_com_bonferroni=float((p < alfa / dias).any(axis=1).mean()),
    )
