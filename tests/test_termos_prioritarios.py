"""Termos prioritários rodam em todo ciclo, fora do rodízio.

Regressão: literais adjacentes sem vírgula ("product owner" "Product
manager") concatenavam num termo único inexistente em TERMOS_BUSCA, e
_proximo_bloco_termos descartava o termo em silêncio — Product Owner e
Product Manager nunca eram buscados como prioritários.
"""

from core.config import TERMOS_BUSCA, TERMOS_PRIORITARIOS


def test_product_owner_e_manager_sao_termos_separados():
    assert "product owner" in TERMOS_PRIORITARIOS
    assert "product manager" in TERMOS_PRIORITARIOS


def test_todo_termo_prioritario_existe_na_busca():
    # _proximo_bloco_termos ignora prioritário fora de TERMOS_BUSCA;
    # nenhum pode cair nesse descarte silencioso.
    assert all(t in TERMOS_BUSCA for t in TERMOS_PRIORITARIOS)
