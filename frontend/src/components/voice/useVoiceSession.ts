import { useEffect, useRef, useState, useSyncExternalStore } from "react";

export type VoiceState =
  | "idle"
  | "listening"
  | "transcribing"
  | "thinking"
  | "speaking"
  | "paused"
  | "error";
export type VoiceErrorCode =
  | "permission"
  | "insecure"
  | "unavailable"
  | "unsupported"
  | "recording"
  | "empty"
  | "processing"
  | "autoplay"
  | "playback";
export interface VoiceRecording {
  blob: Blob;
  filename: string;
  durationMs: number;
}
export interface VoiceProcessingContext {
  signal: AbortSignal;
  setPhase: (phase: "transcribing" | "thinking") => void;
}
export interface VoiceSessionOptions {
  onRecording: (
    recording: VoiceRecording,
    context: VoiceProcessingContext,
  ) => void | Promise<void>;
}
interface VoiceSnapshot {
  state: VoiceState;
  error: string | null;
  errorCode: VoiceErrorCode | null;
  analyser: AnalyserNode | null;
  elapsedMs: number;
  speed: number;
  hasAudio: boolean;
  requestingPermission: boolean;
}
export const RECORDING_LIMIT_MS = 60_000;
const initial: VoiceSnapshot = {
  state: "idle",
  error: null,
  errorCode: null,
  analyser: null,
  elapsedMs: 0,
  speed: 1,
  hasAudio: false,
  requestingPermission: false,
};
const mediaTypes = [
  "audio/webm;codecs=opus",
  "audio/ogg;codecs=opus",
  "audio/mp4;codecs=mp4a.40.2",
  "audio/mp4",
  "audio/webm",
];

function extension(mime: string) {
  if (/mp4|aac/i.test(mime)) return "m4a";
  if (/webm/i.test(mime)) return "webm";
  if (/ogg/i.test(mime)) return "ogg";
  if (/wav/i.test(mime)) return "wav";
  if (/mpeg/i.test(mime)) return "mp3";
  return "bin";
}

interface Capture {
  recorder: MediaRecorder;
  stream: MediaStream;
  source: MediaStreamAudioSourceNode;
  analyser: AnalyserNode;
  started: number;
  durationMs?: number;
  clock: number;
  limit: number;
  parts: Blob[];
}
interface Player {
  audio: HTMLAudioElement;
  url: string;
  source?: MediaElementAudioSourceNode;
  analyser?: AnalyserNode;
}

class VoiceController {
  private snapshot = initial;
  private listeners = new Set<() => void>();
  private context?: AudioContext;
  private capture?: Capture;
  private player?: Player;
  private operation?: AbortController;
  private generation = 0;
  private playAttempt = 0;

  constructor(private deliver: VoiceSessionOptions["onRecording"]) {}

  subscribe = (fn: () => void) => {
    this.listeners.add(fn);
    return () => {
      this.listeners.delete(fn);
    };
  };
  getSnapshot = () => this.snapshot;

