"""Drafts the letters ProofLoop sends on the citizen's behalf (LLM when configured, templates otherwise)."""
from ..config import Settings
from ..schemas import CompiledIntent
from . import clock, llm

_SYSTEM = (
    'You write short, formal, factual letters from a citizen to an Indian municipal department. '
    'Use only the facts provided. No placeholders, no markdown, at most 170 words.'
)


def _where(intent: CompiledIntent) -> str:
    loc = intent.location
    parts = [p for p in (loc.landmark, loc.address) if p]
    if loc.latitude is not None and loc.longitude is not None:
        parts.append(f'GPS {loc.latitude:.5f}, {loc.longitude:.5f}')
    return ' · '.join(parts) or 'the location shared in this report'


def _date(value: str | None) -> str:
    return clock.parse(value).strftime('%d %b %Y') if value else 'recently'


def _try_llm(settings: Settings, instruction: str) -> str | None:
    try:
        return llm.chat(settings, [{'role': 'system', 'content': _SYSTEM}, {'role': 'user', 'content': instruction}])
    except llm.LLMUnavailable:
        return None


def complaint(settings: Settings, intent: CompiledIntent, transcript: str) -> str:
    facts = (
        f'Department: {intent.department}. Issue: {intent.description}. Location: {_where(intent)}. '
        f'Duration: {intent.duration}. Desired outcome: {intent.desired_outcome}. Citizen words: "{transcript}"'
    )
    if text := _try_llm(settings, 'Write a complaint letter. Facts: ' + facts):
        return text
    return (
        f'To: {intent.department}, {settings.city} Municipal Corporation\n'
        f'Subject: {intent.title} ({intent.location.landmark or intent.location.address or "location attached"})\n\n'
        f'I am reporting the following issue: {intent.description.rstrip(".")}.\n'
        f'Location: {_where(intent)}.\n'
        f'The problem has persisted for {intent.duration or "several days"}.\n\n'
        f'Requested outcome: {intent.desired_outcome}.\n\n'
        'A photograph of the current condition is attached. Please acknowledge this complaint with a reference '
        'number and an expected resolution date. When the work is marked complete, I will check it on site and '
        'reply with photographic confirmation.\n\n'
        f'Sincerely,\n{settings.profile_name} (filed via ProofLoop)'
    )


def reopening(settings: Settings, intent: CompiledIntent, reference: str | None, resolved_at: str | None,
              observations: list[str]) -> str:
    findings = '; '.join(observations) or 'the reported problem is still present'
    facts = (
        f'Complaint {reference} ({intent.title}, {_where(intent)}) was marked resolved on {_date(resolved_at)}. '
        f'Independent checks found: {findings}. The citizen confirms the issue persists.'
    )
    if text := _try_llm(settings, 'Write a request to reopen the complaint. Facts: ' + facts):
        return text
    bullet_list = '\n'.join(f'  • {o}' for o in observations) or '  • The reported problem is still present.'
    return (
        f'To: {intent.department}\n'
        f'Subject: Request to reopen complaint {reference}: {intent.title}\n\n'
        f'Complaint {reference} was marked resolved on {_date(resolved_at)}. The resolution could not be verified:\n'
        f'{bullet_list}\n\n'
        'I have checked the site and the issue persists. Please reopen the complaint, complete the work, and '
        'attach a clear photograph that shows the repair (for lighting faults, taken after dark).\n\n'
        f'Sincerely,\n{settings.profile_name} (filed via ProofLoop)'
    )


def escalation(settings: Settings, intent: CompiledIntent, reference: str | None, due_at: str | None) -> str:
    facts = (
        f'Complaint {reference} ({intent.title}, {_where(intent)}) passed its service deadline of {_date(due_at)} '
        f'({intent.sla_hours} hours) without resolution. Escalate to the zonal commissioner.'
    )
    if text := _try_llm(settings, 'Write an escalation letter. Facts: ' + facts):
        return text
    return (
        f'To: Zonal Commissioner, {settings.city} Municipal Corporation\n'
        f'Subject: Escalation of overdue complaint {reference}: {intent.title}\n\n'
        f'Complaint {reference}, filed with {intent.department}, has passed its {intent.sla_hours}-hour service '
        f'deadline ({_date(due_at)}) without resolution. The issue remains unresolved.\nLocation: {_where(intent)}.\n\n'
        'I request your intervention and a firm resolution date.\n\n'
        f'Sincerely,\n{settings.profile_name} (filed via ProofLoop)'
    )
