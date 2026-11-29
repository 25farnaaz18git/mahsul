import { memo, useEffect, useId, useRef, type CSSProperties } from "react";
import type { VoiceState } from "./useVoiceSession";
import "./voice-orb.css";

export interface VoiceOrbProps {
  state: VoiceState;
  analyser?: AnalyserNode | null;
  className?: string;
  style?: CSSProperties;
  /** Supply a localized description when the adjacent interface has no equivalent status. */
  label?: string;
}

/** Fixed optical surfaces. Only the separate analyser layer represents an audio signal. */
const Glass = memo(function Glass({ id }: { id: string }) {
  const ref = (name: string) => "url(#" + id + name + ")";
  return (
    <svg className="av-orb-glass" viewBox="0 0 260 260" aria-hidden="true">
      <defs>
        <radialGradient id={id + "body"} cx=".35" cy=".22" r=".93">
          <stop stopColor="#b8fff0" />
          <stop offset=".19" stopColor="#58cdb5" />
          <stop offset=".38" stopColor="#128e7d" />
          <stop offset=".63" stopColor="#095d51" />
          <stop offset=".83" stopColor="#0b473e" />
          <stop offset=".92" stopColor="#0b8173" />
          <stop offset="1" stopColor="#4bd0b3" />
        </radialGradient>
        <radialGradient id={id + "deep"} cx=".55" cy=".62" r=".64">
          <stop stopColor="#032d28" stopOpacity=".92" />
          <stop offset=".53" stopColor="#053e34" stopOpacity=".48" />
          <stop offset="1" stopColor="#073b31" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={id + "ribbon"} x1="0" y1="1" x2=".84" y2=".1">
          <stop stopColor="#a5e89a" stopOpacity=".07" />
          <stop offset=".2" stopColor="#97ffc7" stopOpacity=".94" />
          <stop offset=".37" stopColor="#3cccb3" stopOpacity=".58" />
          <stop offset=".57" stopColor="#126753" stopOpacity=".06" />
          <stop offset=".82" stopColor="#79eed4" stopOpacity=".68" />
          <stop offset="1" stopColor="#e3ffdf" stopOpacity=".9" />
        </linearGradient>
        <linearGradient id={id + "inner"} x1="0" y1=".8" x2="1" y2=".3">
          <stop stopColor="#d9ffba" />
          <stop offset=".19" stopColor="#72d99c" />
          <stop offset=".52" stopColor="#156c6b" />
          <stop offset=".8" stopColor="#36c1ac" />
          <stop offset="1" stopColor="#bbfee5" />
        </linearGradient>
        <linearGradient id={id + "shine"} x1=".15" y1="0" x2=".65" y2="1">
          <stop stopColor="#f4fff2" stopOpacity=".97" />
          <stop offset=".54" stopColor="#c6ffed" stopOpacity=".55" />
          <stop offset="1" stopColor="#c7fff3" stopOpacity="0" />
        </linearGradient>
        <radialGradient id={id + "radial"}>
          <stop stopColor="#d5ffad" stopOpacity=".82" />
          <stop offset="1" stopColor="#adffb0" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={id + "rim"} x1=".14" y1=".05" x2=".85" y2="1">
          <stop stopColor="#e5ffdc" />
          <stop offset=".18" stopColor="#adefd8" />
          <stop offset=".42" stopColor="#215a51" />
          <stop offset=".75" stopColor="#426e59" />
          <stop offset=".98" stopColor="#c5ffa7" />
        </linearGradient>
        <clipPath id={id + "clip"}>
          <circle cx="130" cy="127" r="100" />
        </clipPath>
      </defs>
      <g className="av-orb-lens">
        <circle cx="130" cy="127" r="101" fill={ref("rim")} />
        <circle cx="130" cy="127" r="99.6" fill={ref("body")} />
        <g clipPath={ref("clip")}>
          <circle cx="130" cy="127" r="100" fill={ref("deep")} />
          <g className="av-orb-refraction">
            <ellipse cx="85" cy="210" rx="58" ry="42" fill={ref("radial")} />
            <path
              d="M20 126C60 170 82 153 93 106C101 74 134 36 189 38C167 48 145 64 130 98C108 148 144 175 184 173C158 200 119 200 89 189C59 178 36 174 20 158Z"
              fill={ref("ribbon")}
            />
            <path
              d="M32 160C56 190 78 187 99 155C122 119 137 99 161 84C183 69 214 62 225 67C198 83 184 109 178 136C170 175 136 205 97 212C69 217 42 198 32 175Z"
              fill={ref("inner")}
              opacity=".91"
            />
            <path
              d="M43 181C68 207 100 194 123 151C147 108 166 84 206 76C177 91 166 113 153 150C138 190 99 212 74 209Z"
              fill={ref("ribbon")}
              opacity=".83"
            />
            {Array.from({ length: 26 }, (_, i) => {
              const f = i / 25;
              return (
                <path
                  key={i}
                  d={`M${27 + f * 14} ${149 + f * 27}C${73 + f * 7} ${208 + f * 17} ${91 + f * 28} ${147 + f * 35} ${113 + f * 20} ${117 + f * 33}S${162 + f * 27} ${64 + f * 25} ${220 + f * 4} ${61 + f * 19}`}
                  fill="none"
                  stroke={f < 0.55 ? "#cbffbf" : "#76e1c7"}
                  opacity={0.12 + f * 0.17}
                  strokeWidth={i % 6 === 0 ? 0.9 : 0.45}
                />
              );
            })}
            <path
              d="M34 100C56 62 70 54 104 47C77 64 67 82 62 110C54 143 62 166 74 181C42 157 33 137 34 100Z"
              fill={ref("shine")}
              opacity=".23"
            />
          </g>
          <path
            d="M55 82C63 54 98 31 130 31C149 30 162 33 173 38C145 38 120 43 94 60C79 70 66 83 55 100C51 96 52 88 55 82Z"
            fill={ref("shine")}
            opacity=".91"
          />
          <path
            d="M65 73C77 55 97 43 116 38"
            fill="none"
            stroke="#f0fff1"
            opacity=".86"
            strokeWidth="2.2"
            strokeLinecap="round"
          />
          <path
            d="M226 121C229 154 214 189 189 205C165 221 144 226 121 223C163 215 186 200 199 175C211 153 216 137 226 121Z"
            fill={ref("ribbon")}
            opacity=".83"
          />
          <path
            d="M162 215C183 210 202 193 211 174"
            stroke="#d7ffbe"
            fill="none"
            strokeWidth="2"
            strokeLinecap="round"
            opacity=".85"
          />
          <ellipse
            cx="195"
            cy="58"
            rx="9"
            ry="2.4"
            transform="rotate(34 195 58)"
            fill="#c7fff3"
            opacity=".58"
          />
          <circle
            cx="130"
            cy="127"
            r="97.5"
            stroke="#caffdd"
            strokeWidth=".65"
            opacity=".58"
            fill="none"
          />
        </g>
      </g>
      <circle
        className="av-orb-process-track"
        cx="130"
        cy="127"
        r="110"
        fill="none"
        stroke="currentColor"
        strokeWidth="1"
      />
      <circle
        className="av-orb-process-arc"
        cx="130"
        cy="127"
        r="110"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray="94 597"
        transform="rotate(-92 130 127)"
      />
    </svg>
  );
});

