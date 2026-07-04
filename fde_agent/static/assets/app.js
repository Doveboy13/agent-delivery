window.fdeDemo = {
  emit: function emit(eventName, payload) {
    window.dispatchEvent(new CustomEvent("fde-demo-event", { detail: { eventName, payload } }));
  },
  copyReport: async function copyReport(text) {
    if (!navigator.clipboard) return false;
    await navigator.clipboard.writeText(text || "");
    return true;
  },
  // 后端 URL 参数回传桥：HTML 组件按钮的标准 API
  // 用法：<button onclick="window.fdeDemo.goto('next_step')">下一步</button>
  //       <button onclick="window.fdeDemo.gotoStage('workbench')">进入工作台</button>
  // 后端 app.py 的 handle_url_action() 会解析 ?action=xxx 触发对应 session_state 变更
  goto: function goto(action) {
    var url = new URL(window.location.href);
    url.searchParams.set('action', action);
    window.location.href = url.toString();
  },
  gotoStage: function gotoStage(stage, setupStep) {
    var url = new URL(window.location.href);
    url.searchParams.set('stage', stage);
    if (setupStep !== undefined && setupStep !== null) {
      url.searchParams.set('setup_step', setupStep);
    }
    window.location.href = url.toString();
  }
};


