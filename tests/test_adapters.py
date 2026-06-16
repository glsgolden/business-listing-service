import pytest

from app.services.adapters.google_adapter import GoogleAdapter
from app.services.adapters.meta_adapter import MetaAdapter
from app.services.adapters.bing_adapter import BingAdapter


SAMPLE_DATA = {
    "basic_info": {
        "display_name": "Sharma Electronics",
        "description_short": "Best electronics shop",
        "description_long": "We sell quality electronics since 1995.",
        "primary_phone": "+919876543210",
        "address_line1": "12 MG Road",
        "city": "Bengaluru",
        "state": "Karnataka",
        "postal_code": "560001",
        "country": "IN",
    },
    "hours": [
        {"day": "monday", "is_closed": False, "open_time": "09:00", "close_time": "18:00"},
        {"day": "sunday", "is_closed": True},
    ],
    "categories": ["electronics_store", "home_appliances_store"],
}


class TestGoogleAdapter:
    def test_basic_info_transform(self):
        adapter = GoogleAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["basic_info"])
        assert payload["title"] == "Sharma Electronics"
        assert payload["phoneNumbers"]["primaryPhone"] == "+919876543210"
        assert "storefrontAddress" in payload

    def test_hours_transform_skips_closed_days(self):
        adapter = GoogleAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["hours"])
        periods = payload["regularHours"]["periods"]
        days = [p["openDay"] for p in periods]
        assert "MONDAY" in days
        assert "SUNDAY" not in days

    def test_categories_transform(self):
        adapter = GoogleAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["categories"])
        assert payload["categories"]["primaryCategory"]["name"] == "electronics_store"

    def test_title_max_len_validation(self):
        adapter = GoogleAdapter()
        with pytest.raises(ValueError, match="title"):
            adapter.validate_payload({"title": "x" * 59})


class TestMetaAdapter:
    def test_basic_info_transform(self):
        adapter = MetaAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["basic_info"])
        assert payload["name"] == "Sharma Electronics"
        assert payload["about"] == "Best electronics shop"
        assert payload["phone"] == "+919876543210"

    def test_hours_format(self):
        adapter = MetaAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["hours"])
        assert "mon_1_open" in payload["hours"]
        assert "sun_1_open" not in payload["hours"]

    def test_name_max_len_validation(self):
        adapter = MetaAdapter()
        with pytest.raises(ValueError, match="name"):
            adapter.validate_payload({"name": "x" * 76})


class TestBingAdapter:
    def test_basic_info_transform(self):
        adapter = BingAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["basic_info"])
        assert payload["BusinessName"] == "Sharma Electronics"
        assert payload["City"] == "Bengaluru"

    def test_hours_transform(self):
        adapter = BingAdapter()
        payload = adapter.transform_payload(SAMPLE_DATA, ["hours"])
        assert isinstance(payload["Hours"], list)
        days = [h["Day"] for h in payload["Hours"]]
        assert "Monday" in days
