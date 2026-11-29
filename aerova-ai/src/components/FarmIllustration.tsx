import i18n, { useLang } from "../locales";
import {
  memo,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
} from "react";
import { sensors, zoneName } from "../journal/instruments";
import "./farm-illustration.css";

type System = "hydro" | "aero";
type View = "overview" | "section";
type Sensor =
  | "ph"
  | "ec"
  | "waterTemp"
  | "airTemp"
  | "rh"
  | "do"
  | "level"
  | "flow"
  | "light";
type Point = [number, number];

export interface FarmIllustrationProps {
  deepWater?: boolean;
  educational?: boolean;
  system: System;
  view: View;
  zone: number;
  zones?: number;
  values: Record<string, number>;
  onZone?: (zone: number) => void;
  onSensor?: (id: string) => void;
  activeSensor?: string;
  compact?: boolean;
  /** Normalized chapter progress. Omit to show the complete assembly. */
  reveal?: number;
}

const clamp = (value: number, min: number, max: number) =>
  Math.min(max, Math.max(min, value));
const p = (x: number, y: number, z = 0): Point => [
  91 + x * 1.06 + y * 0.71,
  307 - x * 0.38 + y * 0.48 - z,
];
const path = (points: Point[]) =>
  points
    .map(([x, y], i) => (i ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1))
    .join(" ");
const xy = (points: Point[]) => points.map((v) => v.join(",")).join(" ");

function activate(event: KeyboardEvent<SVGGElement>, fn?: () => void) {
  if (fn && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    fn();
  }
}

function targetProps(
  fn: (() => void) | undefined,
  label: string,
  pressed: boolean,
) {
  return fn
    ? {
        role: "button",
        tabIndex: 0,
        "aria-label": label,
        "aria-pressed": pressed,
        onClick: fn,
        onKeyDown: (e: KeyboardEvent<SVGGElement>) => activate(e, fn),
      }
    : { "aria-label": label };
}

const Defs = memo(function Defs({ id }: { id: string }) {
  const leaves = [-80, -39, 0, 42, 80, 119, 160, 204];
  return (
    <defs>
      <pattern
        id={id + "grid"}
        patternUnits="userSpaceOnUse"
        width="20"
        height="20"
      >
        <path
          d="M20 0H0V20"
          stroke="#728d72"
          strokeWidth=".65"
          opacity=".24"
          fill="none"
        />
        <circle cx="0" cy="0" r="1.1" fill="#819781" opacity=".37" />
      </pattern>
      <linearGradient id={id + "stone"} x2=".8" y2="1">
        <stop stopColor="#f5f5e9" />
        <stop offset="1" stopColor="#d2dbc8" />
      </linearGradient>
      <linearGradient id={id + "metal"} x2=".22" y2="1">
        <stop stopColor="#f7faef" />
        <stop offset=".44" stopColor="#d5ddd1" />
        <stop offset="1" stopColor="#a8b9af" />
      </linearGradient>
      <linearGradient id={id + "tank"}>
        <stop stopColor="#708e88" />
        <stop offset=".17" stopColor="#b1cac0" />
        <stop offset=".5" stopColor="#e1eadc" />
        <stop offset=".84" stopColor="#9fb6aa" />
        <stop offset="1" stopColor="#788e85" />
      </linearGradient>
      <linearGradient id={id + "tower"}>
        <stop stopColor="#95a99e" />
        <stop offset=".18" stopColor="#d7e1d7" />
        <stop offset=".52" stopColor="#f7faed" />
        <stop offset=".84" stopColor="#c5d1c5" />
        <stop offset="1" stopColor="#8a9e95" />
      </linearGradient>
      <linearGradient id={id + "leaf"} x1="0" y1="1" x2=".8" y2="0">
        <stop stopColor="#286140" />
        <stop offset=".5" stopColor="#528144" />
        <stop offset="1" stopColor="#a4bb61" />
      </linearGradient>
      <linearGradient id={id + "leafLight"} x1="0" y1="1" x2=".7" y2="0">
        <stop stopColor="#52783e" />
        <stop offset=".5" stopColor="#95af51" />
        <stop offset="1" stopColor="#d2da75" />
      </linearGradient>
      <linearGradient id={id + "water"} x1="0" y1="0" x2="0" y2="1">
        <stop stopColor="#95e1c8" stopOpacity=".92" />
        <stop offset="1" stopColor="#488f88" stopOpacity=".96" />
      </linearGradient>
      <radialGradient id={id + "ground"}>
        <stop stopColor="#899a7b" stopOpacity=".36" />
        <stop offset="1" stopColor="#a5b19c" stopOpacity="0" />
      </radialGradient>
      <g id={id + "leafShape"}>
        <path
          d="M0 0C-3-4-7-3-6-6C-10-7-9-11-7-12C-9-15-5-18-3-17C-2-21 3-22 5-19C9-19 11-16 9-13C13-11 10-8 9-8C9-4 6-4 4-3Z"
          stroke="#416740"
          strokeWidth=".42"
        />
        <path
          d="M0 0Q1-8 3-17m-2 9-5-4m6 0 4-3"
          fill="none"
          stroke="#c6da8d"
          opacity=".64"
          strokeWidth=".62"
        />
      </g>
      <g id={id + "rosette"}>
        <ellipse rx="21" ry="8.5" cy="1" fill="#475d3d" opacity=".21" />
        <g transform="scale(1 .65)">
          {leaves.map((a, i) => (
            <use
              key={a}
              href={"#" + id + "leafShape"}
              transform={
                "rotate(" + a + ") scale(" + ((i % 3) * 0.055 + 0.84) + ")"
              }
              fill={"url(#" + id + "leaf)"}
            />
          ))}
        </g>
        <g transform="translate(0 -2) scale(.66 .57)">
          {leaves
            .filter((_, i) => i % 2 === 0)
            .map((a, i) => (
              <use
                key={a}
                href={"#" + id + "leafShape"}
                transform={"rotate(" + (a + 28 + i) + ")"}
                fill={"url(#" + id + "leafLight)"}
              />
            ))}
        </g>
        <path
          d="M-4-2Q-6-11 0-9Q4-12 5-8Q4-3-1 0Z"
          fill="#c8d86f"
          stroke="#6a9149"
          strokeWidth=".6"
        />
      </g>
      <g id={id + "root"}>
        {Array.from({ length: 13 }, (_, i) => {
          const offset = (i - 6) * 1.9,
            end = ((i * 23) % 15) + 37,
            sway = Math.sin(i * 4) * 6;
          return (
            <g
              key={i}
              fill="none"
              stroke={i % 2 ? "#ccb991" : "#ac9b78"}
              strokeWidth={i % 3 === 0 ? 1.25 : 0.87}
              strokeLinecap="round"
            >
              <path
                d={`M${offset},0 q${sway},9 ${sway * 0.4},14 t${-sway * 0.6},14 q${sway * 0.2},9 ${sway + offset * 0.35},${end - 28}`}
              />
              <path
                d={`M${offset + sway * 0.5},16 q${sway * 0.4 + 1},5 ${offset * 0.35 + 3},8 m-2,3 3,5`}
                strokeWidth=".65"
              />
            </g>
          );
        })}
      </g>
    </defs>
  );
});

