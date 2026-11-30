"""Turns a spoken/typed intention into a structured, executable civic plan."""
import re

from ..config import Settings
from ..schemas import CompiledIntent, Location
from . import llm

CATEGORIES: dict[str, dict] = {
    'streetlight': {
        'keywords': ['streetlight', 'street light', 'street-light', 'lamp', 'lamppost', 'light pole', 'light'],
        'title': 'Repair broken streetlight',
        'description': 'Streetlight not functioning',
        'outcome': 'Streetlight working at night',
        'department': 'Electrical Maintenance Division',
        'sla_hours': 72,
    },
    'pothole': {
        'keywords': ['pothole', 'pot hole', 'crater', 'road damage', 'broken road', 'damaged road'],
        'title': 'Fix pothole',
        'description': 'Pothole on the road surface',
        'outcome': 'Road surface repaired and level',
        'department': 'Roads & Infrastructure',
        'sla_hours': 120,
    },
    'garbage': {
        'keywords': ['garbage', 'trash', 'waste', 'rubbish', 'dump', 'litter', 'debris'],
        'title': 'Clear garbage pile',
        'description': 'Uncollected garbage accumulating',
        'outcome': 'Area cleared and regular collection resumed',
        'department': 'Solid Waste Management',
        'sla_hours': 48,
    },
    'water_leak': {
        'keywords': ['leak', 'leaking', 'burst', 'pipe', 'water main', 'water supply'],
        'title': 'Fix water leak',
        'description': 'Water pipeline leaking',
        'outcome': 'Leak sealed and water supply normal',
        'department': 'Water Supply & Sewerage Board',
        'sla_hours': 48,
    },
    'drainage': {
        'keywords': ['drain', 'sewage', 'sewer', 'overflow', 'clogged', 'waterlogging', 'flooding', 'manhole'],
        'title': 'Clear blocked drain',
        'description': 'Drain blocked or overflowing',
        'outcome': 'Drain flowing freely with no overflow',
        'department': 'Storm Water Drains',
        'sla_hours': 72,
    },
    'other': {
        'keywords': [],
        'title': 'Resolve civic issue',
        'description': 'Civic issue reported by a resident',
        'outcome': 'Issue resolved and verified on site',
        'department': 'Municipal Corporation',
        'sla_hours': 96,
    },
}

_NUMBERS = {
    'a': 1, 'an': 1, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
    'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12, 'fifteen': 15, 'twenty': 20,
    'thirty': 30, 'few': 3, 'several': 4, 'couple of': 2,
}
_DURATION = re.compile(
    r'\b(\d+|' + '|'.join(sorted(map(re.escape, _NUMBERS), key=len, reverse=True)) + r')\s+(hour|day|week|month)s?\b'
)
_LOCATION = re.compile(
    r'\b(near|opposite|outside|in front of|behind|next to|beside|at|on)\s+((?:the\s+|my\s+|our\s+)?[^.,;!?]{3,80})',
    re.IGNORECASE,
)
_LOCATION_STOP = re.compile(r'\s+(?:that|which|who|where|has|have|is|was|for|since|and|but|it)\b.*$', re.IGNORECASE)
_NOT_PLACES = ('night', 'all', 'least', 'the moment', 'times', 'once', 'time', 'first', 'last', 'my request', 'it')
_PHOTO_WORDS = ('photo', 'picture', 'image', 'pic ', 'attached', 'snapshot')


def detect_category(text: str) -> str:
    low = text.lower()
    best, best_score = 'other', 0
    for name, spec in CATEGORIES.items():
        score = sum(2 if ' ' in k else 1 for k in spec['keywords'] if k in low)
        if score > best_score:
            best, best_score = name, score
    return best


def parse_duration(text: str) -> str | None:
    match = _DURATION.search(text.lower())
    if not match:
        return None
    raw, unit = match.groups()
    count = int(raw) if raw.isdigit() else _NUMBERS[raw]
    return f'{count} {unit}{"s" if count != 1 else ""}'


