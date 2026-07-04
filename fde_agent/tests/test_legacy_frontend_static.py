from __future__ import annotations

import re
from pathlib import Path


LEGACY_HTML = Path(__file__).resolve().parents[1] / "static" / "legacy" / "source-v7-6.html"


def _html() -> str:
    return LEGACY_HTML.read_text(encoding="utf-8")


def test_all_literal_data_routes_are_supported_by_set_route():
    html = _html()
    rendered_routes = {
        route
        for route in re.findall(r'data-route="([^"]+)"', html)
        if "${" not in route
    }
    supported_routes_match = re.search(r'\["ai-overview",\s*"knowledge",\s*"digital-employees",\s*"mcp",\s*"evolution",\s*"settings"\]', html)

    assert supported_routes_match is not None
    supported_routes = set(re.findall(r'"([a-z-]+)"', supported_routes_match.group(0))) | {"home"}
    assert rendered_routes <= supported_routes
    assert "data-route=\"${item.id}\"" in html
    assert 'data-route="${state.published ? "digital-employees" : "home"}"' in html


def test_all_data_actions_have_handlers():
    html = _html()
    rendered_actions = set(re.findall(r'data-action="([^"$]+)"', html))
    dynamic_actions = {"open-home", "show-toast", "open-skill", "publish", "need-package"}
    handled_actions = set(re.findall(r'name === "([^"]+)"', html))

    assert rendered_actions <= handled_actions | dynamic_actions


def test_declared_tabs_are_handled_by_click_router():
    html = _html()
    rendered_tab_scopes = set(re.findall(r'data-tab-scope="([^"$]+)"', html))

    assert rendered_tab_scopes <= {"knowledge", "workbench", "dashboard"}
    assert 'if (scope === "knowledge") state.knowledgeTab' in html
    assert 'if (scope === "workbench") state.workbenchTab' in html
    assert 'if (scope === "dashboard") state.dashboardTab' in html


def test_required_legacy_interaction_hooks_exist():
    html = _html()

    for hook in [
        'data-action="start-wizard"',
        'data-action="start-analysis"',
        'data-action="publish"',
        'data-action="run-voc-skill"',
        'data-action="submit-feedback"',
        'data-action="accept-feedback"',
        'data-action="toggle-chat"',
        'knowledge',
        'digital-employees',
        'evolution',
        'settings',
    ]:
        assert hook in html
