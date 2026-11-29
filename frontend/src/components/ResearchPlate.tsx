import { useEffect, useId, useRef, useState } from "react";

type PlateMode = "hydro" | "aero" | "water";
type PlateProps = { mode: PlateMode };

const cups = [164, 239, 314];
const rootLengths = [34, 46, 41, 51, 38, 47, 33];
const returnLine = "M362 161v21q0 8-8 8H116q-7 0-7 7v14";
const hydroFeed = "M60 200H34q-8 0-8-8v-34q0-8 8-8h80";
const aeroFeed = "M60 200H34q-8 0-8-8v-34q0-8 8-8h297";
const style = `
  .research-plate { display:block; width:100%; height:auto; overflow:visible; pointer-events:none; }
  .research-plate .rp-current { animation:rp-flow 3.4s linear infinite; }
  .research-plate .rp-pulse { animation:rp-mist 1.8s ease-out infinite; }
  .research-plate .rp-rotor { transform-box:fill-box; transform-origin:center; animation:rp-spin 5s linear infinite; }
  .research-plate .rp-drip { animation:rp-drop 1.8s cubic-bezier(.32,.15,.6,1) infinite; }
  .research-plate .rp-current, .research-plate .rp-pulse, .research-plate .rp-rotor, .research-plate .rp-drip { animation-play-state:paused; }
  .research-plate[data-visible=true] :is(.rp-current,.rp-pulse,.rp-rotor,.rp-drip) { animation-play-state:running; }
  @keyframes rp-flow { to { stroke-dashoffset:-21; } }
  @keyframes rp-spin { to { transform:rotate(360deg); } }
  @keyframes rp-mist { 0% { opacity:0; transform:translateY(4px) scaleX(.85); } 42% { opacity:.9; } 100% { opacity:0; transform:translateY(-9px) scaleX(1.12); } }
  @keyframes rp-drop { 0% { opacity:0; transform:translateY(-3px); } 24% { opacity:1; } 100% { opacity:0; transform:translateY(13px); } }
  @media (prefers-reduced-motion:reduce) {
    .research-plate :is(.rp-current,.rp-pulse,.rp-rotor,.rp-drip) { animation:none!important; }
  }
`;

function Flow({ path, thin = false }: { path: string; thin?: boolean }) {
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path d={path} stroke="#9ebbb0" strokeOpacity=".55" strokeWidth={thin ? 3.8 : 6} />
      <path d={path} stroke="#103a35" strokeWidth={thin ? 2.5 : 4} />
      <path className="rp-current" d={path} stroke="#87e1d2" strokeWidth={thin ? 1 : 1.5} strokeDasharray="4 17" />
    </g>
  );
}

function RootFan({ x }: { x: number }) {
  return (
    <g transform={`translate(${x} 106)`} fill="none" stroke="#d5d6a3" strokeLinecap="round">
      {rootLengths.map((length, i) => {
        const spread = i - 3;
        const dx = spread * 3.2;
        return (
          <g key={length + i} opacity={.66 + (i % 3) * .12}>
            <path d={`M${spread} 0q${-spread} 10 ${dx} 19t${spread * .25} ${length - 19}`} strokeWidth={1.15} />
            <path d={`M${dx} 19q${spread * 2.1} 2 ${spread * 3.5} 9m${-spread * 2.5} 1q${-spread * 1.4} 3 ${-spread * 2} 8`} strokeWidth={.65} />
          </g>
        );
      })}
    </g>
  );
}

function Mist({ x, delay }: { x: number; delay: number }) {
  return (
    <g transform={`translate(${x} 148)`}>
      <path d="M-3 1v-3l2-2h2l2 2v3" fill="#9db8ac" stroke="#cee0c9" strokeWidth=".65" />
      <g className="rp-pulse" style={{ animationDelay: `${delay}s`, transformBox: "fill-box", transformOrigin: "bottom center" }} fill="#a1e2d5">
        {[-3, -2, -1, 0, 1, 2, 3].map((i) => (
          <g key={i}>
            <circle cx={i * 2.3} cy={-8 - Math.abs(i) * .4} r=".85" />
            <circle cx={i * 4.1 + .9} cy={-14 - Math.abs(i % 2) * 3} r="1.05" />
            <circle cx={i * 6.3 - 1} cy={-20 - Math.abs(i % 3) * 2.2} r=".75" />
          </g>
        ))}
      </g>
    </g>
  );
}

