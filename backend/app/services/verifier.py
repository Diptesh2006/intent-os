"""The proof check: does the evidence actually show the issue was fixed?

Order of precedence:
1. A vision model through NRouter, when NROUTER_API_KEY is set.
2. Precomputed verdicts for the bundled demo images (so the demo works offline).
3. INCONCLUSIVE: the citizen's on-site confirmation decides.
"""
import base64
from dataclasses import dataclass, field

from ..config import Settings
from . import llm, storage


@dataclass
class Photo:
    role: str  # before | resolution | after
    evidence_id: str
    data: bytes
    asset: str | None = None


@dataclass
class Verdict:
    verdict: str  # VERIFIED | UNVERIFIED | INCONCLUSIVE
    confidence: float
    observations: list[str]
    reasons: list[str]
    recommended_action: str  # CLOSE | REQUEST_REOPENING | ASK_CITIZEN
    provider: str
    evidence_ids: list[str] = field(default_factory=list)


FIXTURES: dict[str, dict] = {
    'streetlight-resolution-dark.png': {
        'verdict': 'UNVERIFIED', 'confidence': 0.87,
        'observations': [
            'Authority photo is heavily underexposed; the lamp head is not visible',
            'No illuminated light source is detected anywhere in the frame',
            'Pole and surroundings cannot be matched to the citizen\'s original photo',
        ],
        'reasons': ['The resolution photo cannot show that the streetlight works after dark'],
        'recommended_action': 'REQUEST_REOPENING',
    },
    'streetlight-repaired.png': {
        'verdict': 'VERIFIED', 'confidence': 0.93,
        'observations': [
            'Lamp is clearly illuminated in a night-time photo',
            'Road surface below the pole is lit',
            'Pole position and background match the original report',
        ],
        'reasons': ['The evidence shows the streetlight working after dark at the reported location'],
        'recommended_action': 'CLOSE',
    },
    'resolution-unclear.png': {
        'verdict': 'UNVERIFIED', 'confidence': 0.81,
        'observations': [
            'Authority photo is too dark and blurred to show the site',
            'No feature in the photo matches the citizen\'s original report',
        ],
        'reasons': ['The resolution photo does not show the reported issue being fixed'],
        'recommended_action': 'REQUEST_REOPENING',
    },
    'pothole-repaired.png': {
        'verdict': 'VERIFIED', 'confidence': 0.9,
        'observations': ['A fresh asphalt patch covers the area of the original pothole', 'Kerb and markings match the original photo'],
        'reasons': ['The pothole has been filled and the surface is level'],
        'recommended_action': 'CLOSE',
    },
    'garbage-resolution-partial.png': {
        'verdict': 'UNVERIFIED', 'confidence': 0.84,
        'observations': [
            'Main pile reduced, but scattered waste remains along the kerb',
            'Overflowing bags are still visible beside the wall',
        ],
        'reasons': ['The area has been only partly cleared'],
        'recommended_action': 'REQUEST_REOPENING',
    },
    'garbage-cleared.png': {
        'verdict': 'VERIFIED', 'confidence': 0.9,
        'observations': ['Kerb and wall area are clear of waste', 'Same wall and kerb as the original photo'],
        'reasons': ['The garbage has been fully removed'],
        'recommended_action': 'CLOSE',
    },
    'water-leak-fixed.png': {
        'verdict': 'VERIFIED', 'confidence': 0.88,
        'observations': ['No standing water or spray around the pipe joint', 'Pipe joint is visibly clamped'],
        'reasons': ['The leak has been sealed'],
        'recommended_action': 'CLOSE',
    },
    'generic-resolved.png': {
        'verdict': 'INCONCLUSIVE', 'confidence': 0.5,
        'observations': ['The photo shows work at the site but cannot confirm the outcome'],
        'reasons': ['Citizen confirmation is needed to close this case'],
        'recommended_action': 'ASK_CITIZEN',
    },
}


def _vision(settings: Settings, category: str, desired_outcome: str, photos: list[Photo]) -> Verdict | None:
    content: list[dict] = [{
        'type': 'text',
        'text': (
            f'A citizen reported a civic issue (category: {category}). Desired outcome: "{desired_outcome}". '
            'The images are labelled BEFORE (citizen report), RESOLUTION (photo the authority submitted when it marked '
            'the case resolved) and, if present, AFTER (citizen follow-up). Decide whether the evidence proves the '
            'desired outcome was achieved at the same place. Be sceptical: dark, blurry, unrelated or reused photos '
            'are not proof. Return only JSON: {"verdict": "VERIFIED"|"UNVERIFIED"|"INCONCLUSIVE", "confidence": 0-1, '
            '"observations": [short factual strings], "reasons": [short strings], '
            '"recommended_action": "CLOSE"|"REQUEST_REOPENING"|"ASK_CITIZEN"}'
        ),
    }]
    for photo in photos:
        jpeg = storage.thumbnail_jpeg(photo.data)
        if not jpeg:
            continue
        content.append({'type': 'text', 'text': photo.role.upper()})
        content.append({'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode()}})
    try:
        raw = llm.chat_json(settings, [{'role': 'user', 'content': content}], model=settings.nrouter_vision_model)
        verdict = str(raw.get('verdict', '')).upper()
        if verdict not in ('VERIFIED', 'UNVERIFIED', 'INCONCLUSIVE'):
            return None
        action = str(raw.get('recommended_action', '')).upper()
        return Verdict(
            verdict=verdict,
            confidence=max(0.0, min(1.0, float(raw.get('confidence', 0.5)))),
            observations=[str(o) for o in raw.get('observations', [])][:6],
            reasons=[str(r) for r in raw.get('reasons', [])][:4],
            recommended_action=action if action in ('CLOSE', 'REQUEST_REOPENING', 'ASK_CITIZEN') else 'ASK_CITIZEN',
            provider=f'nrouter:{settings.nrouter_vision_model}',
        )
    except (llm.LLMUnavailable, TypeError, ValueError):
        return None


def check(settings: Settings, category: str, desired_outcome: str, photos: list[Photo]) -> Verdict:
    ids = [p.evidence_id for p in photos]
    # Bundled demo photos always use their stored verdicts, so the scripted demo is identical with or without keys.
    # The most recent photo after the citizen's report decides the fixture.
    latest = next((p for p in reversed(photos) if p.role != 'before'), None)
    if latest and latest.asset in FIXTURES:
        return Verdict(**FIXTURES[latest.asset], provider='proofloop-offline-fixtures', evidence_ids=ids)
    if settings.llm_enabled and (result := _vision(settings, category, desired_outcome, photos)):
        result.evidence_ids = ids
        return result
    for photo in reversed(photos):
        if photo.role != 'before' and photo.asset in FIXTURES:
            return Verdict(**FIXTURES[photo.asset], provider='proofloop-offline-fixtures', evidence_ids=ids)
    return Verdict(
        verdict='INCONCLUSIVE', confidence=0.5,
        observations=['Automated visual check is unavailable for this evidence in offline mode'],
        reasons=['The citizen\'s on-site confirmation decides the outcome'],
        recommended_action='ASK_CITIZEN', provider='proofloop-offline', evidence_ids=ids,
    )
