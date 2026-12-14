"""Testes de integração da API FastAPI: escalas, D&D preview/rejeição, resize 15-min, modelos A-G, fluxo e exportações."""

from __future__ import annotations

from fastapi.testclient import TestClient

from escala_web.main import app

client = TestClient(app)


def test_saude_e_modelos_referencia_a_b():
    r = client.get("/api/saude")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    rm = client.get("/api/modelos")
    assert rm.status_code == 200
    modelos = {m["id"]: m for m in rm.json()["modelos"]}
    assert "modelo_A" in modelos and "modelo_B" in modelos and "modelo_G" in modelos

    # Casos de referência obrigatórios:
    assert modelos["modelo_A"]["horas_semanais"] == "42h50"
    assert modelos["modelo_A"]["semaforo"] == "vermelho"

    assert modelos["modelo_B"]["horas_semanais"] == "40h00"
    assert modelos["modelo_B"]["semaforo"] == "verde"
    assert modelos["modelo_B"]["status_texto"] == "Regular"


def test_comparar_modelos_e_abrir_para_editar():
    rc = client.get("/api/modelos/comparar/modelo_A/modelo_G")
    assert rc.status_code == 200
    dados = rc.json()
    assert dados["modelo_a"]["horas_semanais"] == "42h50"
    assert dados["modelo_b"]["horas_semanais"] == "40h00"
    assert len(dados["linhas"]) >= 10

    ra = client.post("/api/modelos/modelo_B/abrir")
    assert ra.status_code == 200
    nova = ra.json()["escala"]
    assert nova["id"] != "modelo_B"
    assert nova["eh_modelo_biblioteca"] is False


def test_montagem_preview_rejeicao_resize_15m_e_undo_redo():
    # Cria escala limpa
    rc = client.post("/api/escalas", json={"nome": "Teste API Web", "data_inicio": "2026-12-21", "num_semanas": 1})
    assert rc.status_code == 200
    esc_id = rc.json()["escala"]["id"]
    prof_id = rc.json()["escala"]["profissionais"][0]["id"]

    # 1. Encaixa turno tarde 12h-21h na Segunda
    r1 = client.put(
        f"/api/escalas/{esc_id}/atribuicoes",
        json={
            "profissional_id": prof_id,
            "data": "2026-12-21",
            "tipo_bloco": "turno",
            "hora_inicio_min": 12 * 60,
            "duracao_presenca_min": 9 * 60,
            "intervalo_offset_min": 240,
            "intervalo_duracao_min": 60,
        },
    )
    assert r1.status_code == 200
    assert r1.json()["aceito"] is True

    # 2. Preview turno manhã 05h-14h na Terça -> REJEITADO (descanso 8h < 11h)
    rp = client.post(
        f"/api/validacao/escala/{esc_id}/preview",
        json={
            "profissional_id": prof_id,
            "data": "2026-12-22",
            "tipo_bloco": "turno",
            "hora_inicio_min": 5 * 60,
            "duracao_presenca_min": 9 * 60,
        },
    )
    assert rp.status_code == 200
    assert rp.json()["permitido"] is False
    assert "11" in rp.json()["motivo"]

    # 3. Redimensiona segunda-feira em -15 min (525 min presença = 7h45 efetiva)
    r_res = client.put(
        f"/api/escalas/{esc_id}/atribuicoes",
        json={
            "profissional_id": prof_id,
            "data": "2026-12-21",
            "tipo_bloco": "turno",
            "hora_inicio_min": 12 * 60,
            "duracao_presenca_min": 525,
            "intervalo_offset_min": 240,
            "intervalo_duracao_min": 60,
        },
    )
    assert r_res.json()["aceito"] is True
    assert r_res.json()["escala"]["atribuicoes"][0]["duracao_presenca_min"] == 525

    # 4. Undo restaura 540 min; Redo volta para 525 min
    ru = client.post(f"/api/escalas/{esc_id}/undo")
    assert ru.status_code == 200
    assert ru.json()["escala"]["atribuicoes"][0]["duracao_presenca_min"] == 540

    rr = client.post(f"/api/escalas/{esc_id}/redo")
    assert rr.status_code == 200
    assert rr.json()["escala"]["atribuicoes"][0]["duracao_presenca_min"] == 525


def test_fluxo_dia_rodizio_e_exportacoes():
    rf = client.get("/api/fluxo/modelo_G/dia/2026-12-21")
    assert rf.status_code == 200
    dados_f = rf.json()
    assert len(dados_f["linhas_tecnicas"]) == 20
    assert len(dados_f["serie_15m"]) > 0

    rrod = client.get("/api/fluxo/modelo_G/rodizio")
    assert rrod.status_code == 200
    assert rrod.json()["num_semanas"] == 7

    rpdf = client.get("/api/exportar/modelo_G/pdf")
    assert rpdf.status_code == 200
    assert rpdf.content[:5] == b"%PDF-"

    rxls = client.get("/api/exportar/modelo_G/excel")
    assert rxls.status_code == 200
    assert len(rxls.content) > 2000