/** A machined rectangular enclosure projected onto the common ground plane. */
function Block({
  x,
  y,
  z = 0,
  length,
  width,
  height,
  top,
  front,
  end,
  stroke = "#71877c",
  strokeWidth = 0.85,
}: {
  x: number;
  y: number;
  z?: number;
  length: number;
  width: number;
  height: number;
  top: string;
  front: string;
  end: string;
  stroke?: string;
  strokeWidth?: number;
}) {
  const a = p(x, y, z + height),
    b = p(x + length, y, z + height),
    c = p(x + length, y + width, z + height),
    d = p(x, y + width, z + height);
  return (
    <g stroke={stroke} strokeWidth={strokeWidth} strokeLinejoin="round">
      <polygon fill={end} points={xy([a, d, p(x, y + width, z), p(x, y, z)])} />
      <polygon
        fill={front}
        points={xy([d, c, p(x + length, y + width, z), p(x, y + width, z)])}
      />
      <polygon fill={top} points={xy([a, b, c, d])} />
    </g>
  );
}

function Pipe({
  points,
  width = 6,
  flow = false,
  drain = false,
}: {
  points: Point[];
  width?: number;
  flow?: boolean;
  drain?: boolean;
}) {
  const shape = path(points);
  return (
    <g fill="none" strokeLinecap="round" strokeLinejoin="round">
      <path
        d={shape}
        stroke={drain ? "#718c80" : "#647f78"}
        strokeWidth={width + 2.2}
      />
      <path
        d={shape}
        stroke={drain ? "#cfdbca" : "#b1d4c4"}
        strokeWidth={width}
      />
      {flow && (
        <path
          d={shape}
          stroke={drain ? "#548c77" : "#268b7c"}
          strokeWidth={width * 0.43}
          strokeDasharray="2 11"
          className={drain ? "fi-return" : "fi-flow"}
        />
      )}
    </g>
  );
}

function InstrumentPost({
  position,
  tall = 95,
}: {
  position: Point;
  tall?: number;
}) {
  const [x, y] = position;
  return (
    <g transform={`translate(${x} ${y})`}>
      <ellipse cy="2" rx="13" ry="4" fill="#879882" opacity=".24" />
      <path d={`M0 0V${-tall}`} stroke="#6c8277" strokeWidth="4.5" />
      <path d={`M1 0V${-tall}`} stroke="#c3d0bf" strokeWidth="1.5" />
      <rect
        x="-7"
        y={-tall - 4}
        width="15"
        height="23"
        rx="3"
        fill="#e1e8da"
        stroke="#637e74"
      />
      {[0, 1, 2, 3].map((n) => (
        <path
          key={n}
          d={`M-4 ${-tall + n * 3}h9`}
          stroke="#68887a"
          strokeWidth="1.15"
        />
      ))}
      <circle cx="3.3" cy={-tall + 14} r="1.8" fill="#308570" />
    </g>
  );
}

