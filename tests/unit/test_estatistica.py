"""Cada fórmula conferida contra conta feita à mão ou contra o livro."""

from __future__ import annotations

import math

import numpy as np
import pytest

from teste_ab.domain.cuped import calcular_theta, comparar_com_cuped
from teste_ab.domain.inferencia import comparar_medias, comparar_proporcoes, nao_inferioridade
from teste_ab.domain.multiplas import benjamini_hochberg, holm
from teste_ab.domain.planejamento import (
    dias_de_duracao,
    efeito_minimo_detectavel,
    tamanho_por_grupo,
)
from teste_ab.domain.srm import LIMIAR_SRM, verificar_srm


class TestPlanejamento:
    def test_exemplo_classico_de_10_para_12_por_cento(self):
        # (1,96·√(2·0,11·0,89) + 0,8416·√(0,09 + 0,1056))² / 0,02² = 3.840,9
        assert tamanho_por_grupo(0.10, 0.02) == 3841

    def test_mais_comparacoes_pedem_mais_gente(self):
        assert tamanho_por_grupo(0.10, 0.02, comparacoes=2) > tamanho_por_grupo(0.10, 0.02)

    def test_efeito_menor_pede_mais_gente_na_proporcao_do_quadrado(self):
        um, meio = tamanho_por_grupo(0.10, 0.02), tamanho_por_grupo(0.10, 0.01)
        assert 3.5 < meio / um < 4.2

    def test_efeito_minimo_e_o_inverso_do_tamanho(self):
        n = tamanho_por_grupo(0.11, 0.01, comparacoes=2)
        assert efeito_minimo_detectavel(n, 0.11, comparacoes=2) == pytest.approx(0.01, abs=1e-4)

    def test_duracao_fecha_semanas_inteiras(self):
        assert dias_de_duracao(19_347, 3, 3_000) == 21
        assert dias_de_duracao(1_000, 2, 2_000) == 7

    @pytest.mark.parametrize(
        ("taxa", "efeito"), [(0.0, 0.01), (1.0, 0.01), (0.5, 0.0), (0.95, 0.06)]
    )
    def test_entrada_impossivel_e_recusada(self, taxa, efeito):
        with pytest.raises(ValueError):
            tamanho_por_grupo(taxa, efeito)

    def test_grupo_pequeno_demais_e_recusado(self):
        with pytest.raises(ValueError):
            efeito_minimo_detectavel(5, 0.1)

    def test_duracao_sem_entrada_e_recusada(self):
        with pytest.raises(ValueError):
            dias_de_duracao(100, 2, 0)


class TestSrm:
    def test_divisao_dentro_do_acaso_passa(self):
        # 10.000 contra 10.300: qui-quadrado = 2·150²/10.150 = 4,43, p = 0,035.
        r = verificar_srm([10_000, 10_300], [0.5, 0.5])
        assert r.qui_quadrado == pytest.approx(4.4335, abs=1e-3)
        assert r.p_valor == pytest.approx(0.0352, abs=1e-3)
        assert not r.desbalanceado

    def test_perda_de_seis_por_cento_e_pega(self):
        r = verificar_srm([10_000, 10_600], [0.5, 0.5])
        assert r.p_valor < LIMIAR_SRM
        assert r.desbalanceado

    def test_proporcao_desigual_planejada_e_respeitada(self):
        assert not verificar_srm([9_000, 1_000], [0.9, 0.1]).desbalanceado

    @pytest.mark.parametrize(
        ("contagens", "proporcoes"),
        [([10], [1.0]), ([10, 10], [0.6, 0.6]), ([-1, 10], [0.5, 0.5]), ([1, 2], [1.0])],
    )
    def test_entrada_invalida_e_recusada(self, contagens, proporcoes):
        with pytest.raises(ValueError):
            verificar_srm(contagens, proporcoes)


class TestProporcoes:
    def test_valores_a_mao(self):
        # 100/1000 contra 130/1000. Combinada 0,115; erro nulo = √(0,115·0,885·0,002) = 0,014267;
        # z = 0,03 / 0,014267 = 2,1027; p = 0,0355.
        c = comparar_proporcoes(100, 1000, 130, 1000)
        assert c.diferenca == pytest.approx(0.03)
        assert c.p_valor == pytest.approx(0.0355, abs=5e-4)
        erro = math.sqrt(0.1 * 0.9 / 1000 + 0.13 * 0.87 / 1000)
        assert c.ic_baixo == pytest.approx(0.03 - 1.959964 * erro, abs=1e-6)
        assert c.lift_relativo == pytest.approx(0.30)

    def test_grupos_iguais_dao_p_um(self):
        assert comparar_proporcoes(50, 500, 50, 500).p_valor == pytest.approx(1.0)

    def test_sem_variacao_nao_divide_por_zero(self):
        c = comparar_proporcoes(0, 100, 0, 100)
        assert c.p_valor == 1.0
        assert math.isnan(c.lift_relativo)

    def test_sucesso_maior_que_total_e_recusado(self):
        with pytest.raises(ValueError):
            comparar_proporcoes(11, 10, 1, 10)

    def test_grupo_vazio_e_recusado(self):
        with pytest.raises(ValueError):
            comparar_proporcoes(0, 0, 1, 10)


