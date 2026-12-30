window.ZunoReward = {
  enabled: true,
  async show() {
    if (typeof window.show_12600355 !== "function") return { completed: false };
    try {
      const res = await window.show_12600355();
      if (res && res.reward_event_type === "valued") {
        return { completed: true, id: "ztma-" + Date.now() };
      }
      return { completed: false };
    } catch {
      return { completed: false };
    }
  }
};
