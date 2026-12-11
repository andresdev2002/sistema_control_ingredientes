"""Las respuestas devuelven el nombre de cada usuario junto a su id, para que el frontend
no tenga que pedir GET /usuarios (solo LIDER puede). Datos prefijados con TEST-."""


def _preparar_formato_completo(client, lider_headers, operario_headers, calidad_headers, material):
    resp = client.post(
        "/api/recepciones",
        json={
            "codigo_sap": material.codigo_sap,
            "lote_sap": "TEST-LOTE-NOM",
            "lote_proveedor": "TEST-PROV-NOM",
            "fecha_vencimiento": "2099-01-01",
            "cantidad_recibida": "10.00",
            "codigo_barras": "TEST-CB-NOM-1",
        },
        headers=lider_headers,
    )
    assert resp.status_code == 201

    resp = client.post(
        "/api/ordenes-produccion",
        json={"codigo_orden": "TEST-OP-NOM-1", "turno_apertura": "1"},
        headers=lider_headers,
    )
    assert resp.status_code == 201
    orden_id = resp.json()["id"]

    resp = client.post(
        "/api/consumos",
        json={"orden_produccion_id": orden_id, "codigo_barras": "TEST-CB-NOM-1", "peso_capturado": "2.00", "turno": "1"},
        headers=operario_headers,
    )
    assert resp.status_code == 201

    resp = client.patch(f"/api/ordenes-produccion/{orden_id}", json={"estado": "CERRADA"}, headers=lider_headers)
    assert resp.status_code == 200

    resp = client.post("/api/formatos", json={"orden_produccion_id": orden_id}, headers=lider_headers)
    assert resp.status_code == 201
    formato_id = resp.json()["id"]
    assert client.post(f"/api/formatos/{formato_id}/firmar-lider", headers=lider_headers).status_code == 200
    assert client.post(f"/api/formatos/{formato_id}/firmar-calidad", headers=calidad_headers).status_code == 200
    return orden_id, formato_id


def test_respuestas_incluyen_nombres_de_usuario(
    client, lider, operario, calidad, lider_headers, operario_headers, calidad_headers, material
):
    orden_id, formato_id = _preparar_formato_completo(
        client, lider_headers, operario_headers, calidad_headers, material
    )

    recepciones = client.get("/api/recepciones", headers=operario_headers).json()
    recepcion = next(r for r in recepciones if r["codigo_barras"] == "TEST-CB-NOM-1")
    assert recepcion["usuario_nombre"] == lider.nombre

    orden = client.get(f"/api/ordenes-produccion/{orden_id}", headers=calidad_headers).json()
    assert orden["usuario_apertura_id"] == lider.id
    assert orden["usuario_apertura_nombre"] == lider.nombre

    consumos = client.get(f"/api/consumos?orden_produccion_id={orden_id}", headers=calidad_headers).json()
    assert len(consumos) == 1
    assert consumos[0]["usuario_id"] == operario.id
    assert consumos[0]["usuario_nombre"] == operario.nombre

    formato = client.get(f"/api/formatos/{formato_id}", headers=operario_headers).json()
    assert formato["generado_por_nombre"] == lider.nombre
    assert formato["lider_nombre"] == lider.nombre
    assert formato["calidad_id"] == calidad.id
    assert formato["calidad_nombre"] == calidad.nombre


def test_formato_sin_firmas_devuelve_nombres_nulos(client, lider, lider_headers, operario_headers, material):
    client.post(
        "/api/recepciones",
        json={
            "codigo_sap": material.codigo_sap,
            "lote_sap": "TEST-LOTE-NOM2",
            "lote_proveedor": "TEST-PROV-NOM2",
            "fecha_vencimiento": "2099-01-01",
            "cantidad_recibida": "5.00",
            "codigo_barras": "TEST-CB-NOM-2",
        },
        headers=lider_headers,
    )
    orden_id = client.post(
        "/api/ordenes-produccion",
        json={"codigo_orden": "TEST-OP-NOM-2", "turno_apertura": "2"},
        headers=lider_headers,
    ).json()["id"]
    client.post(
        "/api/consumos",
        json={"orden_produccion_id": orden_id, "codigo_barras": "TEST-CB-NOM-2", "peso_capturado": "1.00", "turno": "2"},
        headers=operario_headers,
    )
    client.patch(f"/api/ordenes-produccion/{orden_id}", json={"estado": "CERRADA"}, headers=lider_headers)
    formato = client.post("/api/formatos", json={"orden_produccion_id": orden_id}, headers=lider_headers).json()

    assert formato["generado_por_nombre"] == lider.nombre
    assert formato["lider_id"] is None
    assert formato["lider_nombre"] is None
    assert formato["calidad_nombre"] is None