class TestMedias:
    def test_welch_bate_com_o_scipy(self):
        from scipy.stats import ttest_ind

        rng = np.random.default_rng(1)
        a, b = rng.normal(10, 2, 300), rng.normal(10.5, 4, 200)
        c = comparar_medias(a, b)
        assert c.p_valor == pytest.approx(ttest_ind(b, a, equal_var=False).pvalue, rel=1e-9)
        assert c.ic_baixo < c.diferenca < c.ic_alto

    def test_sem_variancia_nao_quebra(self):
        c = comparar_medias([1.0, 1.0, 1.0], [1.0, 1.0])
        assert c.diferenca == 0.0
        assert c.p_valor == 1.0

    def test_grupo_de_um_e_recusado(self):
        with pytest.raises(ValueError):
            comparar_medias([1.0], [1.0, 2.0])


class TestNaoInferioridade:
    def test_aumento_pequeno_com_amostra_grande_passa(self):
        r = nao_inferioridade(200, 20_000, 220, 20_000, margem=0.005)
        assert r.aprovado
        assert r.limite_superior < 0.005

    def test_sem_amostra_nao_se_afirma_nada(self):
        # Diferença zero, mas com 200 pessoas o intervalo é largo demais.
        r = nao_inferioridade(2, 200, 2, 200, margem=0.005)
        assert r.diferenca == 0
        assert not r.aprovado

    def test_margem_precisa_ser_positiva(self):
        with pytest.raises(ValueError):
            nao_inferioridade(1, 10, 1, 10, margem=0)


class TestMultiplas:
    def test_holm_a_mao(self):
        # Ordenados 0,01; 0,02; 0,04 viram 3·0,01; max(0,03; 2·0,02); max(0,04; 0,04).
        assert holm([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])

    def test_benjamini_hochberg_a_mao(self):
        # m = 4: 0,01·4/1 = 0,04; 0,02·4/2 = 0,04; 0,03·4/3 = 0,04; 0,5·4/4 = 0,5.
        assert benjamini_hochberg([0.03, 0.5, 0.01, 0.02]) == pytest.approx([0.04, 0.5, 0.04, 0.04])

    def test_ajuste_nunca_passa_de_um(self):
        assert max(holm([0.9, 0.8, 0.7])) <= 1.0

    def test_holm_e_mais_rigido_que_bh(self):
        p = [0.01, 0.02, 0.03, 0.04]
        assert all(h >= b for h, b in zip(holm(p), benjamini_hochberg(p), strict=True))

    @pytest.mark.parametrize("p", [[], [1.2], [float("nan")]])
    def test_p_valor_invalido_e_recusado(self, p):
        with pytest.raises(ValueError):
            holm(p)


class TestCuped:
    def test_theta_a_mao(self):
        # y = 2x exato: cov(x, y) / var(x) = 2.
        assert calcular_theta([2.0, 4.0, 6.0], [1.0, 2.0, 3.0]) == pytest.approx(2.0)

    def test_x_constante_nao_ajusta(self):
        assert calcular_theta([1.0, 2.0, 3.0], [5.0, 5.0, 5.0]) == 0.0

    def test_tamanhos_diferentes_sao_recusados(self):
        with pytest.raises(ValueError):
            calcular_theta([1.0, 2.0], [1.0])

    def test_reduz_variancia_sem_mudar_o_efeito_medio(self):
        rng = np.random.default_rng(7)
        efeitos_brutos, efeitos_cuped, reducoes = [], [], []
        for _ in range(200):
            xc, xt = rng.normal(100, 30, 2000), rng.normal(100, 30, 2000)
            yc = 0.8 * xc + rng.normal(0, 20, 2000)
            yt = 0.8 * xt + rng.normal(0, 20, 2000) + 5.0
            r = comparar_com_cuped(yc, xc, yt, xt)
            efeitos_brutos.append(r.bruta.diferenca)
            efeitos_cuped.append(r.ajustada.diferenca)
            reducoes.append(r.reducao_de_variancia)
        # Sem viés: a média dos efeitos fica no 5 verdadeiro.
        assert np.mean(efeitos_cuped) == pytest.approx(5.0, abs=0.15)
        # Variância cai perto de corr²: 0,8²·900 / (0,8²·900 + 400) = 0,59.
        assert np.mean(reducoes) == pytest.approx(0.59, abs=0.03)
        assert np.std(efeitos_cuped) < 0.7 * np.std(efeitos_brutos)
