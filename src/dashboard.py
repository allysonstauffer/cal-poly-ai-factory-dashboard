"""Local, read-only Run:ai activity dashboard."""

from __future__ import annotations

import argparse
import html
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from runai_client import RunaiClient, RunaiConfig, RunaiError
from summarize_workloads import summarize_current_activity
from workloads import fetch_all_workloads


STYLE = """
  :root {
    color-scheme: light;
    font-family: Arial, sans-serif;
    --poly-green: #154734;
    --mustang-gold: #BD8B13;
    --dexter-green: #A4D65E;
    --poly-canyon: #F2C75C;
    --stadium-gold: #F8E08E;
    --mission-beige: #E4E3D3;
    --coast-sage: #B7CDC2;
    --seal-gray: #54585A;
    color: var(--poly-green);
    background: var(--poly-green);
  }
  * { box-sizing: border-box; }
  body { margin: 0; }
  .shell { max-width: 1600px; margin: 0 auto; padding: 34px clamp(20px, 3.75vw, 64px) 28px; }
  header { color: #fff; position: relative; padding: 0 160px 0 12px; }
  h1 { margin: 0; font-size: clamp(2rem, 3.2vw, 2.8rem); line-height: 1.1; }
  .subtitle { color: var(--mission-beige); font-size: 1.35rem; margin: 14px 0 0; }
  .refresh { position: absolute; right: 12px; top: 0; color: var(--poly-green); background: var(--stadium-gold); padding: 10px 18px; font-weight: 700; text-decoration: none; }
  .refresh:hover, .refresh:focus-visible { background: var(--poly-canyon); text-decoration: underline; }
  .refresh:focus-visible { outline: 3px solid var(--dexter-green); outline-offset: 3px; }
  .notice { color: var(--mission-beige); font-size: .9rem; line-height: 1.4; margin: 18px 12px 14px; }
  .notice.error { color: var(--poly-green); background: var(--stadium-gold); padding: 12px 16px; }
  .metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 17px; }
  .card { background: #fff; border-top: 5px solid var(--mustang-gold); min-height: 158px; padding: 24px 30px 20px; }
  .panel { background: var(--mission-beige); }
  .card h2, .panel h2 { font-size: 1rem; text-transform: uppercase; margin: 0; }
  .card h2 { color: var(--seal-gray); }
  .number { font-size: 3rem; font-weight: 700; line-height: 1; margin: 16px 0; }
  .unavailable { font-size: clamp(1.45rem, 2.1vw, 1.85rem); line-height: 1.3; }
  .muted { color: var(--seal-gray); margin: 0; line-height: 1.4; }
  .panels { display: grid; grid-template-columns: 1.58fr 1fr; gap: 20px; margin-top: 20px; }
  .panel { min-width: 0; min-height: 290px; padding: 28px 36px; }
  .panel h2 { font-size: 1.25rem; }
  .panel .muted { margin-top: 10px; }
  .types { margin: 16px 0 0; padding: 0; list-style: none; }
  .types li { display: grid; grid-template-columns: minmax(110px, 150px) minmax(0, 1fr) 40px; align-items: center; gap: 18px; margin: 0 0 18px; }
  .type-name, .type-count { font-size: 1.2rem; font-weight: 700; }
  .bar-track { height: 18px; background: var(--coast-sage); }
  .bar { height: 100%; background: var(--poly-green); }
  .enables { background: var(--coast-sage); display: flex; flex-direction: column; }
  .enables h3 { font-size: 1.8rem; margin: 30px 0 20px; }
  .enables p { font-size: 1.3rem; line-height: 1.3; max-width: 420px; margin: 0; }
  .keywords { color: var(--poly-green); font-size: 1rem; font-weight: 700; margin-top: auto; padding-top: 32px; word-spacing: 18px; }
  .footer { margin: 20px 12px 0; color: var(--mission-beige); font-size: .9rem; line-height: 1.5; }
  @media (max-width: 900px) { .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 650px) {
    .shell { padding: 24px 20px; }
    header { padding: 0; }
    .refresh { position: static; display: inline-block; margin-top: 16px; }
    .notice { margin: 18px 0 14px; }
    .metrics, .panels { grid-template-columns: 1fr; }
    .card, .panel { padding: 22px; min-height: 0; }
    .types li { grid-template-columns: minmax(70px, 100px) minmax(0, 1fr) 28px; gap: 10px; }
    .type-name, .type-count { font-size: 1rem; overflow-wrap: anywhere; }
    .footer { margin: 20px 0 0; }
  }
"""