export function ResearchPlate({ mode }: PlateProps) {
  const unique = useId().replace(/:/g, "");
  const id = (part: string) => `rp-${unique}-${part}`;
  const paint = (part: string) => `url(#${id(part)})`;
  const ref = useRef<SVGSVGElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    if (typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const aero = mode === "aero";
  const water = mode === "water";
  return (
    <svg ref={ref} viewBox="0 0 425 245" className="research-plate" data-visible={visible} aria-hidden="true" focusable="false">
      <style>{style}</style>
      <defs>
        <linearGradient id={id("glass")} x2="0" y2="1" gradientUnits="objectBoundingBox">
          <stop stopColor="#14362d" stopOpacity=".8" /><stop offset="1" stopColor="#061b16" stopOpacity=".88" />
        </linearGradient>
        <linearGradient id={id("solution")} x2="0" y2="1" gradientUnits="objectBoundingBox">
          <stop stopColor="#63d5bb" stopOpacity=".66" /><stop offset="1" stopColor="#207e73" stopOpacity=".45" />
        </linearGradient>
        <linearGradient id={id("leaf")} x2="1" y2="1" gradientUnits="objectBoundingBox">
          <stop stopColor="#d1e298" /><stop offset=".58" stopColor="#79a860" /><stop offset="1" stopColor="#416a49" />
        </linearGradient>
        <g id={id("blade")}>
          <path d="M0 0C-10-5-15-18-9-29 4-29 11-11 0 0Z" fill={paint("leaf")} stroke="#bbd195" strokeWidth=".8" />
          <path d="M0 0Q-3-15-8-25m4 16-5-4m4 1 3-6" fill="none" stroke="#325d44" strokeWidth=".85" />
        </g>
        <g id={id("sprout")}>
          {[-60, -32, -4, 30, 62].map((angle, i) => (
            <use key={angle} href={`#${id("blade")}`} transform={`rotate(${angle}) scale(${[.74, .88, 1, .92, .78][i]})`} />
          ))}
          <path d="M-11 0h22l-4 13H-7Z" fill="#253d33" stroke="#9caf96" strokeWidth="1" />
          <path d="m-6 3 2 7m4-7v8m6-8-2 7" fill="none" stroke="#718979" strokeWidth="1" />
        </g>
      </defs>

      <g strokeLinejoin="round" strokeLinecap="round">
        <path d="M111 98h260v59q0 7-7 7H118q-7 0-7-7Z" fill={paint("glass")} stroke="#a6bca3" strokeOpacity=".84" strokeWidth="1.4" />
        {water ? (
          <>
            <path d="M112 145q18-5 39 0t41 0 41 0 41 0 41 0 55 0v14q0 4-5 4H117q-5 0-5-5Z" fill={paint("solution")} />
            <path d="M112 145q18-5 39 0t41 0 41 0 41 0 41 0 55 0" fill="none" stroke="#a3e2d0" strokeWidth="1.2" />
            {[158,230,306].map((x, i) => (
              <g key={x} transform={`translate(${x} ${95 - (i % 2) * 7})`}>
                <path className="rp-drip" d="M0-7C-1-3-4 0-4 3a4 4 0 0 0 8 0C4 0 1-3 0-7Z" fill="#93daca" style={{ animationDelay: `${-.6 * i}s` }} />
              </g>
            ))}
          </>
        ) : (
          <>
            {cups.map((x) => <RootFan key={x} x={x} />)}
            {aero ? (
              <>{cups.map((x, i) => <Mist key={x} x={x - 1} delay={i * -.5} />)}</>
            ) : (
              <path d="M112 149q8-2 18 0l239 9v3H116q-4 0-4-4Z" fill={paint("solution")} stroke="#8bd9c7" strokeWidth=".8" />
            )}
            <path d="M108 95h266l-3 5H111Z" fill="#7b8f77" stroke="#ccd7b6" strokeWidth="1" />
            {cups.map((x) => <use key={x} href={`#${id("sprout")}`} transform={`translate(${x} 95)`} />)}
          </>
        )}

        <Flow path={returnLine} thin />
        <path d="M48 177h76v46q0 7-7 7H55q-7 0-7-7Z" fill={paint("glass")} stroke="#a4b6a1" strokeWidth="1.35" />
        <path d="M49 203q10-3 19 0t19 0 18 0 18 0v20q0 6-6 6H55q-6 0-6-6Z" fill={paint("solution")} />
        <path d="M49 203q10-3 19 0t19 0 18 0 18 0" fill="none" stroke="#93dac7" strokeWidth="1.15" />
        <path d="M109 194v16" fill="none" stroke="#a9c1af" strokeWidth="3" />
        <Flow path={aero ? aeroFeed : hydroFeed} />
        <circle cx="26" cy="176" r="10" fill="#163b32" stroke="#b6cab2" strokeWidth="1.45" />
        <g className="rp-rotor" fill="#98c7a9">
          <path d="M26 176q-7 0-5-5 4-3 5 5Zm0 0q4-6 7-2 1 5-7 2Zm0 0q3 6-2 7-5-2 2-7Z" />
        </g>
        <circle cx="26" cy="176" r="1.3" fill="#e2e5bf" />
        <path d="m179 188-4 2 4 2m118-4-4 2 4 2" fill="none" stroke="#a6d7bc" strokeWidth="1.15" />
      </g>
    </svg>
  );
}

export default ResearchPlate;
