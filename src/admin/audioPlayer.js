// src/admin/audioPlayer.js
// ---------------------------------------------------
// Captain Kai Audio Engine v2.0
// Fixed: Double-play, Glitchy/Indian-accent TTS, Memory Leaks
// ---------------------------------------------------

class KaiAudioEngine {
  constructor() {
    this.audioContext = null;
    this.currentSource = null;
    this.isSpeaking = false;
    this.voiceQueue = [];
    this.currentVoice = null;
    
    // Initialize AudioContext lazily to avoid autoplay policies
    this.initContext = this.initContext.bind(this);
  }

  initContext() {
    if (!this.audioContext) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      this.audioContext = new AudioCtx();
    }
    if (this.audioContext.state === 'suspended') {
      this.audioContext.resume();
    }
  }

  /**
   * Stop all current audio immediately and clean up
   */
  stopAll() {
    if (this.currentSource) {
      try {
        this.currentSource.onended = null;
        this.currentSource.stop();
      } catch (e) {
        // Source might already be stopped
      }
      this.currentSource = null;
    }
    this.isSpeaking = false;
    this.voiceQueue = [];
  }

  /**
   * Play a specific audio file (MP3/WAV) safely
   * @param {string} src - URL of the audio file
   */
  async playFile(src) {
    this.stopAll(); // Ensure no overlap
    this.initContext();

    try {
      const response = await fetch(src);
      const arrayBuffer = await response.arrayBuffer();
      const audioBuffer = await this.audioContext.decodeAudioData(arrayBuffer);

      const source = this.audioContext.createBufferSource();
      source.buffer = audioBuffer;
      source.connect(this.audioContext.destination);\n      
      this.currentSource = source;
      source.onended = () => {
        this.isSpeaking = false;
        this.currentSource = null;
        this.processQueue();
      };

      source.start(0);
      this.isSpeaking = true;
    } catch (err) {
      console.error('[KaiAudio] Failed to play file:', err);
      this.isSpeaking = false;
      this.processQueue();
    }
  }

  /**
   * Speak text using Web Speech API with strict voice filtering
   * @param {string} text - Text to speak
   * @param {object} options - { rate, pitch, voiceURI }
   */
  speak(text, options = {}) {
    if (!('speechSynthesis' in window)) {
      console.warn('[KaiAudio] Speech synthesis not supported');
      return;
    }

    // Queue the speech if already speaking
    if (this.isSpeaking) {
      this.voiceQueue.push({ text, options });
      return;
    }

    this.initContext();
    
    const utterance = new SpeechSynthesisUtterance(text);
    
    // CRITICAL FIX: Force specific voice to avoid random/Indian accents
    const voices = window.speechSynthesis.getVoices();
    const preferredVoice = voices.find(v => 
      v.name.includes('Amany') || // ar-SY-AmanyNeural (Syrian)
      v.name.includes('Layla') || // ar-LB-LaylaNeural (Lebanese)
      v.lang.startsWith('ar')     // Fallback to any Arabic
    );

    if (preferredVoice) {
      utterance.voice = preferredVoice;
      utterance.lang = preferredVoice.lang;
    } else {
      utterance.lang = 'ar-SY'; // Default to Syrian Arabic
    }

    utterance.rate = options.rate || 1.0;
    utterance.pitch = options.pitch || 1.0;
    
    utterance.onstart = () => {
      this.isSpeaking = true;
    };

    utterance.onend = () => {
      this.isSpeaking = false;
      this.processQueue();
    };

    utterance.onerror = (e) => {
      console.error('[KaiAudio] Speech error:', e);
      this.isSpeaking = false;
      this.processQueue();
    };

    window.speechSynthesis.speak(utterance);
  }

  processQueue() {
    if (this.voiceQueue.length > 0 && !this.isSpeaking) {
      const next = this.voiceQueue.shift();
      this.speak(next.text, next.options);
    }
  }
}

// Export singleton instance
export const kaiAudio = new KaiAudioEngine();
export default kaiAudio;
