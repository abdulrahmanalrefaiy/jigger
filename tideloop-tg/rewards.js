// فعّل هذا الملف بعد إنشاء Telegram Mini App Zone في لوحة Monetag
// ضع رقم الـ ZONE مكان 0000000 وحوّل enabled إلى true
window.TideReward = {
  enabled: false,
  async show() {
    if (typeof window.show_0000000 !== "function") return { completed: false };
    try {
      const res = await window.show_0000000();
      if (res && res.reward_event_type === "valued") {
        return { completed: true, id: "tma-" + Date.now() };
      }
      return { completed: false };
    } catch {
      return { completed: false };
    }
  }
};
