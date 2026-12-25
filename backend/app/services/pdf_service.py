"""Lay out the evaluation as a PDF: interpretation first, then intervals and logs.

``report["page"]`` holds what the workspace shows, so the page and the PDF agree.
Reports sent without it still print, using the calculated intervals alone.
"""
from html import escape
from io import BytesIO
from math import isfinite, log10

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (Flowable, KeepTogether, LongTable, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

INK, MUTED, RULE, BRAND = (colors.HexColor(c) for c in ("#17262b", "#5a6b70", "#d3dcde", "#15584e"))
LIGHTS = {"green": ("Trust", colors.HexColor("#2fa879")), "yellow": ("Check", colors.HexColor("#e5a823")),
          "red": ("Don't trust", colors.HexColor("#d9534f"))}
WIDTH = A4[0] - 84


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def percent(value):
    return "N/A" if not number(value) else f"{value:.0%}"


def length(value, unit):
    return "N/A" if not number(value) else f"{value:.1f} {unit or '?'}"


class LogPlot(Flowable):
    """GR, resistivity, density with neutron, porosity with Sw, trust and pay."""

    TOP, GUTTER = 44, 38
    TRACKS = [  # share of width, then (curve, title, left, right, colour, dashed, log scale)
        (0.21, [("GR", "GR (API)", 0, 150, "#2c8a4b", False, False)]),
        (0.21, [("RT", "RT (ohm m)", 0.2, 2000, "#c0641c", False, True)]),
        (0.23, [("RHOB", "RHOB (g/cc)", 1.95, 2.95, "#c23b3b", False, False),
                ("NPHI", "NPHI (v/v)", 0.45, -0.15, "#2f6fb5", True, False)]),
        (0.21, [("POROSITY", "Porosity", 0.5, 0, "#a57a00", False, False),
                ("SW", "Sw", 1, 0, "#2f6fb5", True, False)]),
    ]

    def __init__(self, log, bands, unit, height):
        super().__init__()
        self.log, self.bands, self.unit = log, bands, unit
        self.width, self.height = WIDTH, height

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        c, log = self.canv, self.log
        depth = log["depth"][:5000]
        known = [d for d in depth if number(d)]
        if len(known) < 2:
            return
        top, base = min(known), max(known)
        bottom, roof = 4, self.height - self.TOP
        y = lambda d: roof - (d - top) / ((base - top) or 1) * (roof - bottom)
        c.setFont("Helvetica", 7)
        ticks = self._ticks(top, base)
        c.setFillColor(MUTED)
        for t in ticks:
            c.drawRightString(self.GUTTER - 5, y(t) - 2.5, f"{t:g}")
        c.saveState(); c.translate(6, (roof + bottom) / 2); c.rotate(90)
        c.drawCentredString(0, 0, f"Depth ({self.unit})"); c.restoreState()
        room, x = self.width - self.GUTTER, self.GUTTER
        for share, curves in self.TRACKS:
            w = room * share - 5
            c.setStrokeColor(RULE); c.setLineWidth(0.4)
            for t in ticks:
                c.line(x, y(t), x + w, y(t))
            c.setFillColor(colors.HexColor("#dfe4e6"))
            for i in log.get("excluded", [])[:500]:
                c.rect(x, y(i["base"]), w, max(0.4, y(i["top"]) - y(i["base"])), stroke=0, fill=1)
            for n, (name, title, left, right, colour, dashed, scaled) in enumerate(curves):
                values = log["curves"].get(name, [])[:len(depth)]
                if name == "GR":
                    seen = sorted(v for v in values if number(v))
                    right = max(right, seen[int(len(seen) * 0.995)] if seen else 0)
                c.setFillColor(colors.HexColor(colour))
                c.setFont("Helvetica-Bold", 7); c.drawCentredString(x + w / 2, roof + 13 + 20 * n, title)
                c.setFont("Helvetica", 6)
                c.drawString(x, roof + 4 + 20 * n, f"{left:g}"); c.drawRightString(x + w, roof + 4 + 20 * n, f"{right:.0f}" if name == "GR" else f"{right:g}")
                f = log10 if scaled else float
                lo, hi = f(left), f(right)
                self._curve(depth, values, y, lambda v: x + (f(v) - lo) / (hi - lo) * w, (x, bottom, w, roof - bottom),
                            colour, dashed, scaled)
            c.setStrokeColor(MUTED); c.setLineWidth(0.5); c.rect(x, bottom, w, roof - bottom, stroke=1, fill=0)
            x += w + 5
        w = room * 0.07 - 4
        for title, items, colour in (("Trust", self.bands, None), ("Pay", log.get("pay", []), colors.HexColor("#7b52ab"))):
            c.setFillColor(INK); c.setFont("Helvetica-Bold", 7); c.drawCentredString(x + w / 2, roof + 4, title)
            for i in items[:3000]:
                c.setFillColor(colour or LIGHTS[i["light"]][1])
                c.rect(x, y(i["base"]), w, max(0.6, y(i["top"]) - y(i["base"])), stroke=0, fill=1)
            c.setStrokeColor(MUTED); c.rect(x, bottom, w, roof - bottom, stroke=1, fill=0)
            x += w + 4

    def _curve(self, depth, values, y, x, box, colour, dashed, scaled):
        c = self.canv
        c.saveState()
        clip = c.beginPath(); clip.rect(*box); c.clipPath(clip, stroke=0, fill=0)
        c.setStrokeColor(colors.HexColor(colour)); c.setLineWidth(0.6)
        if dashed:
            c.setDash(2, 1.2)
        path, drawing = c.beginPath(), False
        for d, v in zip(depth, values):
            if not number(d) or not number(v) or (scaled and v <= 0):
                drawing = False
                continue
            # Far-off values are held just outside the track, where the clip hides them.
            point = min(max(x(v), box[0] - 50), box[0] + box[2] + 50), y(d)
            (path.lineTo if drawing else path.moveTo)(*point)
            drawing = True
        c.drawPath(path, stroke=1, fill=0)
        c.restoreState()

    @staticmethod
    def _ticks(top, base):
        step = 10 ** int(log10(max(base - top, 1)))
        step = next(s for s in (step / 10, step / 5, step / 2, step, step * 2) if (base - top) / s <= 12)
        first = int(top / step) + (top % step > 0)
        return [k * step for k in range(first, int(base / step) + 1)]


def basic_page(report, summary):
    """Used when the caller sends only the calculated report."""
    pay = report.get("pay_intervals") or []
    text = [f"GeoMind found {length(summary.get('net_pay'), 'm')} of possible pay in {len(pay)} "
            f"interval{'' if len(pay) == 1 else 's'}." if pay else "No interval passes the pay cutoffs with these settings.",
            "The rock trust check is not part of this report."]
    return {
        "interpretation": text, "notes": list(summary.get("model_notes") or []),
        "intervals": [{"verdict": "Possible pay", "detail": "Trust not checked", "top": i.get("top"), "base": i.get("base"),
                       "gross": i.get("gross_thickness"), "net": i.get("net_pay"), "porosity": i.get("average_porosity"),
                       "sw": i.get("average_sw"), "vsh": i.get("average_vsh")} for i in pay]}


def generate_formation_pdf(report: dict) -> BytesIO:
    summary = report.get("formation_summary") or {}
    page = report.get("page") or basic_page(report, summary)
    unit, trust = summary.get("depth_unit"), page.get("trust")
    if unit is None and report.get("pay_intervals"):
        unit = report["pay_intervals"][0].get("depth_unit")
    sheet = getSampleStyleSheet()
    body = ParagraphStyle("Body", parent=sheet["BodyText"], fontSize=10, leading=14.5, textColor=INK, spaceAfter=5)
    small = ParagraphStyle("Small", parent=body, fontSize=8, leading=11, textColor=MUTED, spaceAfter=2)
    cell = ParagraphStyle("Cell", parent=body, fontSize=8, leading=10.5, spaceAfter=0)
    title = ParagraphStyle("Head", parent=body, fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=BRAND, spaceAfter=2)
    heading = ParagraphStyle("Section", parent=body, fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=BRAND,
                             spaceBefore=12, spaceAfter=5, keepWithNext=1)
    text = lambda value, style=body: Paragraph(escape(str(value)), style)
    bullets = lambda items, style=body: [Paragraph(escape(str(i)), style, bulletText="•") for i in items[:60]]
    for style in (body, small):
        style.bulletIndent, style.bulletFontSize = 0, style.fontSize
    listed = ParagraphStyle("Listed", parent=body, leftIndent=11, spaceAfter=3)

    def table(headers, rows, widths):
        grid = LongTable([[text(h, small) for h in headers], *rows], colWidths=widths, repeatRows=1, hAlign="LEFT")
        grid.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, BRAND), ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        return grid

    def dot(light, label, detail=""):
        colour = LIGHTS[light][1].hexval()[2:] if light in LIGHTS else "8a979b"
        return Paragraph(f'<font color="#{colour}">&#9679;</font> <b>{escape(str(label))}</b>'
                         + (f"<br/>{escape(str(detail))}" if detail else ""), dotted)

    dotted = ParagraphStyle("Dotted", parent=cell)
    name = page.get("well") or page.get("file") or report.get("well_id", "Unknown well")
    story = [text(f"Formation evaluation: {name}", title),
             text("   |   ".join(str(v) for v in ("GeoMind Energy", page.get("file"), str(report.get("generated_at", ""))[:10]) if v), small),
             Spacer(1, 8)]

    light = page.get("pay_by_light")
    tiles = [("Possible net pay", length(summary.get("net_pay"), "m")),
             ("Pay outside red zones", length(light["green"] + light["yellow"], "m") if light else "Not checked"),
             ("Rock prediction you can trust", percent(trust["shares"]["green"]) if trust else "Not checked")]
    big = ParagraphStyle("Big", parent=body, fontName="Helvetica-Bold", fontSize=17, leading=21, spaceAfter=0)
    row = Table([[[text(k, small), text(v, big)] for k, v in tiles]], colWidths=[WIDTH / 3] * 3)
    row.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, RULE), ("INNERGRID", (0, 0), (-1, -1), 0.6, RULE),
                             ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f7f7")), ("LEFTPADDING", (0, 0), (-1, -1), 9)]))
    story += [row, text("Interpretation", heading), *[text(p) for p in page.get("interpretation", [])[:20]]]
    ai = report.get("overall_interpretation")
    if ai and not str(ai).startswith("AI interpretation disabled"):
        story += [text("AI interpretation", heading), *[text(p) for p in str(ai).split("\n") if p.strip()]]
        zones = report.get("zone_interpretation")
        if zones and zones != ai:
            story += [text(p) for p in str(zones).split("\n") if p.strip()]

    story.append(text("Possible pay intervals", heading))
    rows = page.get("intervals", [])[:500]
    if rows:
        plain = lambda v: text(v, cell)
        story.append(table(["Result", f"Top ({unit})", f"Base ({unit})", "Gross", "Net pay", "Porosity", "Sw", "Vsh", "Quality"], [
            [dot(i.get("light"), i.get("verdict", ""), i.get("detail", "")),
             plain(f"{i['top']:.1f}"), plain(f"{i['base']:.1f}"), plain(length(i.get("gross"), "m")), plain(length(i.get("net"), "m")),
             plain(percent(i.get("porosity"))), plain(percent(i.get("sw"))), plain(percent(i.get("vsh"))),
             plain(f"{i['quality']:.0f}/100" if number(i.get("quality")) else "N/A")] for i in rows],
            [WIDTH - 338, 48, 48, 42, 44, 42, 34, 34, 46]))
    else:
        story.append(text("No interval passes the pay cutoffs with these settings."))
    if page.get("other_reservoirs"):
        story.append(text(f"{page['other_reservoirs']} other reservoir intervals have no pay with these settings.", small))

    if page.get("log"):
        names = sorted({str(i["mineral"]) for i in page["log"].get("excluded", [])})
        key = "Trust: green means trust, yellow means check, red means don't trust. Purple marks possible pay."
        if names:
            key += f" Grey marks {' and '.join(names).lower()}, left out of pay."
        story += [PageBreak(), text("Well logs", heading), text(key, small), Spacer(1, 4),
                  LogPlot(page["log"], trust["bands"] if trust else [], unit, A4[1] - 84 - 70), PageBreak()]

    if trust:
        story += [text("Can the rock prediction be trusted?", heading), table(["Colour", "Share of this well", "Correct in testing"], [
            [dot(k, LIGHTS[k][0]), text(percent(trust["shares"][k]), cell),
             text(percent(trust["validation"].get(k)) if number(trust["validation"].get(k)) else "Too few cases", cell)] for k in LIGHTS],
            [WIDTH / 3] * 3), Spacer(1, 6)]
        story += bullets(trust.get("notes", []), listed)
        review = trust.get("review", [])[:12]
        if review:
            story += [text("Thickest zones to review", heading), table(["Depth", "Thickness", "Model says", "Why flagged"], [
                [dot(i["light"], f"{i['top']:.1f} to {i['base']:.1f} {unit}"), text(length(i.get("thickness_m"), "m"), cell),
                 text(i.get("predicted", ""), cell), text(i.get("reason", ""), cell)] for i in review],
                [140, 60, 80, WIDTH - 280])]

    spread = page.get("uncertainty")
    if spread:
        net = spread["net"]
        story += [text("How sure is the net pay?", heading), text(
            f"GeoMind changed the uncertain inputs {spread['draws']} times. Net pay came out between {length(net['p10'], 'm')} and "
            f"{length(net['p90'], 'm')} in 8 out of 10 runs (P10 to P90), with a middle value of {length(net['p50'], 'm')}. "
            f"The result in this report is {length(spread['base'], 'm')}. {percent(spread['any_pay'])} of the runs found some pay.")]
        if spread.get("drivers"):
            story.append(text("What moves the answer most: " + ", ".join(
                f"{d['name']} ({d['effect']:+.2f})" for d in spread["drivers"][:4])
                + ". A minus sign means a higher value gives less pay."))
        if spread.get("intervals"):
            story.append(table([f"Interval ({unit})", "Net pay, P10 to P90", "Runs where it holds pay"], [
                [text(f"{i['top']:.1f} to {i['base']:.1f}", cell), text(f"{i['p10']:.1f} to {i['p90']:.1f} m", cell),
                 text(percent(i["holds"]), cell)] for i in spread["intervals"][:500]], [WIDTH / 3] * 3))
        story += [Spacer(1, 4), *[text(n, small) for n in spread.get("notes", [])[:10]]]

    if page.get("notes"):
        story += [text("Data notes", heading), *bullets(page["notes"], listed)]
    s = summary.get("settings")
    if page.get("assumptions") or s:
        story += [text("What these results assume", heading), *bullets(page.get("assumptions", []), listed)]
    if s:
        lines = [f"Shale model {s.get('vsh_model', 'linear')}, porosity {s.get('porosity_basis', 'total')}, saturation {s.get('sw_model', 'archie')}. "
                 f"Clean GR {s.get('gr_clean')}, shale GR {s.get('gr_shale')}, matrix {s.get('rho_matrix')} g/cc, fluid {s.get('rho_fluid')} g/cc, "
                 f"Rw {s.get('rw')} ohm m, a {s.get('a')}, m {s.get('m')}, n {s.get('n')}.",
                 f"Cutoffs: Vsh up to {percent(s.get('vsh_cutoff'))}, porosity from {percent(s.get('porosity_cutoff'))}, Sw up to {percent(s.get('sw_cutoff'))}, "
                 f"at least {length(s.get('min_thickness'), 'm')} thick, gaps up to {length(s.get('max_gap_m'), 'm')}."]
        if s.get("phi_sh") is not None or s.get("r_sh") is not None:
            lines.append(f"Shale porosity {percent(s.get('phi_sh'))}, shale resistivity {s.get('r_sh') or 'N/A'} ohm m.")
        story.append(KeepTogether([text(line, small) for line in lines]))
    story += [Spacer(1, 10), text("Possible pay is not proof of hydrocarbons. " + str(report.get("disclaimer", "")), small),
              text(f"Report reference {report.get('well_id', '')}", small)]

    def footer(canvas, document):
        canvas.setFont("Helvetica", 7); canvas.setFillColor(MUTED)
        canvas.drawString(42, 24, f"GeoMind Energy   |   {str(name)[:80]}"); canvas.drawRightString(A4[0] - 42, 24, f"Page {document.page}")

    buffer = BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42,
                      title=f"Formation evaluation: {name}", author="GeoMind Energy").build(story, onFirstPage=footer, onLaterPages=footer)
    buffer.seek(0)
    return buffer
