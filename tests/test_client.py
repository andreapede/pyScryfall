import pytest
import requests_mock
import re
from pyscryfall import __version__
from pyscryfall.client import PyScryfallClient, ScryfallError
from pyscryfall.models import Format, Rarity

@pytest.fixture
def client():
    return PyScryfallClient()


def test_required_headers_on_search_and_sets(client):
    with requests_mock.Mocker() as m:
        m.get(re.compile("https://api.scryfall.com/cards/search"),
              json={"data": [], "has_more": False})
        m.get("https://api.scryfall.com/sets", json={"data": []})

        client.search_cards(set_code="neo")
        client.get_sets()

        for request in m.request_history:
            assert request.headers["Accept"] == "application/json"
            assert request.headers["User-Agent"] == (
                f"pyscryfall/{__version__} (Python CLI/GUI client for the Scryfall API)"
            )


def test_search_cards_query_construction(client):
    with requests_mock.Mocker() as m:
        m.get(re.compile("https://api.scryfall.com/cards/search"), json={"data": [], "has_more": False})
        
        client.search_cards(set_code="neo", format_name=Format.PAUPER)
        
        history = m.request_history
        assert len(history) == 1
        qs = history[0].qs
        assert qs['q'] == ['f:pauper e:neo']

def test_search_cards_with_spaces_in_set(client):
    with requests_mock.Mocker() as m:
        m.get(re.compile("https://api.scryfall.com/cards/search"), json={"data": [], "has_more": False})
        
        client.search_cards(set_code="Kamigawa: Neon Dynasty")
        
        history = m.request_history
        qs = history[0].qs
        # Note: requests-mock might be lowercasing, or something else. 
        # Scryfall is case-insensitive anyway.
        assert qs['q'][0].lower() == 'e:"kamigawa: neon dynasty"'

def test_search_cards_pagination(client):
    with requests_mock.Mocker() as m:
        # Page 1
        m.get(
            "https://api.scryfall.com/cards/search",
            json={
                "object": "list",
                "total_cards": 2,
                "has_more": True,
                "next_page": "https://api.scryfall.com/cards/search?page=2",
                "data": [{"name": "Card 1"}]
            }
        )
        # Page 2
        m.get(
            "https://api.scryfall.com/cards/search?page=2",
            json={
                "object": "list",
                "total_cards": 2,
                "has_more": False,
                "data": [{"name": "Card 2"}]
            }
        )
        
        # Note: explicit set_code is needed to form query, otherwise it raises error
        cards = client.search_cards(set_code="neo")
        
        assert len(cards) == 2
        assert cards[0]['name'] == "Card 1"
        assert cards[1]['name'] == "Card 2"
        assert all(request.headers["Accept"] == "application/json"
                   for request in m.request_history)

def test_api_error(client):
    with requests_mock.Mocker() as m:
        m.get(re.compile("https://api.scryfall.com/cards/search"), status_code=404, json={"details": "Not Found"})
        
        with pytest.raises(ScryfallError) as excinfo:
            client.search_cards(set_code="invalid")
        
        assert "Not Found" in str(excinfo.value)

def test_verbose_mode_configuration():
    """Verbose mode: DEBUG logs with a clean format, urllib3 silenced."""
    import logging
    root = logging.getLogger()
    saved_handlers = root.handlers[:]
    saved_level = root.level
    saved_client = logging.getLogger("pyscryfall.client").level
    saved_urllib3 = logging.getLogger("urllib3").level
    try:
        # Simulate a fresh CLI process: basicConfig is a no-op when the
        # root logger already has handlers (pytest adds some).
        root.handlers = []
        PyScryfallClient(verbose=True)
        assert logging.getLogger("pyscryfall.client").level == logging.DEBUG
        assert logging.getLogger("urllib3").level == logging.WARNING
        assert root.level == logging.DEBUG
        # basicConfig installed exactly one handler with the clean format
        assert len(root.handlers) == 1
        formatter = root.handlers[0].formatter
        assert formatter is not None and formatter._fmt == "%(levelname)-7s %(message)s"
    finally:
        root.handlers = saved_handlers
        root.setLevel(saved_level)
        logging.getLogger("pyscryfall.client").setLevel(saved_client)
        logging.getLogger("urllib3").setLevel(saved_urllib3)

def test_get_sets_logs_count(client, caplog):
    import logging
    with requests_mock.Mocker() as m:
        m.get("https://api.scryfall.com/sets",
              json={"data": [{"code": "neo"}, {"code": "sld"}]})
        with caplog.at_level(logging.INFO, logger="pyscryfall.client"):
            sets = client.get_sets()
    assert len(sets) == 2
    assert any("2 sets" in r.message for r in caplog.records)
