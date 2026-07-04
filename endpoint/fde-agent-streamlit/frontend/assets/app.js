window.fdeDemo = {
  emit: function emit(eventName, payload) {
    window.dispatchEvent(new CustomEvent("fde-demo-event", { detail: { eventName, payload } }));
  },
  copyReport: async function copyReport(text) {
    if (!navigator.clipboard) return false;
    await navigator.clipboard.writeText(text || "");
    return true;
  }
};