def _card(title: str, value: str, detail: str) -> str:
    value_class = "number unavailable" if value == "Unavailable" else "number"
    return (
        f'<section class="card"><h2>{html.escape(title)}</h2>'
        f'<p class="{value_class}">{html.escape(value)}</p>'
        f'<p class="muted">{html.escape(detail)}</p></section>'
    )


def render_dashboard() -> tuple[int, str]:
    try:
        config = RunaiConfig.from_env()
    except RuntimeError:
        print("Dashboard: Run:ai configuration failed; check local settings.", file=sys.stderr)
        return 503, _page(None, "Configuration error. Check your local Run:ai settings and reload.")

    try:
        result = fetch_all_workloads(RunaiClient(config))
    except RunaiError:
        print("Dashboard: Run:ai request failed; check the explorer for details.", file=sys.stderr)
        return 503, _page(None, "Could not retrieve Run:ai activity. Check the connection and reload.")

    if result.truncated:
        return 503, _page(None, "Incomplete data: not all workload pages were fetched. Counts are unavailable.")

    summary = summarize_current_activity(result.workloads)
    notice = "All returned API pages fetched. Account visibility and scope are not independently verified."
    unknown_statuses = summary["unknown_statuses"] + summary["other_statuses"].get("Unknown", 0)
    if summary["missing_statuses"] or unknown_statuses:
        notice += (
            f" {summary['missing_statuses']} workload(s) have missing status and "
            f"{unknown_statuses} have unknown status; they are not included in these counts."
        )
    return 200, _page(summary, notice)


def _page(summary: dict | None, notice: str) -> str:
    running = str(summary["running"]) if summary is not None else "Unavailable"
    waiting = str(summary["waiting"]) if summary is not None else "Unavailable"
    if summary is None:
        types = '<p class="muted">Unavailable</p>'
    elif summary["running_by_type"]:
        max_count = max(summary["running_by_type"].values())
        items = "".join(
            f'<li><span class="type-name">{html.escape(str(kind))}</span>'
            f'<div class="bar-track" aria-hidden="true"><div class="bar" '
            f'style="width: {count / max_count * 100 if max_count else 0:.2f}%"></div></div>'
            f'<span class="type-count">{count}</span></li>'
            for kind, count in sorted(summary["running_by_type"].items())
        )
        types = f'<ul class="types">{items}</ul>'
    else:
        types = '<p class="muted">No running workloads to categorize.</p>'

    cards = (
        _card("Running", running, "Activities running now")
        + _card("Waiting", waiting, "Workloads in Pending status")
        + _card("People", "Unavailable", "Unique people, last 24 hours")
        + _card("GPU capacity reserved", "Unavailable", "Reserved for activities")
    )
    notice_class = "notice error" if summary is None else "notice"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cal Poly AI Factory | Activity</title>
  <style>{STYLE}</style>
</head>
<body>
  <div class="shell">
    <header>
      <h1>The Cal Poly AI Factory at a glance</h1>
      <p class="subtitle">Powering hands-on learning and AI research.</p>
      <a class="refresh" href="/">Reload data</a>
    </header>
    <main>
      <div class="{notice_class}" role="status">{html.escape(notice)}</div>
      <div class="metrics">{cards}</div>
      <div class="panels">
        <section class="panel">
          <h2>What's happening</h2>
          <p class="muted">Types of work running now</p>
          {types}
        </section>
        <section class="panel enables">
          <h2>What the Factory enables</h2>
          <h3>More room to explore</h3>
          <p>Students and researchers can use powerful computing to test ideas,
            build skills, and work on AI projects.</p>
          <div class="keywords">LEARN EXPERIMENT BUILD</div>
        </section>
      </div>
      <p class="footer">Running and waiting count only the Running and Pending phases.
        The AI Factory provides computing resources for AI learning, research, and development.</p>
    </main>
  </div>
</body>
</html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(404)
            return
        status, page = render_dashboard()
        body = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000, help="local port (default: 8000)")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler)
    print(f"Dashboard: http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