function Reservoir({
  id,
  fill,
  x = 607,
  y = 247,
  w = 75,
  h = 65,
}: {
  id: string;
  fill: number;
  x?: number;
  y?: number;
  w?: number;
  h?: number;
}) {
  const left = x - w / 2,
    right = x + w / 2,
    top = y - h,
    waterY = y - (h * fill) / 100;
  return (
    <g>
      <ellipse
        cx={x + 3}
        cy={y + 5}
        rx={w * 0.66}
        ry={w * 0.19}
        fill="#899c87"
        opacity=".25"
      />
      <path
        d={`M${left} ${top} A${w / 2} 10 0 0 1 ${right} ${top}V${y}a${w / 2} 10 0 0 1 -${w} 0Z`}
        fill={"url(#" + id + "tank)"}
        stroke="#607e73"
      />
      {fill > 0 && (
        <g>
          <path
            d={`M${left + 2} ${waterY}a${w / 2 - 2} 8 0 0 0 ${w - 4} 0V${y - 1}a${w / 2 - 2} 9 0 0 1 -${w - 4} 0Z`}
            fill={"url(#" + id + "water)"}
            opacity=".86"
          />
          <ellipse
            cx={x}
            cy={waterY}
            rx={w / 2 - 2}
            ry="7.5"
            fill="#9ddac3"
            opacity=".9"
            stroke="#78ae9c"
            strokeWidth=".8"
          />
        </g>
      )}
      <ellipse
        cx={x}
        cy={top}
        rx={w / 2}
        ry="10"
        fill="#dce6d7"
        stroke="#688274"
      />
      <ellipse
        cx={x - 4}
        cy={top - 1}
        rx={w * 0.28}
        ry="5.8"
        fill="#93a99a"
        stroke="#839e90"
      />
      <ellipse cx={x - 4} cy={top - 2} rx={w * 0.25} ry="4.5" fill="#d0dbcb" />
      <path
        d={`M${x - 10} ${top - 3}v-3q5-2 9 0v3`}
        fill="none"
        stroke="#536c62"
        strokeWidth="1.6"
      />
      <rect
        x={right - 15}
        y={top + 9}
        width="7"
        height={h - 20}
        rx="2"
        fill="#dbe7d8"
        opacity=".87"
        stroke="#6f8c7c"
        strokeWidth=".7"
      />
      {[0, 1, 2, 3, 4].map((t) => (
        <path
          key={t}
          d={`M${right - 14} ${top + 13 + (t * (h - 28)) / 4}h3`}
          stroke="#567e70"
          strokeWidth=".9"
        />
      ))}
    </g>
  );
}

function Pump({ x, y }: { x: number; y: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="m-21 8 33-10 15 7-33 11Z" fill="#8ba193" stroke="#688475" />
      <path d="m-14 4 10-4v10l-9 3Zm22-5 9-3v10l-9 3Z" fill="#617c71" />
      <path
        d="m-13-7 26-9q6-2 10 4t0 11L-4 10Z"
        fill="#698f83"
        stroke="#456c61"
      />
      <ellipse cx="-9" cy="2" rx="8" ry="10" fill="#8ca99b" stroke="#4e7265" />
      <ellipse cx="-9" cy="2" rx="4" ry="5" fill="#3d6259" stroke="#d0d9c9" />
      {[0, 1, 2, 3].map((k) => (
        <path
          key={k}
          d={`M${-7 + k * 5} -8q7 5 6 14`}
          stroke="#acc2b2"
          fill="none"
          strokeWidth="1.5"
        />
      ))}
      <rect
        x="-2"
        y="-15"
        width="12"
        height="6"
        rx="1.4"
        stroke="#688373"
        fill="#b9c7b4"
      />
      <circle
        className="fi-pump-lamp"
        cx="6.5"
        cy="-13"
        r="1.3"
        fill="#b5db77"
      />
    </g>
  );
}

function LightRig({ id }: { id: string }) {
  return (
    <g>
      {[0, 340].map((x) => (
        <g key={x}>
          <Pipe
            width={2.8}
            points={[p(x, 0, 5), p(x, 0, 141), p(x, 162, 141)]}
          />
          <path
            d={path([p(x, 0, 115), p(x, 39, 140)])}
            stroke="#899d8e"
            strokeWidth="2"
          />
        </g>
      ))}
      {[24, 100].map((y) => (
        <g key={y}>
          <Block
            x={-4}
            y={y}
            z={136}
            length={350}
            width={7}
            height={3.5}
            top={"url(#" + id + "metal)"}
            front="#899c8c"
            end="#9bb1a0"
          />
          <path
            d={path([p(-3, y + 8, 135), p(344, y + 8, 135)])}
            stroke="#e6f4ba"
            strokeWidth="2.4"
          />
        </g>
      ))}
    </g>
  );
}

interface RigProps {
  deepWater?: boolean;
  id: string;
  system: System;
  rows: number[];
  zone: number;
  select?: (value: number) => void;
  level: number;
}

function zoneLabel(index: number, selected: number) {
  return zoneName(index) + (index === selected ? ", selected" : "");
}

