from typing import Any

import httpx

from app.services.adapters.base import PlatformAdapter

GOOGLE_API_BASE = "https://mybusinessbusinessinformation.googleapis.com/v1"

# Hard limits per Google Business Profile API
TITLE_MAX_LEN = 58
DESCRIPTION_MAX_LEN = 1500
MAX_CATEGORIES = 10

_DAY_MAP = {
    "monday": "MONDAY", "tuesday": "TUESDAY", "wednesday": "WEDNESDAY",
    "thursday": "THURSDAY", "friday": "FRIDAY", "saturday": "SATURDAY", "sunday": "SUNDAY",
}


class GoogleAdapter(PlatformAdapter):
    platform_name = "google"

    def transform_payload(self, business_data: dict[str, Any], fields_to_sync: list[str]) -> dict[str, Any]:
        payload: dict[str, Any] = {}

        basic = business_data.get("basic_info", {})
        if "basic_info" in fields_to_sync and basic:
            if "display_name" in basic:
                payload["title"] = basic["display_name"][:TITLE_MAX_LEN]
            if "primary_phone" in basic:
                payload["phoneNumbers"] = {"primaryPhone": basic["primary_phone"]}
            if "description_long" in basic:
                payload["profile"] = {"description": basic["description_long"][:DESCRIPTION_MAX_LEN]}
            address_fields = ["address_line1", "address_line2", "city", "state", "postal_code"]
            if any(f in basic for f in address_fields):
                payload["storefrontAddress"] = {
                    "addressLines": [
                        v for v in (basic.get("address_line1"), basic.get("address_line2")) if v
                    ],
                    "locality": basic.get("city"),
                    "administrativeArea": basic.get("state"),
                    "postalCode": basic.get("postal_code"),
                    "regionCode": basic.get("country", "IN"),
                }

        hours = business_data.get("hours")
        if "hours" in fields_to_sync and hours:
            periods = []
            for h in hours:
                if h.get("is_closed"):
                    continue
                periods.append(
                    {
                        "openDay": _DAY_MAP[h["day"]],
                        "openTime": _fmt_time(h.get("open_time")),
                        "closeDay": _DAY_MAP[h["day"]],
                        "closeTime": _fmt_time(h.get("close_time")),
                    }
                )
            payload["regularHours"] = {"periods": periods}

        categories = business_data.get("categories")
        if "categories" in fields_to_sync and categories:
            cats = categories[:MAX_CATEGORIES]
            payload["categories"] = {
                "primaryCategory": {"name": cats[0]} if cats else None,
                "additionalCategories": [{"name": c} for c in cats[1:]],
            }

        return payload

    def validate_payload(self, payload: dict[str, Any]) -> None:
        title = payload.get("title")
        if title and len(title) > TITLE_MAX_LEN:
            raise ValueError(f"Google title exceeds {TITLE_MAX_LEN} chars")
        description = payload.get("profile", {}).get("description")
        if description and len(description) > DESCRIPTION_MAX_LEN:
            raise ValueError(f"Google description exceeds {DESCRIPTION_MAX_LEN} chars")

    async def push(self, location_id: str, access_token: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.validate_payload(payload)
        update_mask = ",".join(payload.keys())
        url = f"{GOOGLE_API_BASE}/{location_id}"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.patch(
                url,
                params={"updateMask": update_mask},
                json=payload,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            return resp.json()


def _fmt_time(t: str | None) -> str:
    """Google expects 'HH:MM' 24h format."""
    if not t:
        return "00:00"
    return t[:5]
