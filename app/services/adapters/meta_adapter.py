from typing import Any

import httpx

from app.services.adapters.base import PlatformAdapter

META_API_BASE = "https://graph.facebook.com/v19.0"

NAME_MAX_LEN = 75
ABOUT_MAX_LEN = 255

_DAY_MAP = {
    "monday": "mon", "tuesday": "tue", "wednesday": "wed",
    "thursday": "thu", "friday": "fri", "saturday": "sat", "sunday": "sun",
}


class MetaAdapter(PlatformAdapter):
    platform_name = "meta"

    def transform_payload(self, business_data: dict[str, Any], fields_to_sync: list[str]) -> dict[str, Any]:
        payload: dict[str, Any] = {}

        basic = business_data.get("basic_info", {})
        if "basic_info" in fields_to_sync and basic:
            if "display_name" in basic:
                payload["name"] = basic["display_name"][:NAME_MAX_LEN]
            if "description_short" in basic:
                payload["about"] = basic["description_short"][:ABOUT_MAX_LEN]
            if "primary_phone" in basic:
                payload["phone"] = basic["primary_phone"]
            if "website_url" in basic:
                payload["website"] = basic["website_url"]

        hours = business_data.get("hours")
        if "hours" in fields_to_sync and hours:
            hours_payload = {}
            for h in hours:
                if h.get("is_closed"):
                    continue
                day_key = _DAY_MAP[h["day"]]
                hours_payload[f"{day_key}_1_open"] = _fmt_time(h.get("open_time"))
                hours_payload[f"{day_key}_1_close"] = _fmt_time(h.get("close_time"))
            payload["hours"] = hours_payload

        return payload

    def validate_payload(self, payload: dict[str, Any]) -> None:
        name = payload.get("name")
        if name and len(name) > NAME_MAX_LEN:
            raise ValueError(f"Meta page name exceeds {NAME_MAX_LEN} chars")
        about = payload.get("about")
        if about and len(about) > ABOUT_MAX_LEN:
            raise ValueError(f"Meta 'about' exceeds {ABOUT_MAX_LEN} chars")

    async def push(self, location_id: str, access_token: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.validate_payload(payload)
        url = f"{META_API_BASE}/{location_id}"
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, data={**payload, "access_token": access_token})
            resp.raise_for_status()
            return resp.json()


def _fmt_time(t: str | None) -> str:
    """Meta expects 'HHMM' with no colon."""
    if not t:
        return "0000"
    return t.replace(":", "")[:4]
