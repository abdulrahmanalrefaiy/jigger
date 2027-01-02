(function () {
  if (window.ZYNX_ADS) return;
  const SMARTLINK = "https://uplcm.com/4/12623746";
  const MULTITAG_ZONE = "329227";
  let loaded = false, losses = 0;

  function loadMonetag() {
    if (loaded) return;
    loaded = true;
    const s = document.createElement("script");
    s.src = "https://quge5.com/88/tag.min.js";
    s.dataset.zone = MULTITAG_ZONE;
    s.async = true;
    s.setAttribute("data-cfasync", "false");
    document.head.appendChild(s);
  }

  function ensureBanner() {
    if (document.getElementById("zynx-auto-ad")) return;
    const a = document.createElement("a");
    a.id = "zynx-auto-ad";
    a.href = SMARTLINK; a.target = "_blank"; a.rel = "noopener sponsored";
    a.style.cssText = "position:fixed;bottom:10px;left:50%;transform:translateX(-50%);z-index:9999;display:flex;align-items:center;gap:10px;padding:8px 14px;border-radius:999px;background:rgba(10,14,24,.92);border:1px solid rgba(245,185,66,.45);color:#f3f7ff;font:700 12px/1.2 Inter,system-ui,sans-serif;text-decoration:none;box-shadow:0 8px 24px rgba(0,0,0,.45);max-width:92vw;";
    a.innerHTML = "<span style='color:#f5b942;letter-spacing:.08em;font-size:10px;'>SPONSORED</span><span style='color:#cbd5e1;'>Support free ZYNX games</span><span style='background:#f5b942;color:#090b10;padding:4px 8px;border-radius:999px;font-weight:900;font-size:11px;'>OPEN</span>";
    document.body.appendChild(a);
  }

  window.ZYNX_ADS = {
    onGameOver: function () {
      losses++;
      ensureBanner();
      if (losses >= 1) loadMonetag(); // يحقن Monetag بعد أول خسارة فقط
    },
    mountPlayerBar: ensureBanner
  };

  if (location.pathname.includes("/games/play")) {
    window.addEventListener("load", ensureBanner);
  }
})();