const Overview = memo(function Overview({
  id,
  system,
  rows,
  zone,
  select,
  level,
  deepWater = false,
}: RigProps) {
  const step = 158 / rows.length,
    hydro = system === "hydro",
    feedHeight = hydro ? 25 : 6,
    returnHeight = hydro ? 20 : 3;
  return (
    <g>
      <ellipse
        cx="390"
        cy="318"
        rx="330"
        ry="92"
        fill={"url(#" + id + "ground)"}
      />
      <Block
        x={-19}
        y={-15}
        z={-6}
        length={418}
        width={206}
        height={6}
        top={"url(#" + id + "stone)"}
        front="#abbaaa"
        end="#c1cebd"
        stroke="#9caf9b"
      />
      {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
        <path
          key={i}
          d={path([p(30 + i * 46, -15, 0), p(30 + i * 46, 191, 0)])}
          stroke="#bac6b0"
          strokeWidth=".6"
        />
      ))}
      <InstrumentPost position={p(0, -7)} tall={89} />
      <Pipe
        points={[
          p(346, 165, feedHeight),
          p(346, 173, feedHeight),
          p(-7, 173, feedHeight),
          p(-7, 5, feedHeight),
        ]}
        width={6}
        flow
      />
      {hydro ? (
        <LightRig id={id} />
      ) : (
        <g>
          <Pipe
            width={2.4}
            points={[p(246, 0), p(246, 0, 125), p(246, 20, 125)]}
          />
          <Block
            x={241}
            y={18}
            z={123}
            length={11}
            width={8}
            height={3}
            top="#ebeee2"
            front="#96ac99"
            end="#a9bcab"
          />
        </g>
      )}
      {rows.map((row, i) => {
        const y = i * step + 12,
          width = deepWater ? step * 0.85 : clamp(step * 0.64, 12, 31),
          selected = row === zone;
        const cropScale = clamp(step / 39, 0.61, 1.02);
        return (
          <g
            key={row}
            className={select ? "fi-zone fi-target" : "fi-zone"}
            {...targetProps(
              select ? () => select(row) : undefined,
              zoneLabel(row, zone),
              selected,
            )}
          >
            {hydro ? (
              <>
                {[12, 301].map((x) => (
                  <g key={x}>
                    <Block
                      x={x}
                      y={y + 3}
                      length={5}
                      width={5}
                      height={42}
                      top="#becdbc"
                      front="#9cad9f"
                      end="#83988a"
                    />
                    <Block
                      x={x}
                      y={y + width - 5}
                      length={5}
                      width={5}
                      height={42}
                      top="#becdbc"
                      front="#a5b4a4"
                      end="#83988a"
                    />
                  </g>
                ))}
                <Pipe
                  points={[
                    p(-7, y + width / 2, 25),
                    p(3, y + width / 2, 25),
                    p(3, y + width / 2, 44),
                  ]}
                  width={3}
                  flow
                />
                <Pipe
                  points={[
                    p(323, y + width / 2, 43),
                    p(329, y + width / 2, 43),
                    p(329, y + width / 2, 20),
                  ]}
                  width={3.5}
                  flow
                  drain
                />
                <Block
                  x={0}
                  y={y}
                  z={deepWater ? 12 : 40}
                  length={326}
                  width={width}
                  height={deepWater ? 37 : 9}
                  top={"url(#" + id + "metal)"}
                  front={selected ? "#b5ccad" : "#c2cfc2"}
                  end="#92a79a"
                />
                <path
                  d={path([p(3, y + width, 45), p(324, y + width, 45)])}
                  stroke={selected ? "#488f74" : "#8ba698"}
                  strokeWidth={selected ? 1.9 : 0.9}
                />
                {Array.from({ length: 9 }, (_, j) => {
                  const [cx, cy] = p(13 + j * 37.5, y + width / 2, 49);
                  return (
                    <g
                      key={j}
                      transform={`translate(${cx} ${cy}) scale(${cropScale})`}
                    >
                      <ellipse rx="9" ry="4" fill="#546e5e" />
                      <g className="fi-leaf-growth">
                        <use
                          href={"#" + id + "rosette"}
                          transform={`scale(${j % 3 === 0 ? 0.88 : 1} 1) skewX(${j % 2 ? 5 : -6})`}
                        />
                      </g>
                    </g>
                  );
                })}
              </>
            ) : (
              <>
                <Pipe
                  points={[
                    p(-7, y + width / 2, feedHeight),
                    p(294, y + width / 2, feedHeight),
                  ]}
                  width={3.7}
                  flow
                />
                <Pipe
                  points={[
                    p(39, y + width / 2 + 4, returnHeight),
                    p(329, y + width / 2 + 4, returnHeight),
                  ]}
                  width={3.4}
                  drain
                  flow
                />
                {[40, 167, 294].map((x, j) => {
                  const [cx, cy] = p(x, y + width / 2, 0),
                    ht = 92 + (j % 2) * 12;
                  return (
                    <g key={x} transform={`translate(${cx} ${cy})`}>
                      <ellipse rx="24" ry="8" fill="#91a68c" opacity=".31" />
                      <path
                        d={`M-12 0v${-ht}h24V0q-12 8-24 0`}
                        fill={"url(#" + id + "tower)"}
                        stroke="#819787"
                      />
                      <ellipse
                        cy={-ht}
                        rx="12"
                        ry="4.4"
                        fill="#dee6d7"
                        stroke="#819787"
                      />
                      <ellipse
                        cy="-2"
                        rx="14"
                        ry="4.5"
                        fill="none"
                        stroke="#8a9f91"
                        strokeWidth="2"
                      />
                      <rect
                        x="-5.2"
                        y="-39"
                        width="10.4"
                        height="21"
                        rx="3.1"
                        fill="#97c8b6"
                        stroke="#748f7f"
                        strokeWidth=".7"
                      />
                      <path
                        d="M-3-38q4 5 0 9m3-9q2 3 0 8m3-8q-3 5 0 9"
                        fill="none"
                        stroke="#e6d9b6"
                        strokeWidth=".75"
                      />
                      {[0, 1, 2, 3].map((k) => {
                        const ay = -16 - (k * (ht - 26)) / 4;
                        return (
                          <g key={k}>
                            {[-1, 1].map((side, s) => (
                              <g
                                key={side}
                                transform={`translate(${side * 10},${ay - s * 5})`}
                              >
                                <path
                                  d={`m${side * -3} 4 ${side * 7} -1 ${side * 6} -8 -8 -2Z`}
                                  fill="#c7d1bd"
                                  stroke="#8eaa95"
                                />
                                <use
                                  href={"#" + id + "rosette"}
                                  transform={`translate(${side * 5} -6) scale(${side * 0.62} .57) rotate(-18)`}
                                />
                              </g>
                            ))}
                          </g>
                        );
                      })}
                      <use
                        href={"#" + id + "rosette"}
                        transform={`translate(0 ${-ht - 1}) scale(.66 .65)`}
                      />
                      {selected && (
                        <ellipse
                          cy="-4"
                          rx="14"
                          ry="4.3"
                          fill="none"
                          stroke="#358972"
                          strokeWidth="2"
                        />
                      )}
                    </g>
                  );
                })}
              </>
            )}
            <g
              transform={`translate(${p(1, y + width, hydro ? 39 : 0).join(" ")})`}
            >
              <path
                className="fi-zone-cap"
                d="M-17-5 -1-10 9-6 -7 0Z"
                fill={selected ? "#2d7560" : "#b8c9b4"}
                stroke={selected ? "#275844" : "#8da18d"}
              />
            </g>
          </g>
        );
      })}
      <Pipe
        width={6}
        drain
        flow
        points={[
          p(329, 13, returnHeight),
          p(329, 175, returnHeight),
          p(376, 175, returnHeight),
          [580, 245],
          [585, 207],
        ]}
      />
      <Reservoir id={id} fill={level} />
      <Pipe
        points={[
          [593, 248],
          [570, 258],
          [554, 251],
          [544, 255],
        ]}
        width={6.5}
        flow
      />
      <Pump x={532} y={260} />
      <Pipe
        points={[[518, 265], [495, 274], p(346, 165, feedHeight)]}
        width={5}
        flow
      />
    </g>
  );
});

