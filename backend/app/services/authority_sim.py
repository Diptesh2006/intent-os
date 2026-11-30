"""Simulated municipal authority. Defines which authority events exist, when they are valid,
and which bundled photo the 'authority' attaches when it marks a case resolved."""
from ..workflow.states import State

EVENTS: dict[str, dict] = {
    'assign': {
        'from': {State.ACKNOWLEDGED},
        'event_type': 'CREW_ASSIGNED',
        'note': 'Field crew assigned to the complaint',
    },
    'false_resolution': {
        'from': {State.ACKNOWLEDGED, State.IN_PROGRESS},
        'event_type': 'AUTHORITY_MARKED_RESOLVED',
        'note': 'Authority closed the complaint with a resolution photo',
    },
    'final_repair': {
        'from': {State.IN_PROGRESS, State.REOPEN_REQUESTED},
        'event_type': 'AUTHORITY_MARKED_REPAIRED',
        'note': 'Authority reports the repair is complete, with a new photo',
    },
}

# Photo the authority submits, by category and event.
RESOLUTION_PHOTOS: dict[str, dict[str, str]] = {
    'streetlight': {'false_resolution': 'streetlight-resolution-dark.png', 'final_repair': 'streetlight-repaired.png'},
    'pothole': {'false_resolution': 'resolution-unclear.png', 'final_repair': 'pothole-repaired.png'},
    'garbage': {'false_resolution': 'garbage-resolution-partial.png', 'final_repair': 'garbage-cleared.png'},
    'water_leak': {'false_resolution': 'resolution-unclear.png', 'final_repair': 'water-leak-fixed.png'},
}
DEFAULT_PHOTOS = {'false_resolution': 'resolution-unclear.png', 'final_repair': 'generic-resolved.png'}


def available_events(state: State) -> list[str]:
    return [name for name, spec in EVENTS.items() if state in spec['from']]


def resolution_photo(category: str, event_name: str) -> str:
    return RESOLUTION_PHOTOS.get(category, DEFAULT_PHOTOS).get(event_name, DEFAULT_PHOTOS[event_name])
