import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, api } from '../api/client';

export type VoiceMode = 'server' | 'browser' | 'none';

// Minimal typing for the Web Speech API (not in lib.dom for all browsers).
interface SpeechRecognitionLike {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((e: { resultIndex: number; results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void) | null;
  onend: (() => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  start(): void;
  stop(): void;
}

function speechRecognitionCtor(): (new () => SpeechRecognitionLike) | null {
  const w = window as unknown as Record<string, unknown>;
  return (w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null) as (new () => SpeechRecognitionLike) | null;
}

/**
 * Voice capture with graceful fallbacks:
 * server transcription (MediaRecorder → /api/voice/transcribe) → browser speech recognition → typing.
 * Exposes a live microphone level (0–1) for the listening orb.
 */
export function useVoice(serverAvailable: boolean, onText: (text: string, final: boolean) => void) {
  const [mode, setMode] = useState<VoiceMode>('none');
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState(false);
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const recorder = useRef<MediaRecorder | null>(null);
  const recognition = useRef<SpeechRecognitionLike | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const raf = useRef<number>(0);
  const audioCtx = useRef<AudioContext | null>(null);
  const onTextRef = useRef(onText);
  onTextRef.current = onText;

  useEffect(() => {
    const canRecord = typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia;
    // Prefer live on-device recognition: words appear while you speak and it needs no API.
    setMode(speechRecognitionCtor() ? 'browser' : serverAvailable && canRecord ? 'server' : 'none');
  }, [serverAvailable]);

  const stopMeter = useCallback(() => {
    cancelAnimationFrame(raf.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    audioCtx.current?.close().catch(() => undefined);
    audioCtx.current = null;
    setLevel(0);
  }, []);

  const startMeter = useCallback(async () => {
    const media = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.current = media;
    const ctx = new AudioContext();
    audioCtx.current = ctx;
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;
    ctx.createMediaStreamSource(media).connect(analyser);
    const buf = new Uint8Array(analyser.frequencyBinCount);
    const loop = () => {
      analyser.getByteFrequencyData(buf);
      const avg = buf.reduce((a, b) => a + b, 0) / buf.length;
      setLevel(Math.min(1, avg / 90));
      raf.current = requestAnimationFrame(loop);
    };
    loop();
    return media;
  }, []);

  const startBrowser = useCallback(() => {
    const Ctor = speechRecognitionCtor();
    if (!Ctor) return;
    const rec = new Ctor();
    rec.continuous = true;
    rec.interimResults = true;
    rec.lang = navigator.language || 'en-IN';
    let finalText = '';
    rec.onresult = (e) => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += r[0].transcript + ' ';
        else interim += r[0].transcript;
      }
      onTextRef.current((finalText + interim).trim(), false);
    };
    rec.onerror = (e) => {
      const messages: Record<string, string> = {
        'not-allowed': 'Microphone permission was denied. Allow it in the address bar, or type instead',
        network: 'Speech recognition needs internet (use Chrome or Edge). You can type instead',
        'no-speech': 'No speech heard. Tap the mic and try again',
        'audio-capture': 'No microphone found. You can type instead',
      };
      setError(messages[e.error] ?? `Speech recognition: ${e.error}`);
    };
    rec.onend = () => {
      setListening(false);
      stopMeter();
      if (finalText.trim()) onTextRef.current(finalText.trim(), true);
    };
    recognition.current = rec;
    rec.start();
    startMeter().catch(() => undefined);
    setListening(true);
  }, [startMeter, stopMeter]);

  const start = useCallback(async () => {
    setError(null);
    if (mode === 'browser') return startBrowser();
    if (mode !== 'server') return;
    try {
      const media = await startMeter();
      const chunks: Blob[] = [];
      const rec = new MediaRecorder(media);
      rec.ondataavailable = (e) => {
        if (e.data.size) chunks.push(e.data);
      };
      rec.onstop = async () => {
        stopMeter();
        setListening(false);
        setBusy(true);
        try {
          const { text } = await api.transcribe(new Blob(chunks, { type: (rec.mimeType || 'audio/webm').split(';')[0] }));
          onTextRef.current(text, true);
        } catch (err) {
          setMode(speechRecognitionCtor() ? 'browser' : 'none');
          setError(
            err instanceof ApiError && err.status === 503
              ? 'Server transcription is not configured. Switched to on-device recognition'
              : 'Server transcription failed. Tap the mic to try on-device recognition, or type instead',
          );
        } finally {
          setBusy(false);
        }
      };
      recorder.current = rec;
      rec.start();
      setListening(true);
    } catch {
      stopMeter();
      setError('Could not access the microphone. You can type instead');
    }
  }, [mode, startBrowser, startMeter, stopMeter]);

  const stop = useCallback(() => {
    if (recorder.current?.state === 'recording') recorder.current.stop();
    recognition.current?.stop();
    recorder.current = null;
    recognition.current = null;
  }, []);

  useEffect(
    () => () => {
      if (recorder.current?.state === 'recording') recorder.current.stop();
      recognition.current?.stop();
      stopMeter();
    },
    [stopMeter],
  );

  return { mode, listening, busy, level, error, start, stop };
}