interface SectionProps {
  deepWater?: boolean;
  id: string;
  system: System;
  level: number;
}
const Cutaway = memo(function Cutaway({
  id,
  system,
  level,
  deepWater = false,
}: SectionProps) {
  const hydro = system === "hydro",
    upper = 200,
    base = hydro ? 279 : 292;
  return (
    <g>
      <ellipse
        cx="385"
        cy="349"
        rx="311"
        ry="50"
        fill={"url(#" + id + "ground)"}
      />
      <path
        d="m69 327 466-39 99 31-474 43Z"
        fill={"url(#" + id + "stone)"}
        stroke="#abbca8"
      />
      <g stroke="#8fa497" strokeWidth="2">
        <path d="M110 252v80m343-100v75M131 262v80m334-101v72" />
      </g>
      <path
        d={`M102 ${upper}l355-22v${base - upper}l-355 22Z`}
        fill="#c2d1bd"
        stroke="#7d9486"
      />
      <path
        d={`M102 ${base}l355-22 20 13-355 24Z`}
        fill={"url(#" + id + "metal)"}
        stroke="#8da597"
      />
      <path
        d={`M102 ${upper}l20 13v${base - upper + 2}l-20-15Z`}
        fill="#a6bcae"
        stroke="#789486"
      />
      {deepWater && (
        <g>
          <path d="m109 211 349-22v64l-349 22z" fill="#8acbbd" opacity=".78" />
          <path d="m109 211 349-22 9 5-349 22z" fill="#b1e8d5" />
          <path d="m240 272 106-7" stroke="#749b94" strokeWidth="4" />
          {Array.from({ length: 16 }, (_, i) => (
            <circle
              key={i}
              cx={245 + (i % 7) * 14}
              cy={265 - (i % 4) * 9}
              r={1 + (i % 2)}
              fill="#e0f6e7"
            />
          ))}
        </g>
      )}
      {hydro && (
        <path
          d={`M110 ${base - 6}l348-22 9 5-348 24Z`}
          fill="#7fc6ae"
          stroke="#4fa98f"
        />
      )}
      {[0, 1, 2, 3, 4].map((index) => {
        const cx = 136 + index * 72,
          cy = 203 - index * 4.55;
        return (
          <g key={cx} transform={`translate(${cx} ${cy})`}>
            <g className="fi-root-growth">
              <use
                href={"#" + id + "root"}
                transform={`translate(0 9) scale(${1.05 + (index % 2) * 0.16} ${hydro ? 1.36 : 1.26})`}
              />
            </g>
            <path
              d="m-11-1 3.5 14q7.5 4 15 0L11-1Z"
              fill="#738879"
              stroke="#536e61"
            />
            {[-5, 0, 5].map((dx) => (
              <path
                key={dx}
                d={`M${dx} 3l1 7`}
                stroke="#adc0aa"
                strokeWidth="1.3"
              />
            ))}
          </g>
        );
      })}
      <path
        d="m100 198 356-23 22 14-356 24Z"
        fill={"url(#" + id + "metal)"}
        stroke="#8a9f90"
      />
      <path d="m122 213 356-24v6l-356 24Z" fill="#acbcab" stroke="#81988a" />
      {[0, 1, 2, 3, 4].map((index) => {
        const cx = 136 + index * 72,
          cy = 202 - index * 4.55;
        return (
          <g key={cx} transform={`translate(${cx} ${cy})`}>
            <ellipse rx="13" ry="5.5" fill="#637c68" />
            <g className="fi-leaf-growth">
              <use
                href={"#" + id + "rosette"}
                transform={index % 2 ? "scale(-1.45 1.48)" : "scale(1.55 1.47)"}
              />
            </g>
          </g>
        );
      })}
      <path
        d={`M122 ${upper + 15}l356-24v${base - upper}l-356 24Z`}
        fill="#d7ecdf"
        opacity=".15"
        stroke="#789387"
        strokeDasharray="4 4"
      />
      <path
        d={`M123 ${base + 15}l354-24`}
        fill="none"
        stroke="#729987"
        strokeWidth="2"
      />
      {hydro ? (
        <>
          <Pipe
            points={[
              [96, 324],
              [96, 219],
              [113, 216],
            ]}
            width={6}
            flow
          />
          <Pipe
            points={[
              [461, 259],
              [495, 259],
              [510, 249],
              [555, 249],
              [555, 246],
            ]}
            width={7}
            flow
            drain
          />
          <path
            className="fi-flow"
            d="m130 279 323-22"
            stroke="#257e70"
            fill="none"
            strokeDasharray="3 13"
            strokeWidth="2.2"
          />
        </>
      ) : (
        <>
          <Pipe
            points={[
              [95, 324],
              [95, 289],
              [457, 266],
            ]}
            width={5}
            flow
          />
          {[0, 1, 2, 3, 4].map((i) => (
            <g
              key={i}
              transform={`translate(${135 + i * 72} ${284 - i * 4.55})`}
            >
              <path
                d="M-3 4V-3L-6-6V-9H6v3L3-3v7Z"
                fill="#739e8f"
                stroke="#537b6e"
              />
              <path
                d="m-2-12-11-22m14 22 8-23m-9 23-2-28"
                stroke="#81c5ba"
                fill="none"
                strokeDasharray="1 2.5"
                strokeWidth="1.1"
              />
            </g>
          ))}
          <Pipe
            points={[
              [479, 278],
              [507, 278],
              [518, 260],
              [555, 260],
              [555, 244],
            ]}
            width={7}
            flow
            drain
          />
        </>
      )}
      <Reservoir id={id} fill={level} x={577} y={304} w={83} h={67} />
      <Pipe
        points={[
          [558, 306],
          [530, 319],
          [508, 311],
        ]}
        width={7}
        flow
      />
      <Pump x={496} y={317} />
      <Pipe
        points={[
          [482, 323],
          [464, 329],
          [107, 349],
          [96, 343],
          [96, 324],
        ]}
        width={6}
        flow
      />
      <path
        d="M91 186V118l352-22"
        stroke="#849b8d"
        fill="none"
        strokeWidth="3"
      />
      <path
        d="m103 121 329-21 9 5-330 22Z"
        stroke="#869c8d"
        fill={"url(#" + id + "metal)"}
      />
      <path d="m111 129 330-21" stroke="#e3edab" strokeWidth="3" />
      <InstrumentPost position={[470, 199]} tall={61} />
      <g className="fi-figure-label">
        <path d="M177 237h-28l-11 10H79" className="fi-pointer" />
        <text x="80" y="261">
          {i18n.t(
            deepWater ? "Immersed roots" : hydro ? "Root mat" : "Exposed roots",
          )}
        </text>
        <path
          d={hydro ? "M245 275l-17 30h-64" : "M205 277l-10 32h-31"}
          className="fi-pointer"
        />
        <text x="165" y={hydro ? 318 : 322}>
          {i18n.t(
            deepWater
              ? "Aerated nutrient bath"
              : hydro
                ? "Nutrient film"
                : "Mist nozzle",
          )}
        </text>
      </g>
    </g>
  );
});

