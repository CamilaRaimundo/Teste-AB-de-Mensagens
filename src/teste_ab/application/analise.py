"""Análise completa do experimento, na ordem em que ela precisa ser feita.

1. **SRM primeiro.** Se a divisão não bate com o sorteio, a análise para aqui
   e o relatório diz por quê. Nenhum número de resultado é calculado.
2. **Métrica principal** (pagou em 7 dias), cada tratamento contra o
   controle, com Holm.
3. **Métrica secundária** (valor recuperado), com CUPED.
4. **Proteção** (descadastro), por não inferioridade.
5. **Segmentos** (faixa de atraso), com Benjamini-Hochberg, como leitura
   exploratória.
6. **Decisão**, que só aprova tratamento que ganhou na principal, depois da
   correção, sem quebrar a proteção.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from teste_ab.domain.cuped import ResultadoCuped, comparar_com_cuped
from teste_ab.domain.inferencia import (
    Comparacao,
    NaoInferioridade,
    comparar_proporcoes,
    nao_inferioridade,
)
from teste_ab.domain.multiplas import benjamini_hochberg, holm
from teste_ab.domain.srm import ResultadoSrm, verificar_srm
from teste_ab.infrastructure.simulador import BRACOS, FAIXAS

CONTROLE = "controle"
ALFA = 0.05
MARGEM_DE_DESCADASTRO = 0.005


@dataclass(frozen=True)
class EfeitoNoSegmento:
    braco: str
    faixa: str
    comparacao: Comparacao
    p_ajustado: float


@dataclass(frozen=True)
class ResultadoDoBraco:
    principal: Comparacao
    p_ajustado: float
    valor: ResultadoCuped
    descadastro: NaoInferioridade

    @property
    def vencedor(self) -> bool:
        return self.p_ajustado < ALFA and self.principal.diferenca > 0 and self.descadastro.aprovado


@dataclass(frozen=True)
class Relatorio:
    srm: ResultadoSrm
    pessoas_por_braco: dict[str, int]
    bracos: dict[str, ResultadoDoBraco]
    segmentos: list[EfeitoNoSegmento]
    decisao: str

    @property
    def analisado(self) -> bool:
        return not self.srm.desbalanceado


def _proporcao(grupo: pd.DataFrame, coluna: str) -> tuple[int, int]:
    return int(grupo[coluna].sum()), len(grupo)


def analisar(
    dados: pd.DataFrame, proporcoes_do_sorteio: tuple[float, ...] | None = None
) -> Relatorio:
    tratamentos = [b for b in BRACOS if b != CONTROLE]
    contagem = {b: int((dados["braco"] == b).sum()) for b in BRACOS}
    esperadas = proporcoes_do_sorteio or tuple(1 / len(BRACOS) for _ in BRACOS)
    srm = verificar_srm([contagem[b] for b in BRACOS], esperadas)
    if srm.desbalanceado:
        return Relatorio(
            srm=srm,
            pessoas_por_braco=contagem,
            bracos={},
            segmentos=[],
            decisao=(
                "não analisar: a divisão entre os grupos não bate com o sorteio "
                f"(p = {srm.p_valor:.1e}). Investigar o registro antes de ler qualquer resultado."
            ),
        )

    grupos = {b: dados[dados["braco"] == b] for b in BRACOS}
    controle = grupos[CONTROLE]
    principais = {
        b: comparar_proporcoes(
            *_proporcao(controle, "pagou_7d"), *_proporcao(grupos[b], "pagou_7d"), alfa=ALFA
        )
        for b in tratamentos
    }
    ajustados = dict(
        zip(tratamentos, holm([principais[b].p_valor for b in tratamentos]), strict=True)
    )
    bracos = {
        b: ResultadoDoBraco(
            principal=principais[b],
            p_ajustado=ajustados[b],
            valor=comparar_com_cuped(
                controle["valor_7d"],
                controle["pago_90d_antes"],
                grupos[b]["valor_7d"],
                grupos[b]["pago_90d_antes"],
                ALFA,
            ),
            descadastro=nao_inferioridade(
                *_proporcao(controle, "descadastrou"),
                *_proporcao(grupos[b], "descadastrou"),
                margem=MARGEM_DE_DESCADASTRO,
                alfa=ALFA,
            ),
        )
        for b in tratamentos
    }

    brutos: list[tuple[str, str, Comparacao]] = []
    for b in tratamentos:
        for f in FAIXAS:
            c = controle[controle["faixa_de_atraso"] == f]
            t = grupos[b][grupos[b]["faixa_de_atraso"] == f]
            brutos.append(
                (b, f, comparar_proporcoes(*_proporcao(c, "pagou_7d"), *_proporcao(t, "pagou_7d")))
            )
    ajustes = benjamini_hochberg([c.p_valor for _, _, c in brutos])
    segmentos = [EfeitoNoSegmento(b, f, c, p) for (b, f, c), p in zip(brutos, ajustes, strict=True)]

    return Relatorio(srm, contagem, bracos, segmentos, _decidir(bracos))


def _decidir(bracos: dict[str, ResultadoDoBraco]) -> str:
    vencedores = [b for b, r in bracos.items() if r.vencedor]
    if not vencedores:
        return "manter a mensagem atual: nenhum tratamento ganhou na métrica principal sem quebrar a proteção."
    melhor = max(vencedores, key=lambda b: bracos[b].principal.diferenca)
    r = bracos[melhor].principal
    return (
        f"adotar {melhor}: +{_pontos(r.diferenca)} pontos de pagamento em 7 dias "
        f"(IC 95% de {_pontos(r.ic_baixo)} a {_pontos(r.ic_alto)}), sem aumento de "
        "descadastro acima da margem."
    )


def _pontos(valor: float) -> str:
    """Pontos percentuais com vírgula decimal, como o relatório é lido."""
    return f"{valor * 100:.2f}".replace(".", ",")
