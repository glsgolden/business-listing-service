from typing import Any

import httpx

from app.services.adapters.base import PlatformAdapter

BING_API_BASE = "https://ssl.bing.com/webmaster/api.svc"

NAME_MAX_LEN = 100
DESCRIPTION_MAX_LEN = 750


class BingAdapter(PlatformAdapter):
    """
    Bing Places doesn't offer a real-time per-location write API for most
    accounts — pushes are typically done via a bulk CSV/spreadsheet feed.
    This adapter builds the row payload; `push` submits it via the feed
    endpoint and the result is processed asynchronously by Bing (can take
    hours, not seconds).
    """

    platform_name = "bing"

    def transform_payload(self, business_data: dict[str, Any], fields_to_sync: list[str]) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        basic = business_data.get("basic_info", {})

        if "basic_info" in fields_to_sync and basic:
            if "display_name" in basic:
                payload["BusinessName"] = basic["display_name"][:NAME_MAX_LEN]
            if "description_short" in basic:
                payload["Description"] = basic["description_short"][:DESCRIPTION_MAX_LEN]
            if "primary_phone" in basic:
                payload["PhoneNumber"] = basic["primary_phone"]
            if "address_line1" in basic:
                payload["AddressLine1"] = basic["address_line1"]
            if "city" in basic:
                payload["City"] = basic["city"]
            if "state" in basic:
                payload["State"] = basic["state"]
            if "postal_code" in basic:
                payload["Zip"] = basic["postal_code"]

        hours = business_data.get("hours")
        if "hours" in fields_to_sync and hours:
            payload["Hours"] = [
                {
                    "Day": h["day"].capitalize(),
                    "Open": h.get("open_time", "")[:5] if not h.get("is_closed") else None,
                    "Close": h.get("close_time", "")[:5] if not h.get("is_closed") else None,
                }
                for h in hours
            ]

        return payload

    def validate_payload(self, payload: dict[str, Any]) -> None:
        name = payload.get("BusinessName")
        if name and len(name) > NAME_MAX_LEN:
            raise ValueError(f"Bing business name exceeds {NAME_MAX_LEN} chars")

    async def push(self, location_id: str, access_token: str, payload: dict[str, Any]) -> dict[str, Any]:
        """`access_token` here is the Bing Places API key, `location_id` the listing ID."""
        self.validate_payload(payload)
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{BING_API_BASE}/SubmitFeed",
                params={"apikey": access_token},
                json={"ListingId": location_id, **payload},
            )
            resp.raise_for_status()
            return {"status": "submitted", "note": "Bing processes feed updates asynchronously", "raw": resp.text}
