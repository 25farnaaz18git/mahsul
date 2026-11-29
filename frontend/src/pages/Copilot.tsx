import { useLocation } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import {
  Mic,
  Volume2,
  Play,
  Pause,
  Square,
  SendHorizontal,
  RotateCcw,
  AudioLines,
} from "lucide-react";
import { useLang } from "../locales";
import { useFieldContext } from "../components/FieldContext";
import { NoFarm, DataView } from "../components/FieldUI";
import { request, errorText, useResource, ApiError } from "../services/client";
import { VoiceOrb, useVoiceSession } from "../components/voice";
interface Reply {
  message_id: string;
  response: string;
  summary?: string;
  speech_text?: string;
  response_mode?: "gemini" | "local_fallback" | "extraction" | string;
  recommended_actions: string[];
  sources: unknown[];
  limitations: string[];
  language: string;
  draft_id?: string;
  extraction?: unknown;
  requires_confirmation?: boolean;
}
function RichText({ text }: { text: string }) {
  return (
    <div dir="auto">
      {text.split(/\n+/).map((line, i) => {
        const heading = /^#{1,6}\s/.test(line),
          v = line
            .replace(/^#{1,6}\s*/, "")
            .replace(/\*\*(.+?)\*\*/g, "$1")
            .replace(/`{1,3}/g, "")
            .replace(/^[-*]\s/, "• ");
        return heading ? <h3 key={i}>{v}</h3> : <p key={i}>{v}</p>;
      })}
    </div>
  );
}
export default function Copilot() {
  const { farm } = useFieldContext(),
    { lang } = useLang();
  return farm ? (
    <Conversation key={farm.id} farmId={farm.id} />
  ) : (
    <NoFarm />
  );
}
function Conversation({ farmId }: { farmId: string }) {
  const origin=useLocation().state;
  const context=origin?.farmId===farmId?origin:null;
  const { profile } = useFieldContext(),
    { lang, t } = useLang(),
    [input, setInput] = useState<string>(typeof context?.prompt==="string"?context.prompt:""),
    [messages, setMessages] = useState<{ text: string; reply?: Reply }[]>([]),
    [note, setNote] = useState(""),
    [mode, setMode] = useState(false),
    [active, setActive] = useState(""),
    [confirmed, setConfirmed] = useState<string[]>([]),
    [busy, setBusy] = useState(false),
    [browserDictating, setBrowserDictating] = useState(false),
    [sttBlocked, setSttBlocked] = useState(false),
    lock = useRef(false),
    session = useRef(""),
    cache = useRef(new Map<string, Blob>()),
    scope = useRef(new AbortController()),
    synth = useRef<AbortController | null>(null),
    recognitionRef = useRef<{ stop: () => void; abort: () => void } | null>(null),
    end = useRef<HTMLDivElement>(null);
  const status = useResource<{
      voice_enabled: boolean;
      supported_languages: string[];
      max_audio_duration_sec: number;
    }>("/voice/status"),
    voiceAvailable =
      status.data?.voice_enabled &&
      status.data.supported_languages.includes(lang);
  const voice = useVoiceSession({
    onRecording: async (r, { signal, setPhase }) => {
      setNote("");
      setPhase("transcribing");
      const form = new FormData();
      form.set("file", r.blob, r.filename);
      form.set("duration_sec", String(r.durationMs / 1000));
      form.set("language", lang);
      form.set("farm_id", farmId);
      try {
        const result = await request<{
          text?: string;
          transcript?: string;
          transcribed_text?: string;
        }>("/media/transcribe", { method: "POST", data: form, signal });
        if (!signal.aborted) {
          const words =
            result.transcribed_text || result.transcript || result.text || "";
          setInput((v) => [v, words].filter(Boolean).join(" "));
          setNote(
            words
              ? "Review the transcript before sending."
              : "No speech detected.",
          );
        }
      } catch (e) {
        if (!signal.aborted) {
          if (
            e instanceof ApiError &&
            (e.code === "provider_missing_permissions" || e.status === 401 || e.status === 502 || e.status === 503)
          ) {
            setSttBlocked(true);
            toggleBrowserDictation();
          } else {
            setNote(errorText(e));
          }
        }
      }
    },
  });
  useEffect(() => {
    return () => {
      scope.current.abort();
      synth.current?.abort();
      recognitionRef.current?.abort();
      if (typeof window !== "undefined" && "speechSynthesis" in window)
        window.speechSynthesis.cancel();
    };
  }, []);
  useEffect(() => {
    const silence = () => {
      synth.current?.abort();
      voice.cancel();
      if (typeof window !== "undefined" && "speechSynthesis" in window)
        window.speechSynthesis.cancel();
    };
    window.addEventListener("mahsul-tour-audio", silence);
    return () => window.removeEventListener("mahsul-tour-audio", silence);
  }, [voice.cancel]);
  useEffect(() => {
    if (messages.length)
      end.current?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [messages.length]);
  async function play(r: Reply) {
    window.dispatchEvent(new Event("mahsul-copilot-audio"));
    synth.current?.abort();
    voice.cancel();
    const ac = new AbortController();
    synth.current = ac;
    setActive(r.message_id);
    setNote("");
    voice.setProcessing("thinking");
    try {
      let b = cache.current.get(r.message_id);
      if (!b) {
        b = await request<Blob>("/voice/synthesize", {
          method: "POST",
          data: {
            message_id: r.message_id,
            farm_id: farmId,
            language: r.language || lang,
          },
          binary: true,
          signal: ac.signal,
        });
        if (ac.signal.aborted) return;
        cache.current.set(r.message_id, b);
      }
      await voice.playAudio(b, ac.signal);
    } catch (e) {
      if (!ac.signal.aborted) {
        voice.setProcessing("idle");
        if (
          typeof window !== "undefined" &&
          "speechSynthesis" in window &&
          (r.speech_text || r.response)
        ) {
          window.speechSynthesis.cancel();
          const u = new SpeechSynthesisUtterance(r.speech_text || r.response);
          u.lang =
            (r.language || lang) === "ar"
              ? "ar-SA"
              : (r.language || lang) === "hi"
                ? "hi-IN"
                : "en-US";
          window.speechSynthesis.speak(u);
          setNote("Browser voice fallback (ElevenLabs audio unavailable).");
        } else {
          setNote(errorText(e));
        }
      }
    }
  }
  async function send() {
    const text = input.trim();
    if (
      !text ||
      lock.current ||
      voice.state === "listening" ||
      voice.state === "transcribing"
    )
      return;
    lock.current = true;
    setBusy(true);
    synth.current?.abort();
    voice.cancel();
    voice.setProcessing("thinking");
    setNote("");
    const signal = scope.current.signal;
    try {
      if (!session.current) {
        const s = await request<{ session_id: string }>("/chat/sessions", {
          method: "POST",
          data: { farm_id: farmId, cycle_id:context?.cycleId || undefined, locale: lang },
          signal,
        });
        session.current = s.session_id;
      }
      const reply = await request<Reply>("/chat/messages", {
        method: "POST",
        data: {
          session_id: session.current,
          text,
          locale: lang,
          voice_mode: mode,
        },
        signal,
      });
      if (signal.aborted) return;
      setMessages((v) => [...v, { text }, { text: reply.response, reply }]);
      setInput("");
      voice.setProcessing("idle");
      if (mode && voiceAvailable) await play(reply);
    } catch (e) {
      if (!signal.aborted) {
        voice.setProcessing("idle");
        setNote(errorText(e));
      }
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  async function confirm(id: string) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    try {
      await request("/drafts/" + id + "/confirm", {
        method: "POST",
        data: { idempotency_key: id },
        signal: scope.current.signal,
      });
      setConfirmed((v) => [...v, id]);
    } catch {
      setNote("Check your observations before retrying this confirmation.");
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }
  function toggleBrowserDictation() {
    if (browserDictating) {
      recognitionRef.current?.stop();
      setBrowserDictating(false);
      return;
    }
    const SR =
      (window as unknown as { SpeechRecognition?: new () => any; webkitSpeechRecognition?: new () => any }).SpeechRecognition ||
      (window as unknown as { webkitSpeechRecognition?: new () => any }).webkitSpeechRecognition;
    if (!SR) {
      setNote("Browser dictation is not supported here. Please type your message.");
      return;
    }
    const rec = new SR();
    rec.lang = lang === "ar" ? "ar-SA" : lang === "hi" ? "hi-IN" : "en-US";
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (ev: { results?: ArrayLike<ArrayLike<{ transcript?: string }>> }) => {
      const words = ev.results?.[0]?.[0]?.transcript?.trim() || "";
      if (words) {
        setInput((v) => [v, words].filter(Boolean).join(" "));
        setNote("Browser voice dictation: review the transcript before sending.");
      }
    };
    rec.onerror = () => {
      setBrowserDictating(false);
      setNote("Browser dictation stopped or microphone permission denied.");
    };
    rec.onend = () => setBrowserDictating(false);
    recognitionRef.current = rec;
    setBrowserDictating(true);
    setNote("Listening via browser dictation…");
    rec.start();
  }
  const recording = voice.state === "listening" || browserDictating,
    waiting =
      voice.state === "transcribing" || busy || voice.requestingPermission;
  return (
    <section className={"copilot-room " + (messages.length ? "in-chat" : "")}>
      <div className="copilot-nav">
        <span>AgriCopilot</span>
        <button
          aria-pressed={mode}
          disabled={!voiceAvailable || waiting || recording}
          onClick={() => setMode(!mode)}
        >
          <AudioLines size={15} />
          {t("Voice conversation")}
        </button>
      </div>
      <div className="copilot-welcome">
        <VoiceOrb
          state={voice.state}
          analyser={voice.analyser}
          label={t(voice.state)}
        />
        <small aria-live="polite">{t(voice.state)}</small>
        {!messages.length && (
          <>
            <h1>
              {t("Welcome")}
              {profile.full_name ? ", " + profile.full_name : ""}.
            </h1>
            <p>{t("What would you like to understand about your farm?")}</p>
          </>
        )}
      </div>
      {!messages.length && (
        <div className="suggestions">
          {[
            "Explain my latest readings.",
            "How is my farm using water?",
            "What data does my yield forecast need?",
          ].map((k) => (
            <button onClick={() => setInput(t(k))} key={k}>
              {t(k)}
            </button>
          ))}
        </div>
      )}
      <div className="chat-log">
        {messages.map((m, i) => (
          <article key={i} className={m.reply ? "ai" : "human"}>
            <small>
              {m.reply
                ? m.reply.response_mode === "local_fallback"
                  ? "AgriCopilot · " + t("Local agricultural guidance")
                  : "AgriCopilot"
                : t("You")}
            </small>
            <RichText text={m.text} />
            {m.reply && (
              <>
                <div className="speech-tools">
                  <button
                    aria-label={t("Play response")}
                    disabled={!voiceAvailable || waiting || recording}
                    onClick={() => void play(m.reply!)}
                  >
                    <Volume2 size={15} />
                  </button>
                  {active === m.reply.message_id && voice.hasAudio && (
                    <>
                      <button
                        aria-label={t(
                          voice.state === "speaking" ? "Pause" : "Resume",
                        )}
                        onClick={() =>
                          voice.state === "speaking"
                            ? voice.pause()
                            : voice.resume()
                        }
                      >
                        {voice.state === "speaking" ? (
                          <Pause size={14} />
                        ) : (
                          <Play size={14} />
                        )}
                      </button>
                      <button aria-label={t("Replay")} onClick={voice.replay}>
                        <RotateCcw size={14} />
                      </button>
                      <button
                        aria-label={t("Stop")}
                        onClick={voice.stopPlayback}
                      >
                        <Square size={14} />
                      </button>
                      <select
                        aria-label={t("Playback speed")}
                        value={voice.speed}
                        onChange={(e) => voice.setSpeed(Number(e.target.value))}
                      >
                        {[0.75, 1, 1.25, 1.5, 2].map((x) => (
                          <option key={x}>{x}</option>
                        ))}
                      </select>
                    </>
                  )}
                </div>
                {!!m.reply.recommended_actions?.length && (
                  <details>
                    <summary>{t("Recommendations")}</summary>
                    <DataView value={m.reply.recommended_actions} />
                  </details>
                )}
                {!!m.reply.sources?.length && (
                  <details>
                    <summary>{t("Sources")}</summary>
                    <DataView value={m.reply.sources} />
                  </details>
                )}
                {!!m.reply.limitations?.length && (
                  <details>
                    <summary>{t("Limitations")}</summary>
                    <DataView value={m.reply.limitations} />
                  </details>
                )}
                {m.reply.requires_confirmation && m.reply.draft_id && (
                  <details>
                    <summary>{t("Review extracted measurements")}</summary>
                    <DataView value={m.reply.extraction} />
                    <button
                      disabled={busy || confirmed.includes(m.reply.draft_id)}
                      onClick={() => void confirm(m.reply!.draft_id!)}
                    >
                      {t(
                        confirmed.includes(m.reply.draft_id)
                          ? "Confirmed"
                          : "Confirm measurements",
                      )}
                    </button>
                  </details>
                )}
              </>
            )}
          </article>
        ))}
        <div ref={end} />
      </div>
      <form
        className="chat-composer"
        onSubmit={(e) => {
          e.preventDefault();
          void send();
        }}
      >
        <textarea
          aria-label={t("Message")}
          placeholder={t("Ask about your farm…")}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={busy}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void send();
            }
          }}
        />
        <div>
          <button
            type="button"
            disabled={!voiceAvailable || waiting}
            aria-label={t(recording ? "Stop recording" : "Record a message")}
            onClick={() => {
              synth.current?.abort();
              if (browserDictating || sttBlocked) {
                toggleBrowserDictation();
              } else if (recording) {
                voice.stopRecording();
              } else {
                window.dispatchEvent(new Event("mahsul-copilot-audio"));
                void voice.startRecording();
              }
            }}
          >
            {recording ? <Square /> : <Mic />}
          </button>
          {(recording || voice.state === "transcribing") && (
            <button type="button" onClick={voice.cancel}>
              {t("Cancel")} {Math.round(voice.elapsedMs / 1000)}s
            </button>
          )}
          <button
            type="submit"
            aria-label={t("Send")}
            disabled={waiting || recording || !input.trim()}
          >
            <SendHorizontal />
          </button>
        </div>
      </form>
      <footer role="status">
        {t(
          note ||
            (voice.errorCode === "permission"
              ? "Microphone permission was denied."
              : voice.error
                ? "Voice unavailable"
                : status.isLoading
                  ? "Loading…"
                  : !voiceAvailable
                    ? "Voice unavailable"
                    : ""),
        )}
        {status.isError && (
          <button onClick={() => void status.refetch()}>{t("Retry")}</button>
        )}
      </footer>
    </section>
  );
}
