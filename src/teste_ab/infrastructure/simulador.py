"""Gerador do experimento simulado, com efeito verdadeiro conhecido.

Dados simulados. Uma carteira de cobrança recebe, por sorteio, uma de três
mensagens no primeiro acionamento do mês:

* ``controle``: a mensagem de hoje;
* ``valor_e_link``: diz o valor da parcela e manda o link de pagamento;
* ``lembrete_curto``: só lembra que há pendência.

O efeito verdadeiro de cada mensagem está escrito aqui, por faixa de atraso.
É isso que permite ao teste conferir se a análise acha o que existe e não
acha o que não existe. Numa operação real, ninguém conhece esse número; é
exatamente por isso que o experimento existe.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from shared.semente import Semente

BRACOS: tuple[str, ...] = ("controle", "valor_e_link", "lembrete_curto")
FAIXAS: tuple[str, ...] = ("1-30", "31-60", "61-90", "90+")


def _efeito_padrao() -> dict[str, dict[str, float]]:
    # Em pontos de probabilidade. A mensagem com valor e link ajuda mais quem
    # atrasou há pouco e nada quem já está perdido; o lembrete não muda nada.
    return {
        "controle": dict.fromkeys(FAIXAS, 0.0),
        "valor_e_link": {"1-30": 0.035, "31-60": 0.020, "61-90": 0.010, "90+": 0.0},
        "lembrete_curto": dict.fromkeys(FAIXAS, 0.0),
    }


@dataclass(frozen=True)
class Cenario:
    pessoas: int = 60_000
    semente: int = 20261016
    taxa_base: Mapping[str, float] = field(
        default_factory=lambda: {"1-30": 0.20, "31-60": 0.11, "61-90": 0.06, "90+": 0.025}
    )
    peso_da_faixa: Mapping[str, float] = field(
        default_factory=lambda: {"1-30": 0.35, "31-60": 0.25, "61-90": 0.15, "90+": 0.25}
    )
    efeito: Mapping[str, Mapping[str, float]] = field(default_factory=_efeito_padrao)
    descadastro_base: float = 0.010
    descadastro_extra: Mapping[str, float] = field(
        default_factory=lambda: {"controle": 0.0, "valor_e_link": 0.001, "lembrete_curto": 0.0}
    )
    # Defeito de registro: parte das pessoas de um grupo some depois do
    # sorteio. É o que o SRM precisa pegar.
    perda_no_registro: Mapping[str, float] = field(default_factory=dict)

    def efeito_medio(self, braco: str) -> float:
        """Efeito verdadeiro na carteira inteira, ponderado pela faixa."""
        return sum(self.peso_da_faixa[f] * self.efeito[braco][f] for f in FAIXAS)


def gerar(cenario: Cenario) -> pd.DataFrame:
    """Uma linha por pessoa sorteada, com o que se sabia antes e o resultado."""
    rng = Semente(cenario.semente).numpy()
    n = cenario.pessoas
    faixa = rng.choice(FAIXAS, size=n, p=[cenario.peso_da_faixa[f] for f in FAIXAS])
    braco = rng.choice(BRACOS, size=n)
    saldo = np.round(rng.lognormal(mean=7.3, sigma=0.7, size=n), 2)

    # Disposição a pagar, que ninguém observa. Move o pagamento de antes e o
    # de depois, e é por isso que o valor de antes ajuda o CUPED.
    disposicao = rng.lognormal(mean=-0.245, sigma=0.7, size=n)
    pago_90d_antes = np.round(saldo * 0.08 * disposicao * rng.gamma(8.0, 1 / 8, size=n), 2)

    base = np.array([cenario.taxa_base[f] for f in faixa]) * disposicao
    ganho = np.array([cenario.efeito[b][f] for b, f in zip(braco, faixa, strict=True)])
    prob = np.clip(base + ganho, 0.0, 1.0)
    pagou = rng.random(n) < prob
    fracao = rng.beta(2.0, 5.0, size=n)
    valor_7d = np.where(pagou, np.round(saldo * fracao * disposicao, 2), 0.0)

    prob_descadastro = cenario.descadastro_base + np.array(
        [cenario.descadastro_extra[b] for b in braco]
    )
    descadastrou = rng.random(n) < prob_descadastro

    tabela = pd.DataFrame(
        {
            "pessoa": [f"p{i:06d}" for i in range(n)],
            "braco": braco,
            "faixa_de_atraso": faixa,
            "saldo": saldo,
            "pago_90d_antes": pago_90d_antes,
            "pagou_7d": pagou,
            "valor_7d": valor_7d,
            "descadastrou": descadastrou,
        }
    )
    if cenario.perda_no_registro:
        sorteio = rng.random(n)
        perda = tabela["braco"].map(lambda b: cenario.perda_no_registro.get(b, 0.0)).to_numpy()
        tabela = tabela[sorteio >= perda].reset_index(drop=True)
    return tabela