export function VoiceOrb({
  state,
  analyser = null,
  className = "",
  label,
  style,
}: VoiceOrbProps) {
  const id = "avlens" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const surface = useRef<HTMLDivElement>(null),
    scope = useRef<HTMLCanvasElement>(null);
  const recording = state === "listening",
    playing = state === "speaking";
  useEffect(() => {
    const host = surface.current,
      canvas = scope.current;
    if (!host || !canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0,
      visible = false,
      last = -1000,
      width = 0,
      height = 0;
    const samples = analyser ? new Uint8Array(analyser.fftSize) : undefined;
    function size() {
      if (!canvas || !ctx) return;
      const box = canvas.getBoundingClientRect(),
        dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = box.width;
      height = box.height;
      canvas.width = Math.max(1, Math.round(width * dpr));
      canvas.height = Math.max(1, Math.round(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    function paint(now: number) {
      frame = 0;
      if (
        !ctx ||
        !host ||
        !visible ||
        document.hidden ||
        !samples ||
        !analyser ||
        (!recording && !playing)
      )
        return;
      if (now - last >= (motion.matches ? 250 : 32)) {
        analyser.getByteTimeDomainData(samples);
        let sum = 0;
        for (const sample of samples) {
          const v = (sample - 128) / 128;
          sum += v * v;
        }
        const rms = Math.sqrt(sum / samples.length);
        host.style.setProperty(
          "--voice-energy",
          motion.matches ? "0" : Math.min(1, rms * 3.1).toFixed(3),
        );
        ctx.clearRect(0, 0, width, height);
        // Every coordinate of this trace comes from the current audio buffer.
        const n = Math.min(samples.length, Math.max(60, Math.floor(width)));
        const padding = width * 0.14,
          mid = height * 0.49,
          span = width - padding * 2;
        ctx.beginPath();
        for (let i = 0; i < n; i++) {
          const index = Math.round((i / (n - 1)) * (samples.length - 1)),
            level = (samples[index] - 128) / 128;
          const x = padding + (i / (n - 1)) * span,
            y = mid - level * height * 0.18;
          if (i) ctx.lineTo(x, y);
          else ctx.moveTo(x, y);
        }
        ctx.strokeStyle = recording
          ? "rgba(224,255,207,.97)"
          : "rgba(207,255,250,.98)";
        ctx.lineWidth = Math.max(1.05, width / 190);
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        ctx.shadowBlur = width * 0.018;
        ctx.shadowColor = playing ? "#79fbe4" : "#a1ffb7";
        ctx.stroke();
        ctx.shadowBlur = 0;
        last = now;
      }
      frame = requestAnimationFrame(paint);
    }
    function sync() {
      cancelAnimationFrame(frame);
      frame = 0;
      if (!host || !ctx) return;
      const foreground = visible && !document.hidden;
      host.dataset.visible = foreground ? "yes" : "no";
      if (foreground && samples && (recording || playing))
        frame = requestAnimationFrame(paint);
      else {
        ctx.clearRect(0, 0, width, height);
        host.style.setProperty("--voice-energy", "0");
      }
    }
    const resize = new ResizeObserver(() => {
      size();
      last = -1000;
      sync();
    });
    const intersection = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      sync();
    });
    size();
    resize.observe(canvas);
    intersection.observe(host);
    document.addEventListener("visibilitychange", sync);
    motion.addEventListener("change", sync);
    return () => {
      cancelAnimationFrame(frame);
      intersection.disconnect();
      resize.disconnect();
      document.removeEventListener("visibilitychange", sync);
      motion.removeEventListener("change", sync);
      ctx.clearRect(0, 0, width, height);
      host.style.removeProperty("--voice-energy");
    };
  }, [analyser, recording, playing]);
  return (
    <div
      ref={surface}
      data-state={state}
      className={"av-voice-orb " + className}
      style={style}
      aria-hidden={label ? undefined : true}
      role={label ? "img" : undefined}
      aria-label={label}
    >
      <div className="av-orb-shadow" />
      <Glass id={id} />
      <canvas ref={scope} className="av-orb-scope" aria-hidden="true" />
    </div>
  );
}
export default VoiceOrb;
