"""Offline-safe HTML (print-ready PDF) and Markdown report exporters for EvidencePacks."""

from __future__ import annotations

import html

from .advisory import AdvisoryBrief, SupportedLocale
from .evidence_pack import EvidencePack


def render_markdown_report(
    pack: EvidencePack,
    *,
    brief: AdvisoryBrief | None = None,
    lang: SupportedLocale = "en",
) -> str:
    """Render a complete, provenance-tagged Markdown savings report."""
    lines: list[str] = [
        f"# GridPilot Savings Report (`{pack.pack_id}`)",
        "",
        f"- **Pack Hash (SHA-256):** `{pack.pack_hash}`",
        f"- **Language:** `{lang}`",
        f"- **Placeholder Sample Data:** `{pack.placeholder_warning}`",
        "",
    ]

    if pack.placeholder_warning:
        lines.extend(
            [
                "> **WARNING:** Active tariff pack is flagged `isPlaceholderSample: true` (synthetic fixture, not a real utility rate).",
                "",
            ]
        )
    if pack.solar_roi and pack.solar_roi.policy_effective_until:
        lines.extend(
            [
                f"> **POLICY WARNING:** Subsidy status `{pack.solar_roi.policy_application_status}` "
                f"(effective until `{pack.solar_roi.policy_effective_until}`). {pack.solar_roi.policy_risk_note or ''}",
                "",
            ]
        )

    b = pack.bill
    bill_src_tag = "ESTIMATE" if b.is_placeholder_sample else "VERIFIED"
    lines.extend(
        [
            "## 1. Bill Breakdown & Slabs",
            "",
            f"- **Billed Consumption:** `{b.billed_kwh}` kWh `[USER_INPUT]`",
            f"- **Energy Charge:** `₹{b.energy_charge}` `[COMPUTED]`",
            f"- **Fixed Charge:** `₹{b.fixed_charge}` `[COMPUTED]`",
            f"- **Fuel Adjustment:** `₹{b.fuel_adjustment_charge}` `[COMPUTED]`",
            *(
                [f"- **FPPCA Charge:** `₹{b.fppca_charge}` `[COMPUTED]`"]
                if b.fppca_charge > 0
                else []
            ),
            *(
                [f"- **True-Up Charge:** `₹{b.true_up_charge}` `[COMPUTED]`"]
                if b.true_up_charge > 0
                else []
            ),
            f"- **Power Factor Threshold:** `{b.power_factor_threshold}` lag `[{bill_src_tag}]`",
            f"- **Tax:** `₹{b.tax_amount}` `[COMPUTED]`",
            f"- **Total Bill:** `₹{b.total_bill}` `[COMPUTED]` *(tariff source: `{bill_src_tag}`)*",
            f"- **Marginal / Effective Rate:** `₹{b.marginal_rate_per_kwh}` / `₹{b.effective_rate_per_kwh}` per kWh `[COMPUTED]`",
            *([f"- **Tariff Notes:** {b.tariff_notes}"] if b.tariff_notes else []),
            *([f"- **Subsidy Program Note:** {b.subsidy_program_note}"] if b.subsidy_program_note else []),
            "",
            "| Slab Range (kWh) | Rate (₹/kWh) | Allocated (kWh) | Charge (₹) | Tag |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
    )
    for s in b.slab_breakdown:
        rng = f"{s.lower_kwh}–{s.upper_kwh}" if s.upper_kwh is not None else f"{s.lower_kwh}+"
        lines.append(f"| {rng} | {s.rate_per_kwh} | {s.allocated_kwh} | {s.charge} | `COMPUTED` |")

    if pack.anomalies and pack.anomalies.findings:
        lines.extend(["", "## 2. Anomaly Findings", ""])
        for f in pack.anomalies.findings:
            imp = f.estimated_monthly_rupee_impact
            lines.append(
                f"- **[{f.severity.upper()}] {f.title}** — {f.explanation} "
                f"Impact: `₹{imp.low}–₹{imp.high}/mo` `[ESTIMATE]` (`{f.formula_id}`)"
            )

    if pack.tod_optimization:
        t = pack.tod_optimization
        lines.extend(
            [
                "",
                "## 3. Time-of-Day Load-Shift Savings",
                "",
                f"- **Total Energy (Conserved):** `{t.total_energy_kwh}` kWh `[COMPUTED]`",
                f"- **Baseline Cost:** `₹{t.baseline_cost}` `[COMPUTED]`",
                f"- **Optimized Cost:** `₹{t.optimized_cost}` `[COMPUTED]`",
                f"- **Estimated Daily Savings:** `₹{t.estimated_savings}` `[COMPUTED]`",
            ]
        )

    if pack.solar_roi:
        sr = pack.solar_roi
        lines.extend(
            [
                "",
                "## 4. Rooftop Solar + Battery ROI (Dual View)",
                "",
                f"- **System Size:** `{sr.system_size_kw}` kW `[{ 'COMPUTED' if sr.auto_sized else 'USER_INPUT' }]`",
                f"- **ToD Energy Multiplier Applied:** `{sr.tod_energy_multiplier_applied}` `[COMPUTED]`",
                "",
                "| Mode | Band | Net Capex (₹) | Subsidy (₹) | Payback (yr) | 10-Yr Net Savings (₹) | Tag |",
                "| --- | --- | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for mode_label, mapping in (("Unsubsidized", sr.unsubsidized), ("Subsidized", sr.subsidized)):
            for band in ("conservative", "base", "optimistic"):
                sc = mapping[band]  # type: ignore[index]
                pb = "N/A" if sc.simple_payback_years is None else str(sc.simple_payback_years)
                lines.append(
                    f"| {mode_label} | {band} | {sc.net_capex} | {sc.subsidy_amount} | {pb} | {sc.net_savings_10y} | `ESTIMATE` |"
                )

    if brief is not None:
        fw = brief.firewall_status
        lines.extend(
            [
                "",
                f"## 5. Advisory Brief (`{brief.language}`, `{brief.provenance_mode}`)",
                "",
                f"- **Firewall:** `{'PASS' if fw.passed else 'BLOCKED'}` (`{fw.checked_count}` tokens checked, fallback=`{brief.firewall_fallback_used}`)",
                "",
                f"### {brief.headline}",
                "",
                brief.summary,
                "",
            ]
        )
        for idx, act in enumerate(brief.prioritized_actions, start=1):
            lines.append(f"{idx}. **{act.title}** ({act.effort}) — {act.detail} *{act.estimated_impact_label}*")

    return "\n".join(lines) + "\n"


def render_html_report(
    pack: EvidencePack,
    *,
    brief: AdvisoryBrief | None = None,
    lang: SupportedLocale = "en",
) -> str:
    """Render a self-contained, offline-safe printable HTML report (zero external CDNs)."""
    e = html.escape
    b = pack.bill
    bill_src_tag = "ESTIMATE" if b.is_placeholder_sample else "VERIFIED"

    warning_blocks = ""
    if pack.placeholder_warning:
        warning_blocks += (
            '<div class="warn"><strong>Placeholder Tariff Warning:</strong> '
            "Active rates use <code>isPlaceholderSample: true</code> synthetic packs — not real DISCOM rates.</div>"
        )
    if pack.solar_roi and pack.solar_roi.policy_effective_until:
        warning_blocks += (
            f'<div class="warn"><strong>Subsidy Policy Warning:</strong> Status '
            f"<code>{e(pack.solar_roi.policy_application_status or 'unknown')}</code> "
            f"(effective until {e(pack.solar_roi.policy_effective_until)}). "
            f"{e(pack.solar_roi.policy_risk_note or '')}</div>"
        )

    slab_rows = "".join(
        f"<tr><td>{e(f'{s.lower_kwh}–{s.upper_kwh}' if s.upper_kwh is not None else f'{s.lower_kwh}+')}</td>"
        f"<td class='num'>₹{s.rate_per_kwh}</td>"
        f"<td class='num'>{s.allocated_kwh}</td>"
        f"<td class='num'>₹{s.charge}</td>"
        f"<td><span class='tag computed'>COMPUTED</span></td></tr>"
        for s in b.slab_breakdown
    )

    anom_html = ""
    if pack.anomalies and pack.anomalies.findings:
        items = "".join(
            f"<li><strong>[{e(f.severity.upper())}] {e(f.title)}</strong> — {e(f.explanation)} "
            f"<span class='mono'>₹{f.estimated_monthly_rupee_impact.low}–₹{f.estimated_monthly_rupee_impact.high}/mo</span> "
            f"<span class='tag estimate'>ESTIMATE</span></li>"
            for f in pack.anomalies.findings
        )
        anom_html = f"<section><h2>2. Anomaly Findings</h2><ul>{items}</ul></section>"

    tod_html = ""
    if pack.tod_optimization:
        t = pack.tod_optimization
        tod_html = (
            "<section><h2>3. Time-of-Day Load-Shift Savings</h2>"
            "<table><tbody>"
            f"<tr><td>Total Energy (Conserved)</td><td class='num'>{t.total_energy_kwh} kWh</td><td><span class='tag computed'>COMPUTED</span></td></tr>"
            f"<tr><td>Baseline Cost</td><td class='num'>₹{t.baseline_cost}</td><td><span class='tag computed'>COMPUTED</span></td></tr>"
            f"<tr><td>Optimized Cost</td><td class='num'>₹{t.optimized_cost}</td><td><span class='tag computed'>COMPUTED</span></td></tr>"
            f"<tr><td><strong>Estimated Daily Savings</strong></td><td class='num'><strong>₹{t.estimated_savings}</strong></td><td><span class='tag computed'>COMPUTED</span></td></tr>"
            "</tbody></table></section>"
        )

    solar_html = ""
    if pack.solar_roi:
        sr = pack.solar_roi
        rows = ""
        for mode_label, mapping in (("Unsubsidized", sr.unsubsidized), ("Subsidized", sr.subsidized)):
            for band in ("conservative", "base", "optimistic"):
                sc = mapping[band]  # type: ignore[index]
                pb = "N/A" if sc.simple_payback_years is None else f"{sc.simple_payback_years}"
                rows += (
                    f"<tr><td>{mode_label}</td><td>{band}</td>"
                    f"<td class='num'>₹{sc.net_capex}</td>"
                    f"<td class='num'>₹{sc.subsidy_amount}</td>"
                    f"<td class='num'>{pb} yr</td>"
                    f"<td class='num'>₹{sc.net_savings_10y}</td>"
                    f"<td><span class='tag estimate'>ESTIMATE</span></td></tr>"
                )
        solar_html = (
            "<section><h2>4. Rooftop Solar + Battery ROI (Dual View)</h2>"
            f"<p>System Size: <strong>{sr.system_size_kw} kW</strong> "
            f"<span class='tag {'computed' if sr.auto_sized else 'user'}'>{'COMPUTED' if sr.auto_sized else 'USER_INPUT'}</span> · "
            f"ToD Energy Multiplier: <strong>{sr.tod_energy_multiplier_applied}</strong> "
            "<span class='tag computed'>COMPUTED</span></p>"
            "<table><thead><tr><th>Mode</th><th>Band</th><th>Net Capex</th><th>Subsidy</th>"
            "<th>Payback</th><th>10-Yr Net</th><th>Tag</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></section>"
        )

    brief_html = ""
    if brief is not None:
        fw = brief.firewall_status
        acts = "".join(
            f"<li><strong>{e(a.title)}</strong> ({e(a.effort)}) — {e(a.detail)} "
            f"<em>{e(a.estimated_impact_label)}</em></li>"
            for a in brief.prioritized_actions
        )
        brief_html = (
            f"<section><h2>5. Advisory Brief ({e(brief.language.upper())} · {e(brief.provenance_mode)})</h2>"
            f"<p><span class='tag {'verified' if fw.passed else 'estimate'}'>FIREWALL {'PASS' if fw.passed else 'BLOCKED'}</span> "
            f"Checked: {fw.checked_count} tokens · Attempts: {brief.attempts_used} · Fallback: {brief.firewall_fallback_used}</p>"
            f"<h3>{e(brief.headline)}</h3><p>{e(brief.summary)}</p><ol>{acts}</ol></section>"
        )

    return f"""<!doctype html>
<html lang="{e(lang)}">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>GridPilot Savings Report — {e(pack.pack_id)}</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; color: #0f172a; background: #fff; margin: 0; padding: 24px; line-height: 1.45; }}
  .wrap {{ max-width: 920px; margin: 0 auto; }}
  header {{ border-bottom: 2px solid #0f172a; padding-bottom: 12px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; }}
  h1 {{ margin: 0; font-size: 22px; }}
  h2 {{ font-size: 15px; margin: 20px 0 8px; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; }}
  h3 {{ font-size: 14px; margin: 10px 0 4px; }}
  .meta {{ font-size: 11px; color: #475569; font-family: ui-monospace, SFMono-Regular, monospace; }}
  .warn {{ background: #fffbeb; border: 1px solid #f59e0b; border-left: 4px solid #d97706; padding: 10px 12px; font-size: 12px; margin: 10px 0; border-radius: 4px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin: 8px 0; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; font-family: ui-monospace, SFMono-Regular, monospace; }}
  .tag {{ display: inline-block; font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 3px; border: 1px solid; letter-spacing: 0.04em; }}
  .computed {{ background: #ecfeff; color: #0e7490; border-color: #67e8f9; }}
  .verified {{ background: #ecfdf5; color: #047857; border-color: #6ee7b7; }}
  .estimate {{ background: #fffbeb; color: #b45309; border-color: #fcd34d; }}
  .user {{ background: #f1f5f9; color: #334155; border-color: #cbd5e1; }}
  .print-btn {{ background: #0f172a; color: #fff; border: 0; padding: 6px 12px; border-radius: 4px; cursor: pointer; font-size: 12px; }}
  @media print {{ .no-print {{ display: none !important; }} body {{ padding: 0; }} section {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>GridPilot — Savings Report</h1>
      <div class="meta">Pack: {e(pack.pack_id)} · SHA-256: {e(pack.pack_hash[:24])}… · Lang: {e(lang)}</div>
    </div>
    <button class="print-btn no-print" onclick="window.print()">Print / Save as PDF</button>
  </header>
  {warning_blocks}
  <section>
    <h2>1. Bill Breakdown &amp; Slabs</h2>
    <p>Billed: <strong>{b.billed_kwh} kWh</strong> <span class="tag user">USER_INPUT</span> ·
       Total Bill: <strong>₹{b.total_bill}</strong> <span class="tag computed">COMPUTED</span> ·
       Tariff: <span class="tag {'estimate' if bill_src_tag == 'ESTIMATE' else 'verified'}">{bill_src_tag}</span> ·
       PF Threshold: <strong>{b.power_factor_threshold}</strong> lag ·
       Marginal/Effective: ₹{b.marginal_rate_per_kwh} / ₹{b.effective_rate_per_kwh} per kWh <span class="tag computed">COMPUTED</span></p>
    {f'<p class="meta">FPPCA: ₹{b.fppca_charge} · True-Up: ₹{b.true_up_charge}</p>' if (b.fppca_charge > 0 or b.true_up_charge > 0) else ''}
    {f'<div class="warn">{e(b.tariff_notes)}</div>' if b.tariff_notes else ''}
    {f'<div class="warn">{e(b.subsidy_program_note)}</div>' if b.subsidy_program_note else ''}
    <table>
      <thead><tr><th>Slab (kWh)</th><th>Rate</th><th>Allocated kWh</th><th>Charge</th><th>Tag</th></tr></thead>
      <tbody>{slab_rows}</tbody>
    </table>
  </section>
  {anom_html}
  {tod_html}
  {solar_html}
  {brief_html}
</div>
</body>
</html>"""
