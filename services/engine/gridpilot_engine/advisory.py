"""Grounded multilingual advisory service (EN / HI / KN / MR) with numeric firewall."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Callable, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .evidence_pack import EvidencePack, VerificationResult, verify_advisory_numbers

SupportedLocale = Literal["en", "hi", "kn", "mr"]
ProvenanceMode = Literal["GEMINI_GROUNDED", "OFFLINE_TEMPLATE"]
SUPPORTED_LOCALES: tuple[SupportedLocale, ...] = ("en", "hi", "kn", "mr")


class PrioritizedAction(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str
    detail: str
    estimated_impact_label: str
    effort: Literal["low", "medium", "high"]


class AdvisoryBrief(BaseModel):
    """Structured, firewall-verified multilingual advisory memo."""

    model_config = ConfigDict(frozen=True)

    brief_id: str
    pack_id: str
    pack_hash: str
    language: SupportedLocale
    headline: str
    summary: str
    prioritized_actions: tuple[PrioritizedAction, ...]
    warnings: tuple[str, ...]
    provenance_mode: ProvenanceMode
    firewall_status: VerificationResult
    firewall_fallback_used: bool
    attempts_used: int = Field(..., ge=1)
    created_at: str


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _combined_text(
    headline: str,
    summary: str,
    actions: list[PrioritizedAction] | tuple[PrioritizedAction, ...],
    warnings: list[str] | tuple[str, ...],
) -> str:
    parts = [headline, summary]
    for a in actions:
        parts.extend([a.title, a.detail, a.estimated_impact_label])
    parts.extend(warnings)
    return "\n".join(parts)


def _fmt_num(val: float, digits: int = 2) -> str:
    if digits == 0:
        return f"{val:.0f}"
    return f"{val:.{digits}f}".rstrip("0").rstrip(".")


def _build_warnings(pack: EvidencePack, lang: SupportedLocale) -> list[str]:
    warnings: list[str] = []
    if pack.placeholder_warning:
        msg = {
            "en": "Placeholder sample tariff pack in use — figures are synthetic test values, not real DISCOM billing rates.",
            "hi": "यह प्लेसहोल्डर सैंपल टैरिफ पैक है — ये आंकड़े वास्तविक DISCOM बिलिंग दरें नहीं हैं।",
            "kn": "ಇದು ಮಾದರಿ (ಪ್ಲೇಸ್‌ಹೋಲ್ಡರ್) ಟ್ಯಾರಿಫ್ ಪ್ಯಾಕ್ ಆಗಿದೆ — ಇವು ನೈಜ DISCOM ಬಿಲ್ಲಿಂಗ್ ದರಗಳಲ್ಲ.",
            "mr": "हा प्लेसहोल्डर सॅम्पल टॅरिफ पॅक आहे — ही आकडेवारी प्रत्यक्ष DISCOM बिलिंग दर नाही.",
        }[lang]
        warnings.append(msg)

    if pack.solar_roi and pack.solar_roi.policy_effective_until:
        exp = pack.solar_roi.policy_effective_until
        status = pack.solar_roi.policy_application_status or "unknown"
        msg = {
            "en": f"Solar subsidy policy status: {status} (effective until {exp}). Compare unsubsidized vs subsidized payback.",
            "hi": f"सोलर सब्सिडी नीति स्थिति: {status} (प्रभावी तिथि {exp} तक)। बिना सब्सिडी और सब्सिडी वाले पेबैक की तुलना करें।",
            "kn": f"ಸೌರ ಸಬ್ಸಿಡಿ ನೀತಿ ಸ್ಥಿತಿ: {status} (ಕೊನೆಯ ದಿನಾಂಕ {exp}). ಸಬ್ಸಿಡಿ ರಹಿತ ಮತ್ತು ಸಬ್ಸಿಡಿ ಸಹಿತ ಪೇಬ್ಯಾಕ್ ಹೋಲಿಸಿ.",
            "mr": f"सोलर सबसिडी धोरण स्थिती: {status} (अंतिम तारीख {exp}). सबसिडीशिवाय व सबसिडीसह पेबॅकची तुलना करा.",
        }[lang]
        warnings.append(msg)
    return warnings


def build_offline_template(pack: EvidencePack, lang: SupportedLocale) -> tuple[str, str, list[PrioritizedAction], list[str]]:
    """Generate a deterministic, factually grounded memo in en/hi/kn/mr using ONLY EvidencePack values."""
    total_bill = _fmt_num(pack.bill.total_bill, 2)
    billed_kwh = _fmt_num(pack.bill.billed_kwh, 2)
    marginal_rate = _fmt_num(pack.bill.marginal_rate_per_kwh, 2)
    effective_rate = _fmt_num(pack.bill.effective_rate_per_kwh, 2)

    tod_savings = _fmt_num(pack.tod_optimization.estimated_savings, 2) if pack.tod_optimization else None
    solar_sub_pb = (
        _fmt_num(pack.solar_roi.subsidized["base"].simple_payback_years, 2)
        if pack.solar_roi and pack.solar_roi.subsidized["base"].simple_payback_years is not None
        else None
    )
    solar_unsub_pb = (
        _fmt_num(pack.solar_roi.unsubsidized["base"].simple_payback_years, 2)
        if pack.solar_roi and pack.solar_roi.unsubsidized["base"].simple_payback_years is not None
        else None
    )
    solar_kw = _fmt_num(pack.solar_roi.system_size_kw, 2) if pack.solar_roi else None
    top_anom = pack.anomalies.findings[0] if (pack.anomalies and pack.anomalies.findings) else None

    warnings = _build_warnings(pack, lang)
    actions: list[PrioritizedAction] = []

    if lang == "hi":
        headline = f"मासिक ऊर्जा सार: ₹{total_bill} ({billed_kwh} kWh)"
        summary = (
            f"इस अवधि में आपकी बिल की गई खपत {billed_kwh} kWh है और कुल अनुमानित बिल ₹{total_bill} है। "
            f"आपकी मार्जिनल दर ₹{marginal_rate}/kWh और प्रभावी दर ₹{effective_rate}/kWh है।"
        )
        if top_anom:
            lo = _fmt_num(top_anom.estimated_monthly_rupee_impact.low, 2)
            hi = _fmt_num(top_anom.estimated_monthly_rupee_impact.high, 2)
            actions.append(
                PrioritizedAction(
                    title=top_anom.title,
                    detail=f"विंडो {top_anom.evidence_window} में आधार {_fmt_num(top_anom.baseline_value, 2)} बनाम अवलोकित {_fmt_num(top_anom.observed_value, 2)} {top_anom.unit}।",
                    estimated_impact_label=f"₹{lo}–₹{hi}/माह (अनुमान)",
                    effort="low",
                )
            )
        if tod_savings is not None:
            actions.append(
                PrioritizedAction(
                    title="फ्लेक्सिबल लोड को ऑफ-पीक समय में शिफ्ट करें",
                    detail=f"ToD शेड्यूलिंग से प्रतिदिन ₹{tod_savings} तक की बचत हो सकती है।",
                    estimated_impact_label=f"₹{tod_savings}/दिन",
                    effort="low",
                )
            )
        if solar_kw is not None and solar_sub_pb is not None and solar_unsub_pb is not None:
            actions.append(
                PrioritizedAction(
                    title=f"{solar_kw} kW रूफटॉप सोलर विकल्प की समीक्षा करें",
                    detail=f"सब्सिडी के साथ पेबैक {solar_sub_pb} वर्ष और बिना सब्सिडी {solar_unsub_pb} वर्ष अनुमानित है।",
                    estimated_impact_label=f"{solar_sub_pb} / {solar_unsub_pb} वर्ष पेबैक",
                    effort="high",
                )
            )
    elif lang == "kn":
        headline = f"ಮಾಸಿಕ ವಿದ್ಯುತ್ ಸಾರಾಂಶ: ₹{total_bill} ({billed_kwh} kWh)"
        summary = (
            f"ಈ ಅವಧಿಯಲ್ಲಿ ನಿಮ್ಮ ಬಳಕೆ {billed_kwh} kWh ಮತ್ತು ಒಟ್ಟು ಬಿಲ್ ₹{total_bill} ಆಗಿದೆ. "
            f"ಮಾರ್ಜಿನಲ್ ದರ ₹{marginal_rate}/kWh ಮತ್ತು ಪರಿಣಾಮಕಾರಿ ದರ ₹{effective_rate}/kWh ಆಗಿದೆ."
        )
        if top_anom:
            lo = _fmt_num(top_anom.estimated_monthly_rupee_impact.low, 2)
            hi = _fmt_num(top_anom.estimated_monthly_rupee_impact.high, 2)
            actions.append(
                PrioritizedAction(
                    title=top_anom.title,
                    detail=f"ಸಮಯ {top_anom.evidence_window}: ಮೂಲ {_fmt_num(top_anom.baseline_value, 2)}, ಗಮನಿಸಿದ {_fmt_num(top_anom.observed_value, 2)} {top_anom.unit}.",
                    estimated_impact_label=f"₹{lo}–₹{hi}/ತಿಂಗಳು (ಅಂದಾಜು)",
                    effort="low",
                )
            )
        if tod_savings is not None:
            actions.append(
                PrioritizedAction(
                    title="ಲೋಡ್‌ಗಳನ್ನು ಆಫ್-ಪೀಕ್ ಸಮಯಕ್ಕೆ ಬದಲಾಯಿಸಿ",
                    detail=f"ToD ವೇಳಾಪಟ್ಟಿಯಿಂದ ದಿನಕ್ಕೆ ₹{tod_savings} ಉಳಿತಾಯ ಸಾಧ್ಯ.",
                    estimated_impact_label=f"₹{tod_savings}/ದಿನ",
                    effort="low",
                )
            )
        if solar_kw is not None and solar_sub_pb is not None and solar_unsub_pb is not None:
            actions.append(
                PrioritizedAction(
                    title=f"{solar_kw} kW ರೂಫ್‌ಟಾಪ್ ಸೋಲಾರ್ ಮೌಲ್ಯಮಾಪನ ಮಾಡಿ",
                    detail=f"ಸಬ್ಸಿಡಿಯೊಂದಿಗೆ ಪೇಬ್ಯಾಕ್ {solar_sub_pb} ವರ್ಷ, ಸಬ್ಸಿಡಿ ರಹಿತ {solar_unsub_pb} ವರ್ಷ.",
                    estimated_impact_label=f"{solar_sub_pb} / {solar_unsub_pb} ವರ್ಷ",
                    effort="high",
                )
            )
    elif lang == "mr":
        headline = f"मासिक वीज सारांश: ₹{total_bill} ({billed_kwh} kWh)"
        summary = (
            f"या कालावधीत तुमचा वीज वापर {billed_kwh} kWh आणि एकूण बिल ₹{total_bill} आहे. "
            f"मार्जिनल दर ₹{marginal_rate}/kWh आणि प्रभावी दर ₹{effective_rate}/kWh आहे."
        )
        if top_anom:
            lo = _fmt_num(top_anom.estimated_monthly_rupee_impact.low, 2)
            hi = _fmt_num(top_anom.estimated_monthly_rupee_impact.high, 2)
            actions.append(
                PrioritizedAction(
                    title=top_anom.title,
                    detail=f"कालावधी {top_anom.evidence_window}: बेसलाइन {_fmt_num(top_anom.baseline_value, 2)}, नोंदवलेले {_fmt_num(top_anom.observed_value, 2)} {top_anom.unit}.",
                    estimated_impact_label=f"₹{lo}–₹{hi}/महिना (अंदाज)",
                    effort="low",
                )
            )
        if tod_savings is not None:
            actions.append(
                PrioritizedAction(
                    title="लवचिक लोड ऑफ-पीक वेळेवर हलवा",
                    detail=f"ToD नियोजनातून दररोज ₹{tod_savings} वाचू शकतात.",
                    estimated_impact_label=f"₹{tod_savings}/दिवस",
                    effort="low",
                )
            )
        if solar_kw is not None and solar_sub_pb is not None and solar_unsub_pb is not None:
            actions.append(
                PrioritizedAction(
                    title=f"{solar_kw} kW रूफटॉप सोलर पर्यायाचा विचार करा",
                    detail=f"सबसिडीसह पेबॅक {solar_sub_pb} वर्षे आणि सबसिडीशिवाय {solar_unsub_pb} वर्षे.",
                    estimated_impact_label=f"{solar_sub_pb} / {solar_unsub_pb} वर्षे",
                    effort="high",
                )
            )
    else:
        headline = f"Monthly Energy Brief: ₹{total_bill} ({billed_kwh} kWh)"
        summary = (
            f"Billed consumption is {billed_kwh} kWh with a total bill of ₹{total_bill}. "
            f"Marginal rate is ₹{marginal_rate}/kWh and effective rate is ₹{effective_rate}/kWh."
        )
        if top_anom:
            lo = _fmt_num(top_anom.estimated_monthly_rupee_impact.low, 2)
            hi = _fmt_num(top_anom.estimated_monthly_rupee_impact.high, 2)
            actions.append(
                PrioritizedAction(
                    title=top_anom.title,
                    detail=f"Window {top_anom.evidence_window}: baseline {_fmt_num(top_anom.baseline_value, 2)} vs observed {_fmt_num(top_anom.observed_value, 2)} {top_anom.unit}.",
                    estimated_impact_label=f"₹{lo}–₹{hi}/mo (ESTIMATE)",
                    effort="low",
                )
            )
        if tod_savings is not None:
            actions.append(
                PrioritizedAction(
                    title="Shift flexible appliances to off-peak ToD windows",
                    detail=f"Optimized load scheduling saves ₹{tod_savings} per day without reducing total energy.",
                    estimated_impact_label=f"₹{tod_savings}/day",
                    effort="low",
                )
            )
        if solar_kw is not None and solar_sub_pb is not None and solar_unsub_pb is not None:
            actions.append(
                PrioritizedAction(
                    title=f"Evaluate {solar_kw} kW rooftop solar option",
                    detail=f"Base simple payback is {solar_sub_pb} years subsidized vs {solar_unsub_pb} years unsubsidized.",
                    estimated_impact_label=f"{solar_sub_pb} / {solar_unsub_pb} yr payback",
                    effort="high",
                )
            )

    if not actions:
        actions.append(
            PrioritizedAction(
                title="Monitor monthly slab threshold" if lang == "en" else f"₹{marginal_rate}/kWh",
                detail=f"Current billed consumption is {billed_kwh} kWh at marginal rate ₹{marginal_rate}/kWh.",
                estimated_impact_label=f"₹{total_bill}",
                effort="low",
            )
        )

    return headline, summary, actions, warnings


def _call_gemini(
    prompt: str,
    *,
    api_key: str,
    model_name: str,
) -> str:
    """Invoke optional google-genai SDK only when explicitly configured."""
    from google import genai  # type: ignore[import-not-found]

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
    )
    return response.text or ""


def _parse_llm_json(raw_text: str) -> dict[str, Any] | None:
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    return data


def _build_llm_prompt(
    pack: EvidencePack,
    lang: SupportedLocale,
    feedback_tokens: tuple[str, ...] = (),
) -> str:
    lang_names = {"en": "English", "hi": "Hindi (Devanagari)", "kn": "Kannada", "mr": "Marathi (Devanagari)"}
    feedback = ""
    if feedback_tokens:
        feedback = (
            f"\nPREVIOUS ATTEMPT REJECTED BY NUMERIC FIREWALL. "
            f"Remove or fix these ungrounded numbers: {list(feedback_tokens)}.\n"
        )
    return (
        f"You are GridPilot's grounded energy advisor. Write ONLY in {lang_names[lang]}.\n"
        "STRICT RULES:\n"
        "1. Every single number you write MUST come from ALLOWED_NUMBERS below (or be an ISO date/clock time/list bullet).\n"
        "2. Do NOT compute new percentages, annualizations, or estimates.\n"
        "3. Return ONLY valid JSON with keys: headline (str), summary (str), "
        "prioritized_actions (list of {title, detail, estimated_impact_label, effort: low|medium|high}).\n"
        f"{feedback}"
        f"ALLOWED_NUMBERS: {list(pack.allowed_numbers)}\n"
        f"EVIDENCE_PACK_BILL: {pack.bill.model_dump_json(exclude={'provenance'})}\n"
        f"EVIDENCE_PACK_ANOMALIES: {pack.anomalies.model_dump_json(exclude={'provenance'}) if pack.anomalies else 'null'}\n"
        f"EVIDENCE_PACK_TOD: {pack.tod_optimization.model_dump_json(exclude={'provenance', 'baseline_hourly_kwh', 'optimized_hourly_kwh'}) if pack.tod_optimization else 'null'}\n"
        f"EVIDENCE_PACK_SOLAR: {pack.solar_roi.model_dump_json(exclude={'provenance'}) if pack.solar_roi else 'null'}\n"
    )


def generate_advisory_brief(
    pack: EvidencePack,
    *,
    language: SupportedLocale = "en",
    force_offline: bool = False,
    llm_caller: Callable[[str], str] | None = None,
) -> AdvisoryBrief:
    """Generate, firewall-verify, and return a grounded AdvisoryBrief.

    - Uses `GEMINI_API_KEY` and `GEMINI_MODEL` (or optional injected `llm_caller` for tests)
      when `force_offline` is False.
    - Retries up to 2 times (3 total attempts) feeding back exact ungrounded_tokens.
    - Falls back cleanly to deterministic offline templates with `firewall_fallback_used=True`.
    """
    if language not in SUPPORTED_LOCALES:
        raise ValueError(f"Unsupported language '{language}'; expected one of {SUPPORTED_LOCALES}")

    warnings = _build_warnings(pack, language)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    can_call_llm = (not force_offline) and (llm_caller is not None or bool(api_key))
    if can_call_llm:
        feedback: tuple[str, ...] = ()
        for attempt in range(1, 4):
            prompt = _build_llm_prompt(pack, language, feedback_tokens=feedback)
            try:
                raw = llm_caller(prompt) if llm_caller is not None else _call_gemini(prompt, api_key=api_key, model_name=model_name)
            except Exception:
                # Optional SDK missing or runtime network error -> fall back cleanly
                break

            parsed = _parse_llm_json(raw)
            if parsed is None:
                feedback = ("invalid_json_output",)
                continue

            try:
                headline = str(parsed["headline"])
                summary = str(parsed["summary"])
                actions = [PrioritizedAction.model_validate(a) for a in parsed.get("prioritized_actions", [])]
            except Exception:
                feedback = ("invalid_schema_output",)
                continue

            combined = _combined_text(headline, summary, actions, warnings)
            fw = verify_advisory_numbers(combined, pack)
            if fw.passed:
                return AdvisoryBrief(
                    brief_id=f"brief-{uuid4().hex[:12]}",
                    pack_id=pack.pack_id,
                    pack_hash=pack.pack_hash,
                    language=language,
                    headline=headline,
                    summary=summary,
                    prioritized_actions=tuple(actions),
                    warnings=tuple(warnings),
                    provenance_mode="GEMINI_GROUNDED",
                    firewall_status=fw,
                    firewall_fallback_used=False,
                    attempts_used=attempt,
                    created_at=_utc_now_iso(),
                )
            feedback = fw.ungrounded_tokens

    # Deterministic offline fallback (also used when GEMINI_API_KEY is unset or SDK absent)
    headline, summary, actions, offline_warnings = build_offline_template(pack, language)
    combined = _combined_text(headline, summary, actions, offline_warnings)
    fw_offline = verify_advisory_numbers(combined, pack)

    return AdvisoryBrief(
        brief_id=f"brief-{uuid4().hex[:12]}",
        pack_id=pack.pack_id,
        pack_hash=pack.pack_hash,
        language=language,
        headline=headline,
        summary=summary,
        prioritized_actions=tuple(actions),
        warnings=tuple(offline_warnings),
        provenance_mode="OFFLINE_TEMPLATE",
        firewall_status=fw_offline,
        firewall_fallback_used=True,
        attempts_used=3 if can_call_llm else 1,
        created_at=_utc_now_iso(),
    )