  private update(fields: Partial<VoiceSnapshot>) {
    this.snapshot = { ...this.snapshot, ...fields };
    for (const listener of this.listeners) listener();
  }
  private fail(code: VoiceErrorCode, message: string) {
    this.update({
      state: "error",
      error: message,
      errorCode: code,
      analyser: null,
      requestingPermission: false,
    });
    return false;
  }
  private getContext() {
    if (this.context && this.context.state !== "closed") return this.context;
    const Audio =
      window.AudioContext ||
      (window as Window & { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!Audio) throw new Error("Web Audio is unavailable in this browser.");
    this.context = new Audio();
    return this.context;
  }
  private makeAnalyser(context: AudioContext) {
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    analyser.smoothingTimeConstant = 0.67;
    return analyser;
  }
  private releaseCapture() {
    const capture = this.capture;
    if (!capture) return;
    this.capture = undefined;
    window.clearInterval(capture.clock);
    window.clearTimeout(capture.limit);
    capture.recorder.ondataavailable = null;
    capture.recorder.onerror = null;
    capture.recorder.onstop = null;
    if (capture.recorder.state !== "inactive") capture.recorder.stop();
    for (const track of capture.stream.getTracks()) {
      track.onended = null;
      track.stop();
    }
    capture.source.disconnect();
    capture.analyser.disconnect();
  }
  private releasePlayer() {
    ++this.playAttempt;
    const player = this.player;
    if (!player) return;
    this.player = undefined;
    player.audio.onended = null;
    player.audio.onerror = null;
    player.audio.pause();
    player.source?.disconnect();
    player.analyser?.disconnect();
    player.audio.removeAttribute("src");
    player.audio.load();
    URL.revokeObjectURL(player.url);
  }
  private abortOperation() {
    this.operation?.abort();
    this.operation = undefined;
  }
  clearError = () => {
    this.update({
      error: null,
      errorCode: null,
      state: this.snapshot.state === "error" ? "idle" : this.snapshot.state,
    });
  };
  cancel = () => {
    ++this.generation;
    this.abortOperation();
    this.releaseCapture();
    this.releasePlayer();
    this.update({ ...initial, speed: this.snapshot.speed });
  };
  dispose = () => {
    this.cancel();
    if (this.context && this.context.state !== "closed")
      void this.context.close().catch(() => {});
    this.context = undefined;
  };
  startRecording = async (): Promise<boolean> => {
    if (this.snapshot.requestingPermission || this.capture) return false;
    this.cancel();
    const generation = this.generation;
    if (!window.isSecureContext)
      return this.fail(
        "insecure",
        "Microphone access requires HTTPS or localhost.",
      );
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    )
      return this.fail(
        "unsupported",
        "This browser does not support microphone recording.",
      );
    this.update({ requestingPermission: true });
    let stream: MediaStream | undefined;
    try {
      const context = this.getContext();
      // Unlock Web Audio during the initiating gesture. Microphone audio never connects to speakers.
      void context.resume().catch(() => {});
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          channelCount: 1,
        },
        video: false,
      });
      if (this.generation !== generation) {
        stream.getTracks().forEach((t) => t.stop());
        return false;
      }
      const mime = mediaTypes.find((type) =>
        MediaRecorder.isTypeSupported?.(type),
      );
      const recorder = new MediaRecorder(
        stream,
        mime ? { mimeType: mime } : undefined,
      );
      const source = context.createMediaStreamSource(stream),
        analyser = this.makeAnalyser(context);
      source.connect(analyser);
      const capture: Capture = {
        recorder,
        source,
        analyser,
        stream,
        started: performance.now(),
        parts: [],
        clock: 0,
        limit: 0,
      };
      this.capture = capture;
      recorder.ondataavailable = (event) => {
        if (this.capture !== capture) return;
        if (event.data.size) capture.parts.push(event.data);
        if (performance.now() - capture.started >= RECORDING_LIMIT_MS)
          this.stopRecording();
      };
      recorder.onerror = () => {
        if (this.capture !== capture) return;
        this.releaseCapture();
        this.fail(
          "recording",
          "Recording was interrupted. Check the microphone and try again.",
        );
      };
      recorder.onstop = () => {
        if (this.capture === capture) void this.finalizeRecording(capture);
      };
      for (const track of stream.getAudioTracks())
        track.onended = () => {
          if (this.capture === capture) this.stopRecording();
        };
      recorder.start(240);
      capture.clock = window.setInterval(() => {
        if (this.capture === capture)
          this.update({
            elapsedMs: Math.min(
              RECORDING_LIMIT_MS,
              performance.now() - capture.started,
            ),
          });
      }, 180);
      capture.limit = window.setTimeout(this.stopRecording, RECORDING_LIMIT_MS);
      this.update({
        state: "listening",
        analyser,
        elapsedMs: 0,
        requestingPermission: false,
      });
      return true;
    } catch (error) {
      stream?.getTracks().forEach((track) => track.stop());
      if (this.generation !== generation) return false;
      this.releaseCapture();
      const name = error instanceof Error ? error.name : "";
      if (name === "NotAllowedError" || name === "SecurityError")
        return this.fail(
          "permission",
          "Microphone access was denied. Allow it in browser settings to record.",
        );
      if (
        name === "NotFoundError" ||
        name === "NotReadableError" ||
        name === "AbortError"
      )
        return this.fail(
          "unavailable",
          "The microphone is unavailable. Check the device and try again.",
        );
      return this.fail(
        "recording",
        error instanceof Error
          ? error.message
          : "The microphone could not start.",
      );
    }
  };
  stopRecording = () => {
    const record = this.capture;
    if (!record || record.recorder.state === "inactive") return;
    record.durationMs = Math.min(
      RECORDING_LIMIT_MS,
      performance.now() - record.started,
    );
    window.clearInterval(record.clock);
    window.clearTimeout(record.limit);
    record.recorder.stop();
    this.update({
      state: "transcribing",
      analyser: null,
      elapsedMs: record.durationMs,
    });
  };
  private async finalizeRecording(record: Capture) {
    const durationMs =
      record.durationMs ??
      Math.min(RECORDING_LIMIT_MS, performance.now() - record.started);
    const mime =
      record.recorder.mimeType ||
      record.parts.find((part) => part.type)?.type ||
      "application/octet-stream";
    const blob = new Blob(record.parts, { type: mime });
    this.releaseCapture();
    if (!blob.size) {
      this.fail("empty", "The microphone returned an empty recording.");
      return;
    }
    const operation = new AbortController();
    this.operation = operation;
    this.update({
      state: "transcribing",
      analyser: null,
      elapsedMs: durationMs,
    });
    const current = () =>
      this.operation === operation && !operation.signal.aborted;
    try {
      await this.deliver(
        {
          blob,
          filename: "mahsul-voice-" + Date.now() + "." + extension(mime),
          durationMs,
        },
        {
          signal: operation.signal,
          setPhase: (phase) => {
            if (current()) this.setProcessing(phase);
          },
        },
      );
      if (
        current() &&
        ["thinking", "transcribing"].includes(this.snapshot.state)
      )
        this.update({ state: "idle" });
    } catch (error) {
      if (current())
        this.fail(
          "processing",
          error instanceof Error
            ? error.message
            : "The voice request could not be completed.",
        );
    } finally {
      if (this.operation === operation) this.operation = undefined;
    }
  }
  setProcessing = (phase: "transcribing" | "thinking" | "idle") => {
    if (phase === "idle") {
      if (["thinking", "transcribing"].includes(this.snapshot.state))
        this.update({ state: "idle", analyser: null });
      return;
    }
    if (this.capture || this.snapshot.requestingPermission) return;
    this.pause();
    this.update({ state: phase, analyser: null, error: null, errorCode: null });
  };
  playAudio = async (blob: Blob, signal?: AbortSignal): Promise<boolean> => {
    if (signal?.aborted || this.capture || this.snapshot.requestingPermission)
      return false;
    this.releasePlayer();
    this.update({ hasAudio: false, analyser: null });
    if (!blob.size) return this.fail("empty", "The audio response was empty.");
    try {
      const url = URL.createObjectURL(blob);
      const audio = new Audio();
      this.player = { audio, url };
      audio.preload = "auto";
      audio.src = url;
      audio.playbackRate = this.snapshot.speed;
      const player = this.player;
      const context = this.getContext();
      player.source = context.createMediaElementSource(audio);
      player.analyser = this.makeAnalyser(context);
      player.source.connect(player.analyser);
      player.analyser.connect(context.destination);
      audio.onended = () => {
        if (this.player === player)
          this.update({ state: "idle", analyser: null });
      };
      audio.onerror = () => {
        if (this.player !== player) return;
        this.releasePlayer();
        this.update({ hasAudio: false });
        this.fail("playback", "The audio response could not be decoded.");
      };
      this.update({ hasAudio: true, error: null, errorCode: null });
      return await this.resume();
    } catch (error) {
      this.releasePlayer();
      this.update({ hasAudio: false });
      return this.fail(
        "playback",
        error instanceof Error ? error.message : "Playback is unavailable.",
      );
    }
  };
  pause = () => {
    const player = this.player;
    if (!player) return;
    ++this.playAttempt;
    player.audio.pause();
    this.update({ state: "paused", analyser: null });
  };
  resume = async (): Promise<boolean> => {
    const player = this.player;
    if (!player || this.capture || this.snapshot.requestingPermission)
      return false;
    const attempt = ++this.playAttempt;
    const current = () =>
      this.player === player && attempt === this.playAttempt;
    try {
      player.audio.playbackRate = this.snapshot.speed;
      // Call both before the first await to preserve a browser's transient user activation.
      const activation = this.getContext().resume();
      const play = player.audio.play();
      await Promise.all([activation, play]);
      if (!current()) return false;
      this.update({
        state: "speaking",
        analyser: player.analyser ?? null,
        error: null,
        errorCode: null,
      });
      return true;
    } catch (error) {
      if (!current()) return false;
      player.audio.pause();
      if (error instanceof Error && error.name === "NotAllowedError") {
        this.update({
          state: "paused",
          analyser: null,
          error: "Press play to hear the response.",
          errorCode: "autoplay",
        });
        return false;
      }
      return this.fail(
        "playback",
        error instanceof Error ? error.message : "Audio playback failed.",
      );
    }
  };
  replay = async () => {
    if (!this.player) return false;
    this.player.audio.currentTime = 0;
    return await this.resume();
  };
  stopPlayback = () => {
    const player = this.player;
    if (!player) return;
    ++this.playAttempt;
    player.audio.pause();
    player.audio.currentTime = 0;
    this.update({ state: "idle", analyser: null });
  };
  setSpeed = (rate: number) => {
    if (!Number.isFinite(rate)) return;
    const speed = Math.min(2, Math.max(0.5, rate));
    if (this.player) this.player.audio.playbackRate = speed;
    this.update({ speed });
  };
}

export function useVoiceSession(options: VoiceSessionOptions) {
  const deliver = useRef(options.onRecording);
  useEffect(() => {
    deliver.current = options.onRecording;
  }, [options.onRecording]);
  const [controller] = useState(
    () =>
      new VoiceController((recording, context) =>
        deliver.current(recording, context),
      ),
  );
  const snapshot = useSyncExternalStore(
    controller.subscribe,
    controller.getSnapshot,
    controller.getSnapshot,
  );
  useEffect(() => {
    window.addEventListener("pagehide", controller.dispose);
    return () => {
      window.removeEventListener("pagehide", controller.dispose);
      controller.dispose();
    };
  }, [controller]);
  return {
    ...snapshot,
    startRecording: controller.startRecording,
    stopRecording: controller.stopRecording,
    cancel: controller.cancel,
    setProcessing: controller.setProcessing,
    playAudio: controller.playAudio,
    pause: controller.pause,
    resume: controller.resume,
    replay: controller.replay,
    stopPlayback: controller.stopPlayback,
    setSpeed: controller.setSpeed,
    clearError: controller.clearError,
  };
}
