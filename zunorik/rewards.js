window.ZunoReward = {
  enabled: true,
  _last: 0,
  async show() {
    const now = Date.now();
    if (now - this._last < 60000) return { completed: false };
    this._last = now;
    window.open("https://uplcm.com/4/12592003", "_blank", "noopener,noreferrer");
    await new Promise(r => setTimeout(r, 1500));
    return { completed: true, id: "zsm-" + now };
  }
};
