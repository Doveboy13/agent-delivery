from __future__ import annotations

import socket
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

import pytest


ROOT = Path(__file__).resolve().parents[1]
PYTHON = "/Users/apple/miniconda3/envs/fde_agent/bin/python"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_health(port: int, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            with urlopen(f"http://127.0.0.1:{port}/_stcore/health", timeout=1) as resp:
                body = resp.read().decode("utf-8", errors="ignore")
                if resp.status == 200 and body.strip() == "ok":
                    return
        except Exception as exc:
            last_error = exc
        time.sleep(0.5)
    raise RuntimeError(f"Streamlit health check timeout on port {port}: {last_error}")


@pytest.fixture(scope="module")
def streamlit_server():
    port = _free_port()
    cmd = [
        PYTHON,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.headless=true",
        "--server.address=127.0.0.1",
        f"--server.port={port}",
    ]
    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        _wait_for_health(port)
        yield f"http://127.0.0.1:{port}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


@pytest.fixture
def browser():
    pytest.importorskip("selenium")
    import chromedriver_binary
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1440,1200")

    try:
        service = Service(chromedriver_binary.chromedriver_filename)
        driver = webdriver.Chrome(service=service, options=options)
    except Exception as exc:
        pytest.fail(f"ChromeDriver/Chrome headless 不可用: {exc}")

    try:
        yield driver
    finally:
        driver.quit()


def _switch_to_legacy_iframe(driver):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    iframe = WebDriverWait(driver, 20).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "iframe"))
    )
    driver.switch_to.frame(iframe)


def _open_app(driver, url: str) -> None:
    driver.get(url)
    outer_source = driver.page_source
    assert "FDE Agent 控制台" not in outer_source
    _switch_to_legacy_iframe(driver)
    _wait_for_text(driver, "开始配置我的企业 AI")


def _click(driver, selector: str, timeout: float = 10.0) -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    element = WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
    )
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    element.click()


def _click_text(driver, selector: str, text: str, timeout: float = 10.0) -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait

    def find_matching(_driver):
        for element in _driver.find_elements(By.CSS_SELECTOR, selector):
            if text in element.text and element.is_displayed() and element.is_enabled():
                return element
        return False

    element = WebDriverWait(driver, timeout).until(find_matching)
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    element.click()


def _wait_for_text(driver, text: str, timeout: float = 10.0) -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    WebDriverWait(driver, timeout).until(
        EC.text_to_be_present_in_element((By.TAG_NAME, "body"), text)
    )


def _assert_no_js_errors(driver) -> None:
    severe_logs = [
        entry
        for entry in driver.get_log("browser")
        if entry.get("level") == "SEVERE" and "favicon" not in entry.get("message", "")
    ]
    assert severe_logs == []


def _set_textarea_value(driver, selector: str, value: str) -> None:
    from selenium.webdriver.common.by import By

    element = driver.find_element(By.CSS_SELECTOR, selector)
    driver.execute_script(
        "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
        element,
        value,
    )


def _complete_setup_and_publish(driver) -> None:
    _click(driver, '[data-action="start-wizard"]')
    _wait_for_text(driver, "选择行业")

    _click(driver, '[data-action="next-step"]')
    _wait_for_text(driver, "基础信息")

    _click(driver, '[data-answer="mode"][data-value="品牌 + 多平台"]')
    _click(driver, '[data-answer="platform"][data-value="Amazon + TikTok"]')

    _click(driver, '[data-action="next-step"]')
    _wait_for_text(driver, "上传资料")

    _click(driver, '[data-source="feedback"]')
    _wait_for_text(driver, "评论 / 客服反馈")

    _click(driver, '[data-action="next-step"]')
    _wait_for_text(driver, "AI 解析")
    _click(driver, '[data-action="start-analysis"]')
    _wait_for_text(driver, "重新解析", timeout=15)

    _click(driver, '[data-action="next-step"]', timeout=15)
    _wait_for_text(driver, "确认 AI 对公司的理解")

    _click(driver, '[data-action="toggle-understanding"]')
    _wait_for_text(driver, "来源：问卷 + 企业资料")
    _click(driver, '[data-action="edit-understanding"]')
    _set_textarea_value(driver, "[data-understanding-edit]", "已由端到端测试编辑的企业理解摘要。")
    _click(driver, '[data-action="save-understanding"]')
    _wait_for_text(driver, "已由端到端测试编辑的企业理解摘要")

    _click(driver, '[data-action="next-step"]')
    _wait_for_text(driver, "企业 AI 落地开荒包已生成")

    for package_id, expected in [
        ("brain", "企业知识库"),
        ("roles", "岗位工作台"),
        ("agents", "数字员工 Agent"),
        ("skills", "AI 能力 Skills"),
        ("mcp", "数据连接与权限"),
    ]:
        _click(driver, f'[data-package="{package_id}"]')
        _wait_for_text(driver, expected)

    _click(driver, '[data-action="next-step"]')
    _wait_for_text(driver, "确认并发布企业 AI 工作台")
    _click(driver, '[data-action="publish"]')
    _wait_for_text(driver, "AI 落地总览")


def _publish_from_sample_package(driver) -> None:
    _click(driver, '[data-action="sample-package"]')
    _wait_for_text(driver, "企业 AI 落地开荒包已生成")
    _click(driver, '[data-action="next-step"]')
    _wait_for_text(driver, "确认并发布企业 AI 工作台")
    _click(driver, '[data-action="publish"]')
    _wait_for_text(driver, "AI 落地总览")


