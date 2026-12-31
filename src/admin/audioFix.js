export function playSound(audioEl){
  if (!audioEl) return;
  // إيقاف أي تشغيل سابق
  audioEl.pause();
  audioEl.currentTime = 0;
  // تشغيل جديد فقط إذا كان جاهزاً
  if (audioEl.paused) {
    audioEl.play().catch(e=>console.warn('Audio play error',e));
  }
}
