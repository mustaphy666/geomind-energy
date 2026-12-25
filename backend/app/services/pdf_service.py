from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle


def percent(value):
    return "N/A" if value is None else f"{value:.1%}"


def length(value, unit):
    return "N/A" if value is None else f"{value:.3f} {unit or '?'}"


def generate_formation_pdf(report: dict) -> BytesIO:
    """Render the calculation's units and retained interval totals verbatim."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40
    )
    styles = getSampleStyleSheet()
    styles["Heading2"].textColor = colors.HexColor("#163f50")
    styles["BodyText"].fontSize = 9
    styles["BodyText"].leading = 13
    story = []

    def paragraph(text, style="BodyText"):
        story.append(Paragraph(escape(str(text)).replace("\n", "<br/>"), styles[style]))

    def table(headers, rows, widths):
        grid = LongTable([headers, *rows], colWidths=widths, repeatRows=1, hAlign="LEFT")
        grid.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163f50")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#edf4f5"), colors.white]),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ]))
        story.extend([Spacer(1, 6), grid])

    summary = report.get("formation_summary", {})
    quality = report.get("data_quality", {})
    thickness_unit = summary.get("thickness_unit")
    paragraph("GeoMind Energy", "Title")
    paragraph("Formation evaluation", "Heading2")
    paragraph(f"Well {report.get('well_id', 'Unknown')}   |   {report.get('generated_at', '')}")
    paragraph(f"Curve completeness {quality.get('score', 'N/A')}%   |   "
              f"{quality.get('sample_count', 0)} samples   |   {quality.get('status', 'Unknown')}")
    paragraph("Top and base are sample centres in the log depth unit. "
              "Thickness follows the well path and includes sample support.")
    settings = summary.get("settings")
    if settings:
        paragraph(f"Gamma ray {settings.get('gr_curve') or 'GR'}   |   "
                  f"Density {settings.get('rhob_curve') or 'RHOB'}")
        paragraph(f"Resistivity {settings.get('rt_curve')}   |   "
                  f"Neutron {settings.get('nphi_curve') or 'density only'}   |   "
                  f"Max Vsh {percent(settings.get('vsh_cutoff'))}   |   "
                  f"Min porosity {percent(settings.get('porosity_cutoff'))}   |   "
                  f"Max Sw {percent(settings.get('sw_cutoff'))}")
        paragraph(f"Minimum gross {length(settings.get('min_thickness'), 'm')}   |   "
                  f"Gap limit {length(settings.get('max_gap_m'), 'm')} "
                  f"and {settings.get('max_gap_samples')} samples")

        paragraph(f"Shale model {settings.get('vsh_model', 'linear')} | "
                  f"Porosity {settings.get('porosity_basis', 'total')} | "
                  f"Saturation {settings.get('sw_model', 'archie')} | "
                  f"Phi shale {percent(settings.get('phi_sh'))} | "
                  f"R shale {settings.get('r_sh') or 'N/A'} ohm m")
        paragraph(" | ".join(f"{k} {settings.get(k)}" for k in
                             ("gr_clean", "gr_shale", "rho_matrix", "rho_fluid", "rw", "a", "m", "n")))
        for note in summary.get("model_notes", []):
            paragraph(note)
    paragraph("Candidate pay", "Heading2")
    paragraph(f"Net pay {length(summary.get('net_pay'), thickness_unit)}   |   "
              f"Retained gross {length(summary.get('gross_pay_thickness'), thickness_unit)}   |   "
              f"Pay-zone net-to-gross {percent(summary.get('net_to_gross'))}")
    if summary.get("unassessed_sw_samples"):
        paragraph(f"Water saturation unavailable at {summary['unassessed_sw_samples']} samples. "
                  "These samples were excluded from pay.")
    pay = report.get("pay_intervals", [])
    if pay:
        table(["Top", "Base", "Gross", "Net pay", "N/G", "Vsh", "Porosity", "Sw"], [
            [length(i.get("top"), i.get("depth_unit")), length(i.get("base"), i.get("depth_unit")),
             length(i.get("gross_thickness"), i.get("thickness_unit")),
             length(i.get("net_pay"), i.get("thickness_unit")), percent(i.get("net_to_gross")),
             percent(i.get("average_vsh")), percent(i.get("average_porosity")),
             percent(i.get("average_sw"))] for i in pay
        ], [74, 74, 67, 67, 49, 49, 59, 53])
    else:
        paragraph("No intervals retained with the available measurements and settings.")

    paragraph("Reservoir assessment", "Heading2")
    best = report.get("best_reservoir")
    if best:
        paragraph(f"Highest ranked reservoir   |   {length(best.get('top'), best.get('depth_unit'))}"
                  f" to {length(best.get('base'), best.get('depth_unit'))}   |   "
                  f"Gross {length(best.get('gross_thickness'), best.get('thickness_unit'))}   |   "
                  f"Score {best.get('quality_score')}/100")
    if summary.get("unranked_reservoirs"):
        paragraph(f"Unranked reservoirs with no saturation data: {summary['unranked_reservoirs']}")
    if report.get("zones"):
        paragraph("Zones show raw reservoir classifications before thickness and gap filters.")
        table(["Zone", "Top", "Base", "Thickness", "Classification"], [
            [str(z["zone"]), length(z.get("top"), z.get("depth_unit")),
             length(z.get("base"), z.get("depth_unit")),
             length(z.get("thickness"), z.get("thickness_unit")),
             z["classification"].replace("_", " ")] for z in report["zones"]
        ], [48, 100, 100, 96, 148])

    paragraph("Interpretation", "Heading2")
    overall = report.get("overall_interpretation")
    if overall:
        paragraph(overall)
    if report.get("zone_interpretation") and report["zone_interpretation"] != overall:
        paragraph(report["zone_interpretation"])
    story.append(Spacer(1, 12))
    paragraph(report.get("disclaimer", ""), "Italic")
    document.build(story)
    buffer.seek(0)
    return buffer