const positions: Record<
  Sensor,
  { label: Point; overview: Point; section: Point }
> = {
  airTemp: { label: [82, 95], overview: [86, 213], section: [470, 138] },
  rh: { label: [72, 137], overview: [85, 221], section: [470, 149] },
  light: { label: [358, 43], overview: [353, 93], section: [376, 108] },
  ec: { label: [709, 143], overview: [586, 193], section: [554, 239] },
  ph: { label: [689, 180], overview: [600, 196], section: [571, 241] },
  do: { label: [716, 217], overview: [612, 223], section: [587, 275] },
  level: { label: [709, 254], overview: [633, 231], section: [606, 283] },
  waterTemp: { label: [709, 291], overview: [613, 244], section: [590, 298] },
  flow: { label: [569, 373], overview: [531, 259], section: [495, 316] },
};

function sensorValue(sensor: (typeof sensors)[number], value: number) {
  if (!Number.isFinite(value)) return "—";
  return (
    value.toFixed(sensor.digits) +
    (sensor.unit === "pH" ? "" : " " + sensor.unit)
  );
}

interface MistProps {
  active: boolean;
  view: View;
  rows: number;
  reduced: boolean;
}
/** Canvas particles follow the SVG's normalized coordinates as the viewport resizes. */
function Mist({ active, view, rows, reduced }: MistProps) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current,
      ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    let frame = 0,
      lastPaint = -100;
    const points: Point[] =
      view === "section"
        ? Array.from({ length: 5 }, (_, i) => [135 + i * 72, 273 - i * 4.55])
        : Array.from({ length: rows }, (_, row) =>
            [40, 167, 294].map((x) =>
              p(
                x,
                (row * 158) / rows +
                  12 +
                  clamp((158 / rows) * 0.64, 12, 31) / 2,
                24,
              ),
            ),
          ).flat();
    function size() {
      if (!canvas || !ctx) return;
      const box = canvas.getBoundingClientRect(),
        dpr = Math.min(window.devicePixelRatio || 1, 1.7);
      canvas.width = Math.max(1, Math.round(box.width * dpr));
      canvas.height = Math.max(1, Math.round(box.height * dpr));
      ctx.setTransform(canvas.width / 800, 0, 0, canvas.height / 480, 0, 0);
      lastPaint = -100;
    }
    function paint(time: number) {
      if (!ctx) return;
      if (time - lastPaint >= 1000 / 24) {
        ctx.clearRect(0, 0, 800, 480);
        points.forEach(([x, y], n) => {
          for (let i = 0; i < 16; i++) {
            const phase = (time / 1050 + i * 0.618 + n * 0.29) % 1;
            const spread =
              Math.sin(i * 71 + n) * phase * (view === "section" ? 16 : 3.4);
            const drift = Math.sin(i * 12 + n + phase * 6) * phase * 1.8;
            ctx.fillStyle = "rgba(71,155,145," + (1 - phase) * 0.68 + ")";
            ctx.beginPath();
            ctx.arc(
              x + spread + drift,
              y - phase * (view === "section" ? 29 : 15),
              0.45 + phase * 1.12,
              0,
              Math.PI * 2,
            );
            ctx.fill();
          }
        });
        lastPaint = time;
      }
      if (active && !reduced) frame = requestAnimationFrame(paint);
    }
    const resize = new ResizeObserver(() => {
      size();
      if (!active || reduced) paint(420);
    });
    size();
    resize.observe(canvas);
    if (active && !reduced) frame = requestAnimationFrame(paint);
    else paint(420);
    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
    };
  }, [active, reduced, view, rows]);
  return <canvas ref={ref} className="fi-mist" aria-hidden="true" />;
}

