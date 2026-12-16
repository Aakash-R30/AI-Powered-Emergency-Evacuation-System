def test_websocket_connection_and_ping_pong(client):
    with client.websocket_connect("/ws/1") as ws:
        welcome = ws.receive_json()
        assert welcome["event"] == "connected"
        assert welcome["building_id"] == 1
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["event"] == "pong"
