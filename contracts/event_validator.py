import json

from pathlib import Path
from jsonschema import validate
from jsonschema.exceptions import ValidationError


CONTRACT_FILE = Path(__file__).resolve().parent / "event_contacts.json"


with open(CONTRACT_FILE, "r", encoding="utf-8") as file:
    EVENT_CONTRACTS = json.load(file)


def validate_contract(event, topic):

    schema = EVENT_CONTRACTS.get(topic)

    if schema is None:
        raise ValueError(
            f"Kontrak event tidak ditemukan: {topic}"
        )

    try:

        validate(
            instance=event,
            schema=schema
        )

    except ValidationError as error:

        raise ValueError(
            f"Validasi event gagal pada {topic}: {error.message}"
        ) from error

    return True