def parse_location(text: str) -> str | None:
    for match in _LOCATION.finditer(text):
        prep, rest = match.group(1), _LOCATION_STOP.sub('', match.group(2)).strip()
        if not rest or rest.lower().startswith(_NOT_PLACES) or len(rest) < 3:
            continue
        return f'{prep.capitalize()} {rest}'
    return None


def apply_category(intent: CompiledIntent, category: str) -> None:
    spec = CATEGORIES.get(category, CATEGORIES['other'])
    intent.category = category if category in CATEGORIES else 'other'
    intent.department = spec['department']
    intent.sla_hours = spec['sla_hours']


def compile_rules(text: str) -> CompiledIntent:
    category = detect_category(text)
    spec = CATEGORIES[category]
    landmark = parse_location(text)
    duration = parse_duration(text)
    has_photo = any(w in text.lower() for w in _PHOTO_WORDS)
    missing = ([] if landmark else ['location']) + ([] if has_photo else ['initial_photograph'])
    confidence = 0.55 + (0.2 if category != 'other' else 0) + (0.12 if landmark else 0) + (0.08 if duration else 0)
    intent = CompiledIntent(
        title=spec['title'],
        description=spec['description'],
        location=Location(landmark=landmark),
        duration=duration or 'Not specified',
        desired_outcome=spec['outcome'],
        evidence_requirements=['initial_photograph', 'location_confirmation', 'post_repair_verification'],
        execution_steps=[
            'collect_information', 'draft_complaint', 'obtain_approval', 'submit_complaint',
            'monitor_status', 'verify_resolution_with_evidence', 'follow_up_until_verified',
        ],
        success_conditions=['authority_marks_resolved', 'evidence_check_passes', 'citizen_confirms_on_site'],
        confidence=round(min(confidence, 0.95), 2),
        missing_information=missing,
        compiled_by='rules',
    )
    apply_category(intent, category)
    return intent


_SYSTEM = (
    'You turn a citizen\'s spoken civic complaint into structured JSON. Never invent facts that are not in the text. '
    'Never claim the issue is resolved.'
)


def compile_llm(settings: Settings, text: str) -> CompiledIntent | None:
    prompt = (
        'Return only a JSON object with keys: '
        'category (one of: ' + ', '.join(CATEGORIES) + '), title (short imperative, e.g. "Fix pothole"), '
        'description (one sentence), severity (low|medium|high), duration (e.g. "5 days" or null), '
        'landmark (location phrase as said, or null), desired_outcome (what "fixed" looks like), '
        'photo_mentioned (true if the citizen says they have a photo). '
        f'Citizen said: """{text}"""'
    )
    try:
        parsed = llm.chat_json(settings, [{'role': 'system', 'content': _SYSTEM}, {'role': 'user', 'content': prompt}])
    except llm.LLMUnavailable:
        return None

    result = compile_rules(text).model_copy(deep=True)
    category = str(parsed.get('category') or result.category)
    apply_category(result, category)
    for key in ('title', 'description', 'desired_outcome'):
        if isinstance(parsed.get(key), str) and parsed[key].strip():
            setattr(result, key, parsed[key].strip())
    if parsed.get('severity') in ('low', 'medium', 'high'):
        result.severity = parsed['severity']
    if isinstance(parsed.get('duration'), str) and parsed['duration'].strip():
        result.duration = parsed['duration'].strip()
    if isinstance(parsed.get('landmark'), str) and parsed['landmark'].strip():
        result.location.landmark = parsed['landmark'].strip()
    has_photo = bool(parsed.get('photo_mentioned')) or 'initial_photograph' not in result.missing_information
    result.missing_information = ([] if result.location.is_known else ['location']) + ([] if has_photo else ['initial_photograph'])
    result.confidence = 0.95 if not result.missing_information else 0.85
    result.compiled_by = f'nrouter:{settings.nrouter_model}'
    return result


def compile_intent(settings: Settings, text: str) -> CompiledIntent:
    return compile_llm(settings, text) or compile_rules(text)