def _run_voc_and_submit_feedback(driver) -> None:
    _click(driver, '[data-route="digital-employees"]')
    _wait_for_text(driver, "数字员工")
    _click(driver, '[data-action="open-skill"]')
    _wait_for_text(driver, "VOC 评论洞察")

    _click(driver, '[data-action="fill-voc-sample"]')
    _wait_for_text(driver, "demo_reviews.csv")
    _click(driver, '[data-action="run-voc-skill"]')
    _wait_for_text(driver, "提交到进化补给站", timeout=20)

    _click(driver, '[data-action="submit-feedback"]')
    _wait_for_text(driver, "反馈已提交", timeout=10)


def test_legacy_frontend_smoke_flow(streamlit_server, browser):
    _open_app(browser, streamlit_server)
    _complete_setup_and_publish(browser)
    _run_voc_and_submit_feedback(browser)
    _assert_no_js_errors(browser)


def test_knowledge_base_tabs_and_tree_navigation(streamlit_server, browser):
    _open_app(browser, streamlit_server)
    _publish_from_sample_package(browser)

    _click(browser, '[data-route="knowledge"]')
    _wait_for_text(browser, "企业知识库")

    for tab, expected in [
        ("company", "CLAWHUNT 公司画像"),
        ("roles", "岗位职责与 AI 工作台映射"),
        ("products", "产品线与渠道知识"),
        ("workflows", "运营打法与工作流程"),
        ("sources", "资料来源与证据索引"),
        ("permissions", "权限边界与待确认事项"),
        ("structure", "CLAWHUNT 企业知识库目录"),
    ]:
        _click(browser, f'[data-tab-scope="knowledge"][data-tab="{tab}"]')
        _wait_for_text(browser, expected)

    _click_text(browser, ".tree-item", "company_profile.json")
    _wait_for_text(browser, "CLAWHUNT 公司画像")
    _click_text(browser, ".tree-item", "source-index.md")
    _wait_for_text(browser, "来源证据")
    _assert_no_js_errors(browser)


def test_workbench_tabs_mcp_settings_theme_and_model(streamlit_server, browser):
    _open_app(browser, streamlit_server)
    _publish_from_sample_package(browser)

    _click(browser, '[data-route="digital-employees"]')
    _wait_for_text(browser, "数字员工")

    for tab, expected in [
        ("roles", "岗位详情"),
        ("agents", "Amazon 运营工作台"),
        ("skills", "VOC 评论洞察"),
        ("permissions", "CEO"),
        ("runtime", "运行 VOC Skill"),
        ("feedback", "尚未提交 VOC 反馈"),
    ]:
        _click(browser, f'[data-tab-scope="workbench"][data-tab="{tab}"]')
        _wait_for_text(browser, expected)

    _click(browser, '[data-route="mcp"]')
    _wait_for_text(browser, "MCP 连接")
    _wait_for_text(browser, "客服工单")
    _click(browser, '[data-route="settings"]')
    _wait_for_text(browser, "设置")

    _click(browser, '[data-action="set-theme"][data-value="light"]')
    assert browser.execute_script("return document.body.dataset.mode") == "light"
    _click(browser, '[data-action="set-theme"][data-value="dark"]')
    assert browser.execute_script("return document.body.dataset.mode") == "dark"
    _click(browser, '[data-action="set-model"][data-value="quality"]')
    _wait_for_text(browser, "模型策略已更新")
    _assert_no_js_errors(browser)


def test_evolution_feedback_acceptance_and_dashboard_updates(streamlit_server, browser):
    _open_app(browser, streamlit_server)
    _complete_setup_and_publish(browser)
    _run_voc_and_submit_feedback(browser)

    _click(browser, '[data-route="evolution"]')
    _wait_for_text(browser, "进化补给站")
    _wait_for_text(browser, "待管理员审核")
    _click(browser, '[data-action="accept-feedback"]')
    _wait_for_text(browser, "VOC Skill v1.1 已发布")

    _click(browser, '[data-route="ai-overview"]')
    _click(browser, '[data-tab-scope="dashboard"][data-tab="usage"]')
    _wait_for_text(browser, "已产生反馈")
    _click(browser, '[data-tab-scope="dashboard"][data-tab="assets"]')
    _wait_for_text(browser, "已进入进化补给站")
    _click(browser, '[data-tab-scope="dashboard"][data-tab="feedback"]')
    _wait_for_text(browser, "已采纳")
    _assert_no_js_errors(browser)


def test_global_chat_opens_routes_and_runs_voc(streamlit_server, browser):
    _open_app(browser, streamlit_server)
    _click(browser, '[data-action="toggle-chat"]')
    _wait_for_text(browser, "读取企业画像、开荒包、知识库")

    _set_textarea_value(browser, "[data-chat-input]", "帮我调用 VOC Skill")
    _click(browser, '[data-action="send-chat"]')
    _wait_for_text(browser, "我可以直接调用 VOC 评论洞察 Skill")
    _wait_for_text(browser, "运行 VOC Skill")

    _click_text(browser, '[data-action="toggle-chat"]', "关闭")
    _click(browser, '[data-action="toggle-chat"]')
    _click(browser, '[data-action="chat-run-voc"]')
    _wait_for_text(browser, "VOC 评论洞察报告", timeout=20)
    _assert_no_js_errors(browser)
