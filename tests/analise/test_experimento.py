"""A análise inteira, sobre o experimento simulado com efeito conhecido."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from teste_ab.application.analise import analisar
from teste_ab.application.espiada import simular
from teste_ab.cli import app
from teste_ab.infrastructure.simulador import BRACOS, Cenario, gerar


@pytest.fixture(scope="module")
def cenario() -> Cenario:
    return Cenario(pessoas=60_000)


@pytest.fixture(scope="module")
def relatorio(cenario):
    return analisar(gerar(cenario))


def test_mesma_semente_mesmo_experimento():
    a, b = gerar(Cenario(pessoas=3_000)), gerar(Cenario(pessoas=3_000))
    assert a.equals(b)


def test_sorteio_e_independente_da_faixa(cenario):
    dados = gerar(cenario)
    proporcoes = dados.groupby("faixa_de_atraso")["braco"].value_counts(normalize=True)
    assert proporcoes.between(0.30, 0.37).all()


def test_divisao_sem_defeito_passa_no_srm(relatorio):
    assert relatorio.analisado
    assert set(relatorio.pessoas_por_braco) == set(BRACOS)


def test_estimativa_sem_vies_e_intervalo_com_a_cobertura_prometida():
    # Um intervalo de 95% erra 1 vez em 20, então uma semente só não prova
    # nada. Em 40 experimentos, a média fica no efeito verdadeiro e o
    # intervalo o contém quase sempre.
    diferencas, cobertos = [], 0
    for semente in range(40):
        cenario = Cenario(pessoas=30_000, semente=1_000 + semente)
        principal = analisar(gerar(cenario)).bracos["valor_e_link"].principal
        verdadeiro = cenario.efeito_medio("valor_e_link")
        diferencas.append(principal.diferenca)
        cobertos += principal.ic_baixo <= verdadeiro <= principal.ic_alto
    assert sum(diferencas) / len(diferencas) == pytest.approx(verdadeiro, abs=0.002)
    assert cobertos >= 35


def test_mensagem_com_efeito_vence_e_a_sem_efeito_nao(relatorio):
    assert relatorio.bracos["valor_e_link"].vencedor
    assert not relatorio.bracos["lembrete_curto"].vencedor
    assert relatorio.decisao.startswith("adotar valor_e_link")


def test_descadastro_fica_dentro_da_margem(relatorio):
    assert all(r.descadastro.aprovado for r in relatorio.bracos.values())


def test_cuped_estreita_o_intervalo_do_valor(relatorio):
    for r in relatorio.bracos.values():
        largura_bruta = r.valor.bruta.ic_alto - r.valor.bruta.ic_baixo
        largura_cuped = r.valor.ajustada.ic_alto - r.valor.ajustada.ic_baixo
        assert r.valor.reducao_de_variancia > 0.10
        assert largura_cuped < largura_bruta


def test_segmento_onde_o_efeito_e_maior_aparece(relatorio):
    efeito = {(s.braco, s.faixa): s for s in relatorio.segmentos}
    assert efeito[("valor_e_link", "1-30")].p_ajustado < 0.05
    assert len(relatorio.segmentos) == 8


def test_perda_no_registro_para_a_analise():
    cenario = Cenario(pessoas=60_000, perda_no_registro={"valor_e_link": 0.05})
    relatorio = analisar(gerar(cenario))
    assert not relatorio.analisado
    assert relatorio.bracos == {}
    assert relatorio.decisao.startswith("não analisar")


def test_mensagem_errada_contra_controle_nao_e_adotada():
    # Mensagem que piora o pagamento: a decisão é manter a atual.
    piora = dict.fromkeys(("1-30", "31-60", "61-90", "90+"), -0.02)
    neutro = dict.fromkeys(piora, 0.0)
    cenario = Cenario(
        pessoas=30_000,
        efeito={"controle": neutro, "valor_e_link": piora, "lembrete_curto": neutro},
    )
    relatorio = analisar(gerar(cenario))
    assert not any(r.vencedor for r in relatorio.bracos.values())
    assert relatorio.decisao.startswith("manter")


def test_espiada_diaria_infla_o_falso_positivo():
    taxas = simular(experimentos=3_000, dias=20)
    assert 0.035 < taxas.horizonte_fixo < 0.065
    assert taxas.espiada_diaria > 3 * taxas.horizonte_fixo
    assert taxas.espiada_com_bonferroni <= 0.05


def test_simulacao_pequena_e_recusada():
    with pytest.raises(ValueError):
        simular(experimentos=10)


def test_linha_de_comando_grava_os_resultados(tmp_path):
    destino = tmp_path / "resultados.json"
    runner = CliRunner()
    assert runner.invoke(app, ["planejar"]).exit_code == 0
    assert runner.invoke(app, ["espiar", "--experimentos", "500"]).exit_code == 0
    saida = runner.invoke(app, ["analisar", "--pessoas", "30000", "--resultados", str(destino)])
    assert saida.exit_code == 0, saida.output
    dados = json.loads(destino.read_text(encoding="utf-8"))
    assert dados["dados"].startswith("simulados")
    assert dados["srm_com_defeito_de_registro"]["perda_5pct"]["desbalanceado"]
    assert "valor_e_link" in dados["bracos"]
