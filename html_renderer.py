"""
html_renderer.py — Converts a briefing JSON dict into the styled HTML newsletter.
The template matches the design defined in the econ-news-digest skill (Step 7).
"""

from datetime import date


REGION_META = {
    "uk":     {"flag": "🇬🇧", "label": "United Kingdom"},
    "us":     {"flag": "🇺🇸", "label": "United States"},
    "india":  {"flag": "🇮🇳", "label": "India"},
    "global": {"flag": "🌍", "label": "Global Themes"},
}

CSS = """
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Georgia', serif;
      background: #f5f0eb;
      color: #1a1a1a;
      line-height: 1.7;
      padding: 2rem 1rem;
    }
    .wrapper {
      max-width: 680px;
      margin: 0 auto;
      background: #ffffff;
      border-radius: 4px;
      overflow: hidden;
      box-shadow: 0 2px 24px rgba(0,0,0,0.10);
    }
    .masthead {
      background: #0f172a;
      color: #f8fafc;
      padding: 2.5rem 2.5rem 2rem;
      text-align: center;
    }
    .masthead .label {
      font-family: 'Helvetica Neue', Arial, sans-serif;
      font-size: 0.65rem;
      letter-spacing: 0.22em;
      text-transform: uppercase;
      color: #94a3b8;
      margin-bottom: 0.6rem;
    }
    .masthead h1 { font-size: 1.8rem; font-weight: 700; letter-spacing: -0.02em; margin-bottom: 0.4rem; }
    .masthead .date { font-family: 'Helvetica Neue', Arial, sans-serif; font-size: 0.82rem; color: #64748b; }
    .glance {
      background: #f0f9ff;
      border-left: 4px solid #0ea5e9;
      margin: 2rem 2.5rem;
      padding: 1.2rem 1.5rem;
      border-radius: 0 4px 4px 0;
    }
    .glance h2 {
      font-family: 'Helvetica Neue', Arial, sans-serif;
      font-size: 0.62rem;
      letter-spacing: 0.2em;
      text-transform: uppercase;
      color: #0369a1;
      margin-bottom: 0.9rem;
      font-weight: 700;
    }
    .glance ul { list-style: none; }
    .glance ul li {
      font-size: 0.9rem;
      padding: 0.45rem 0;
      border-bottom: 1px solid #bae6fd;
      display: flex;
      gap: 0.6rem;
      align-items: flex-start;
      line-height: 1.5;
    }
    .glance ul li:last-child { border-bottom: none; }
    .region { padding: 0 2.5rem 1.5rem; }
    .region-header {
      font-family: 'Helvetica Neue', Arial, sans-serif;
      font-size: 0.62rem;
      letter-spacing: 0.2em;
      text-transform: uppercase;
      color: #64748b;
      padding: 1.8rem 0 1rem;
      border-top: 2px solid #e2e8f0;
      display: flex;
      align-items: center;
      gap: 0.6rem;
      font-weight: 700;
    }
    .region-header .flag { font-size: 1.2rem; }
    .story { margin-bottom: 2rem; }
    .story h3 { font-size: 1.1rem; font-weight: 700; line-height: 1.35; margin-bottom: 0.6rem; color: #0f172a; }
    .story .what { font-size: 0.91rem; margin-bottom: 0.6rem; color: #1e293b; }
    .story .context {
      font-size: 0.87rem;
      color: #475569;
      font-style: italic;
      margin-bottom: 0.85rem;
      padding-left: 0.8rem;
      border-left: 2px solid #e2e8f0;
    }
    .story .impact-grid {
      display: grid;
      gap: 0.5rem;
      font-size: 0.85rem;
      background: #f8fafc;
      padding: 0.9rem 1.1rem;
      border-radius: 4px;
      border: 1px solid #e2e8f0;
    }
    .story .impact-item { display: flex; gap: 0.55rem; align-items: flex-start; line-height: 1.55; }
    .story .impact-label { flex-shrink: 0; font-size: 1rem; margin-top: 0.05rem; }
    .story .sources {
      font-family: 'Helvetica Neue', Arial, sans-serif;
      font-size: 0.72rem;
      color: #94a3b8;
      margin-top: 0.7rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    .divider { border: none; border-top: 1px dashed #e2e8f0; margin: 1.4rem 0; }
    .note { background: #0f172a; color: #e2e8f0; padding: 2rem 2.5rem 2.2rem; }
    .note .note-label {
      font-family: 'Helvetica Neue', Arial, sans-serif;
      font-size: 0.62rem;
      letter-spacing: 0.2em;
      text-transform: uppercase;
      color: #64748b;
      margin-bottom: 0.9rem;
      font-weight: 700;
    }
    .note p { font-size: 0.92rem; line-height: 1.8; color: #cbd5e1; }
    .footer {
      text-align: center;
      padding: 1.2rem;
      font-family: 'Helvetica Neue', Arial, sans-serif;
      font-size: 0.72rem;
      color: #94a3b8;
      background: #f8fafc;
      border-top: 1px solid #e2e8f0;
    }
    @media (max-width: 600px) {
      .masthead, .region, .note { padding-left: 1.2rem; padding-right: 1.2rem; }
      .glance { margin: 1.5rem 1.2rem; }
      .masthead h1 { font-size: 1.4rem; }
    }
"""