export default function FarmIllustration({
  system,
  view,
  zone,
  zones = 3,
  values,
  onZone,
  onSensor,
  activeSensor,
  compact = false,
  reveal = 1,
  deepWater = false, educational = true,
}: FarmIllustrationProps) {
  useLang();
  const id = "fi" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const field = useRef<HTMLDivElement>(null);
  const [inView, setInView] = useState(false),
    [reduced, setReduced] = useState(false);
  const [internalSensor, setInternalSensor] = useState<string>();
  const selectedSensor = activeSensor ?? internalSensor;
  const total = Math.max(1, Math.trunc(zones) || 1),
    selectedZone = clamp(zone, 0, total - 1);
  // Show up to six adjacent grow lines in one plate, centered around the inspected zone.
  const limit = Math.min(6, total),
    start = clamp(selectedZone - 2, 0, total - limit);
  const rows = useMemo(
    () => Array.from({ length: limit }, (_, i) => start + i),
    [start, limit],
  );
  const level = Number.isFinite(values.level) ? clamp(values.level, 0, 100) : 0;
  const progress = clamp(reveal, 0, 1);
  useEffect(() => {
    const el = field.current;
    if (!el) return;
    const query = matchMedia("(prefers-reduced-motion: reduce)");
    function syncMotion() {
      setReduced(query.matches);
    }
    syncMotion();
    query.addEventListener("change", syncMotion);
    let visible = false;
    const update = () => setInView(visible && !document.hidden);
    const observer = new IntersectionObserver((entries) => {
      visible = entries[0]?.isIntersecting ?? false;
      update();
    });
    observer.observe(el);
    document.addEventListener("visibilitychange", update);
    return () => {
      observer.disconnect();
      query.removeEventListener("change", syncMotion);
      document.removeEventListener("visibilitychange", update);
    };
  }, []);
  function chooseSensor(key: Sensor) {
    setInternalSensor(key);
    onSensor?.(key);
  }
  const figureName =
    (deepWater
      ? "Deep water culture rafts"
      : system === "hydro"
        ? "Hydroponic NFT channels"
        : "Aeroponic mist towers") +
    " · " +
    (view === "overview" ? "isometric overview" : "root chamber section");
  const sampleSensors = sensors.filter((s) => Object.hasOwn(values, s.id));
  const growth = reduced ? 1 : clamp(progress * 1.85, 0, 1);
  const style = {
    "--fi-motion": inView && !reduced ? "running" : "paused",
    "--fi-layer": reduced ? 1 : Math.min(1, 0.34 + progress * 1.4),
    "--fi-sensor": reduced ? 1 : clamp((progress - 0.26) * 2.3, 0, 1),
    "--fi-leaf-size": 0.42 + growth * 0.58,
    "--fi-root-size": 0.12 + growth * 0.88,
  } as CSSProperties;
  const hasFlow = Number.isFinite(values.flow) && values.flow > 0;
  return (
    <div
      ref={field}
      className={
        "farm-illustration" +
        (compact ? " fi-compact" : "") +
        (hasFlow ? "" : " fi-no-flow")
      }
      style={style}
    >
      <div className="fi-plate">
        <svg
          viewBox="0 0 800 480"
          className="fi-svg"
          role="group"
          aria-labelledby={id + "title"}
          aria-describedby={id + "desc"}
        >
          <title id={id + "title"}>{figureName}</title>
          <desc id={id + "desc"}>
            A recirculating grow system with selectable sensor probes.{" "}
            {zoneName(selectedZone)} selected.{" "}
            {system === "hydro"
              ? deepWater
                ? "Rafts suspend net pots in a deep aerated nutrient bath."
                : "A shallow film of nutrient solution passes beneath the roots."
              : "Nozzles deliver droplets to roots suspended in the chamber."}
          </desc>
          <Defs id={id} />
          <rect width="800" height="480" fill="#eaf0e3" />
          <rect width="800" height="480" fill={"url(#" + id + "grid)"} />
          <g
            className="fi-registration"
            stroke="#8da18c"
            strokeWidth=".85"
            fill="none"
          >
            <path d="M17 32V17h16m733 0h17v16M17 447v16h16m733 0h17v-16" />
          </g>
          <g className="fi-assembly">
            {view === "section" ? (
              <Cutaway
                deepWater={deepWater}
                id={id}
                system={system}
                level={level}
              />
            ) : (
              <Overview
                deepWater={deepWater}
                id={id}
                system={system}
                rows={rows}
                zone={selectedZone}
                select={onZone}
                level={level}
              />
            )}
          </g>
          <g className="fi-probes">
            {sampleSensors.map((sensor) => {
              const {
                label: [lx, ly],
              } = positions[sensor.id];
              const [ax, ay] =
                system === "aero" &&
                view === "overview" &&
                sensor.id === "light"
                  ? p(245, 21, 126)
                  : positions[sensor.id][view];
              const [x, y] =
                view === "section" && sensor.id === "airTemp"
                  ? [485, 92]
                  : view === "section" && sensor.id === "rh"
                    ? [576, 122]
                    : [lx, ly];
              const selected = selectedSensor === sensor.id;
              const measured = values[sensor.id],
                warning = educational && (measured < sensor.min || measured > sensor.max);
              const readout = sensorValue(sensor, measured);
              const caption = selected
                ? i18n.t(sensor.short) + "  " + readout
                : i18n.t(sensor.short);
              const width = Math.max(39, caption.length * 6.4 + 25),
                alignRight = x > 500;
              const side = x + ((alignRight ? -1 : 1) * width) / 2;
              return (
                <g
                  key={sensor.id}
                  className={
                    "fi-probe fi-target" +
                    (selected ? " fi-probe-active" : "") +
                    (warning ? " fi-warning" : "")
                  }
                  {...targetProps(
                    () => chooseSensor(sensor.id),
                    sensor.name + ", " + readout,
                    selected,
                  )}
                >
                  <title>{sensor.name + " · " + readout}</title>
                  <path
                    className="fi-probe-wire"
                    d={path([
                      [side, y],
                      [side + (alignRight ? -11 : 11), y],
                      [ax, ay],
                    ])}
                  />
                  <circle
                    cx={ax}
                    cy={ay}
                    r={selected ? 4 : 2.4}
                    className="fi-pin"
                  />
                  <rect
                    x={x - width / 2 - 2}
                    y={y - 17}
                    width={width + 4}
                    height="34"
                    fill="transparent"
                  />
                  <rect
                    x={x - width / 2}
                    y={y - 10.5}
                    width={width}
                    height="21"
                    rx="4"
                    className="fi-probe-bg"
                  />
                  <circle
                    cx={x - width / 2 + 8}
                    cy={y}
                    r="2.2"
                    className="fi-indicator"
                  />
                  <text
                    x={x + 3}
                    y={y + 3.65}
                    textAnchor="middle"
                    className="fi-probe-text"
                  >
                    {caption}
                  </text>
                </g>
              );
            })}
          </g>
          <g className="fi-bottom-line">
            <path
              d="M44 421H754"
              fill="none"
              stroke="#b8c8b2"
              strokeWidth=".8"
            />
            <text x="45" y="447" className="fi-projection">
              {i18n.t(
                view === "overview" ? "OBLIQUE VIEW" : "LONGITUDINAL SECTION",
              )}
            </text>
            {rows.map((row, i) => (
              <g
                key={row}
                className={"fi-zone-choice" + (onZone ? " fi-target" : "")}
                {...targetProps(
                  onZone ? () => onZone(row) : undefined,
                  zoneLabel(row, zone),
                  row === zone,
                )}
              >
                <rect
                  x={754 - (rows.length - i) * 54}
                  y="430"
                  width="48"
                  height="24"
                  rx="3"
                  fill={row === zone ? "#356550" : "#e9f0e3"}
                  stroke={row === zone ? "#325b49" : "#a8bda8"}
                  strokeWidth=".8"
                />
                <text
                  x={778 - (rows.length - i) * 54}
                  y="445.7"
                  textAnchor="middle"
                  className="fi-ztext"
                  fill={row === zone ? "#f8f9ec" : "#385944"}
                >
                  {zoneName(row)}
                </text>
              </g>
            ))}
          </g>
        </svg>
        {system === "aero" && hasFlow && (
          <Mist
            active={inView}
            view={view}
            rows={rows.length}
            reduced={reduced}
          />
        )}
      </div>
      {!compact && (
        <div className="fi-mobile-probes" aria-label="Sensor probes">
          {sampleSensors.map((sensor) => (
            <button
              type="button"
              key={sensor.id}
              onClick={() => chooseSensor(sensor.id)}
              aria-pressed={selectedSensor === sensor.id}
            >
              {sensor.short}
              <span>{sensorValue(sensor, values[sensor.id])}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
