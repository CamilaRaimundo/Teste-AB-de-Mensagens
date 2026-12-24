"""Linha de comando do Teste A/B de Mensagens.

python -m teste_ab planejar     tamanho por grupo e duração, antes de começar
p6 analisar     gera o experimento simulado, analisa e grava os resultados
p6 espiar       mostra quanto a espiada diária infla o falso positivo
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Table

from shared.execucao import atual, medir
from shared.registro import configurar
from shared.resultados import gravar_resultados
from teste_ab.application.analise import Relatorio, analisar
from teste_ab.application.espiada import simular
from teste_ab.domain.planejamento import (
    dias_de_duracao,
    efeito_minimo_detectavel,
    tamanho_por_grupo,
)
from teste_ab.infrastructure.simulador import BRACOS, Cenario, gerar

app = typer.Typer(
    help="Teste A/B de mensagens de cobrança. Dados simulados.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


@app.callback()
def principal(verboso: Annotated[bool, typer.Option("--verboso", "-v")] = False) -> None:
    configurar("DEBUG" if verboso else "WARNING")


@app.command()
def planejar(
    taxa_base: Annotated[float, typer.Option(min=0.001, max=0.999)] = 0.11,
    efeito_minimo: Annotated[float, typer.Option(min=0.0005, max=0.5)] = 0.01,
    entradas_por_dia: Annotated[int, typer.Option(min=1)] = 3_000,
) -> None:
    """Quantas pessoas e quantos dias, com dois tratamentos contra o controle."""
    n = tamanho_por_grupo(taxa_base, efeito_minimo, comparacoes=len(BRACOS) - 1)
    dias = dias_de_duracao(n, len(BRACOS), entradas_por_dia)
    console.print(f"pessoas por grupo: {n:,}".replace(",", "."))
    console.print(f"duração: {dias} dias ({dias // 7} semanas inteiras)")


def _para_json(relatorio: Relatorio, cenario: Cenario, plano: dict[str, Any]) -> dict[str, Any]:
    return {
        "projeto": "Teste-AB-de-Mensagens",
        "dados": "simulados, com efeito verdadeiro conhecido",
        "plano": plano,
        "pessoas_por_braco": relatorio.pessoas_por_braco,
        "srm": {
            "p_valor": relatorio.srm.p_valor,
            "desbalanceado": relatorio.srm.desbalanceado,
        },
        "bracos": {
            b: {
                "pagou_7d": asdict(r.principal),
                "p_ajustado_holm": r.p_ajustado,
                "efeito_verdadeiro": cenario.efeito_medio(b),
                "valor_7d_bruto": asdict(r.valor.bruta),
                "valor_7d_cuped": asdict(r.valor.ajustada),
                "reducao_de_variancia_cuped": r.valor.reducao_de_variancia,
                "descadastro": {
                    "diferenca": r.descadastro.diferenca,
                    "limite_superior": r.descadastro.limite_superior,
                    "margem": r.descadastro.margem,
                    "aprovado": r.descadastro.aprovado,
                },
                "vencedor": r.vencedor,
            }
            for b, r in relatorio.bracos.items()
        },
        "segmentos": [
            {
                "braco": s.braco,
                "faixa": s.faixa,
                "diferenca": s.comparacao.diferenca,
                "ic_baixo": s.comparacao.ic_baixo,
                "ic_alto": s.comparacao.ic_alto,
                "p_ajustado_bh": s.p_ajustado,
                "efeito_verdadeiro": cenario.efeito[s.braco][s.faixa],
            }
            for s in relatorio.segmentos
        ],
        "decisao": relatorio.decisao,
    }


@app.command("analisar")
@medir("teste_ab", "analisar")
def analisar_comando(
    pessoas: Annotated[int, typer.Option(min=3_000, max=500_000)] = 60_000,
    semente: Annotated[int, typer.Option()] = 20261016,
    resultados: Annotated[Path, typer.Option()] = Path("resultados/resultados.json"),
) -> None:
    """Gera o experimento, analisa na ordem certa e grava os números."""
    cenario = Cenario(pessoas=pessoas, semente=semente)
    relatorio = analisar(gerar(cenario))
    atual().contar("pessoas", pessoas)
    tabela = Table(title="Pagou em 7 dias, contra o controle (dados simulados)")
    for coluna in ("mensagem", "diferença", "IC 95%", "p Holm", "efeito verdadeiro", "vence"):
        tabela.add_column(coluna)
    for b, r in relatorio.bracos.items():
        p = r.principal
        tabela.add_row(
            b,
            f"{p.diferenca * 100:+.2f} pp",
            f"{p.ic_baixo * 100:+.2f} a {p.ic_alto * 100:+.2f}",
            f"{r.p_ajustado:.4f}",
            f"{cenario.efeito_medio(b) * 100:+.2f} pp",
            "sim" if r.vencedor else "não",
        )
    console.print(tabela)
    console.print(relatorio.decisao)

    taxa_controle = next(iter(relatorio.bracos.values())).principal.controle
    por_grupo = min(relatorio.pessoas_por_braco.values())
    plano = {
        "taxa_base_planejada": 0.11,
        "efeito_minimo_planejado": 0.01,
        "pessoas_por_grupo_necessarias": tamanho_por_grupo(0.11, 0.01, comparacoes=2),
        "efeito_minimo_detectavel_com_o_tamanho_real": efeito_minimo_detectavel(
            por_grupo, taxa_controle, comparacoes=2
        ),
    }
    espiada = simular()
    dados = _para_json(relatorio, cenario, plano)
    dados["espiada"] = asdict(espiada)
    dados["srm_com_defeito_de_registro"] = _srm_com_defeito(pessoas, semente)
    gravar_resultados(dados, resultados)


def _srm_com_defeito(pessoas: int, semente: int) -> dict[str, Any]:
    """O mesmo experimento com parte do grupo valor_e_link perdida no registro.

    Duas perdas: 5%, que o SRM pega, e 1%, que passa. Perda pequena escapa do
    limiar de 0,001, e é por isso que o SRM complementa, e não substitui, a
    conferência do funil de registro.
    """
    saida: dict[str, Any] = {}
    for perda in (0.05, 0.01):
        cenario = Cenario(
            pessoas=pessoas, semente=semente, perda_no_registro={"valor_e_link": perda}
        )
        relatorio = analisar(gerar(cenario))
        saida[f"perda_{round(perda * 100)}pct"] = {
            "p_valor": relatorio.srm.p_valor,
            "desbalanceado": relatorio.srm.desbalanceado,
            "decisao": relatorio.decisao,
        }
    return saida


@app.command()
def espiar(
    experimentos: Annotated[int, typer.Option(min=100, max=50_000)] = 4_000,
    dias: Annotated[int, typer.Option(min=2, max=60)] = 20,
) -> None:
    """Experimentos A/A: quanto falso positivo cada forma de olhar produz."""
    taxas = simular(experimentos=experimentos, dias=dias)
    tabela = Table(title=f"Falso positivo em {experimentos} experimentos A/A, {dias} dias")
    tabela.add_column("forma de olhar")
    tabela.add_column("falso positivo", justify="right")
    tabela.add_row("uma vez, no fim", f"{taxas.horizonte_fixo:.1%}")
    tabela.add_row("todo dia, para no primeiro p < 0,05", f"{taxas.espiada_diaria:.1%}")
    tabela.add_row("todo dia, com Bonferroni", f"{taxas.espiada_com_bonferroni:.1%}")
    console.print(tabela)