def _escape(text: str) -> str:
    """Minimal HTML escaping."""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _render_story(story: dict, is_last: bool) -> str:
    impact = story.get("impact", {})
    sources = " · ".join(story.get("sources", []))

    html = f"""
    <div class="story">
      <h3>{_escape(story.get('headline', ''))}</h3>
      <div class="what"><strong>What happened:</strong> {_escape(story.get('what_happened', ''))}</div>
      <div class="context"><strong>Context:</strong> {_escape(story.get('historical_context', ''))}</div>
      <div class="impact-grid">
        <div class="impact-item">
          <span class="impact-label">🏠</span>
          <span>{_escape(impact.get('day_to_day', ''))}</span>
        </div>
        <div class="impact-item">
          <span class="impact-label">📈</span>
          <span>{_escape(impact.get('economy', ''))}</span>
        </div>
        <div class="impact-item">
          <span class="impact-label">🏢</span>
          <span>{_escape(impact.get('business', ''))}</span>
        </div>
      </div>
      <div class="sources">Sources: {_escape(sources)}</div>
    </div>
    """

    if not is_last:
        html += '<hr class="divider" />'

    return html


def _render_region(region_key: str, stories: list) -> str:
    meta = REGION_META.get(region_key, {"flag": "🌐", "label": region_key.upper()})

    story_blocks = "".join(
        _render_story(s, i == len(stories) - 1)
        for i, s in enumerate(stories)
    )

    return f"""
  <div class="region">
    <div class="region-header">
      <span class="flag">{meta['flag']}</span>
      {meta['label'].upper()}
    </div>
    {story_blocks}
  </div>
"""


def render_html(briefing: dict, generated_date: date | None = None) -> str:
    """
    Render the briefing dict as a self-contained HTML newsletter.
    Returns the full HTML string.
    """
    if generated_date is None:
        generated_date = date.today()

    title = _escape(briefing.get("title", "Economic Digest"))
    display_date = _escape(briefing.get("title", "").replace("Economic Digest — ", ""))
    footer_date = generated_date.strftime("%A, %d %B %Y")

    # At a glance
    glance_items = "".join(
        f'<li><span>{item[:2]}</span><span>{_escape(item[2:].strip())}</span></li>'
        for item in briefing.get("at_a_glance", [])
    )

    # Region sections in order
    sections = briefing.get("sections", {})
    region_blocks = "".join(
        _render_region(key, sections[key])
        for key in ["uk", "us", "india", "global"]
        if key in sections and sections[key]
    )

    note = _escape(briefing.get("correspondents_note", ""))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <style>{CSS}</style>
</head>
<body>
<div class="wrapper">

  <div class="masthead">
    <div class="label">Your Personal Economic Briefing</div>
    <h1>📰 Economic Digest</h1>
    <div class="date">{display_date}</div>
  </div>

  <div class="glance">
    <h2>Today at a Glance</h2>
    <ul>{glance_items}</ul>
  </div>

  {region_blocks}

  <div class="note">
    <div class="note-label">💡 Correspondent's Note</div>
    <p>{note}</p>
  </div>

  <div class="footer">
    Generated by your personal economic correspondent &nbsp;·&nbsp; {footer_date}
  </div>

</div>
</body>
</html>"""
