from __future__ import annotations

import streamlit as st

from utils.auth import check_permission, load_roles


def test_load_roles_reads_roles_json():
    roles = load_roles()

    assert "admin" in roles
    assert "manager" in roles
    assert "viewer" in roles
    assert roles["admin"]["skills"] == ["*"]


def test_admin_wildcard_allows_any_skill():
    st.session_state.roles = load_roles()

    assert check_permission("admin", "any_skill") is True


def test_manager_permissions_cover_v2_backend_skills():
    st.session_state.roles = load_roles()

    assert check_permission("manager", "solution_generation") is True
    assert check_permission("manager", "voc_analysis") is True


def test_viewer_permissions_follow_v2_backend_boundary():
    st.session_state.roles = load_roles()

    assert check_permission("viewer", "interview") is True
    assert check_permission("viewer", "workspace") is True
    assert check_permission("viewer", "solution_generation") is False
    assert check_permission("viewer", "voc_analysis") is False


def test_empty_role_or_skill_returns_false():
    st.session_state.roles = load_roles()

    assert check_permission("", "interview") is False
    assert check_permission("viewer", "") is False
    assert check_permission("", "") is False
