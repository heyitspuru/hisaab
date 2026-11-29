type Point = readonly [number, number];
type Range = readonly [number, number];
type Face = { kind: string; points: string };

const CENTER = 320;
const GROUND = 150;

const project = (x: number, y: number, z: number): Point => [CENTER + (x - y), GROUND + (x + y) / 2 - z];
const path = (corners: Point[]) => corners.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");

function block(x: Range, y: Range, z: Range, kind: string): Face[] {
  const [x0, x1] = x;
  const [y0, y1] = y;
  const [z0, z1] = z;
  return [
    { kind: `${kind}-r`, points: path([project(x1, y0, z0), project(x1, y1, z0), project(x1, y1, z1), project(x1, y0, z1)]) },
    { kind: `${kind}-l`, points: path([project(x0, y1, z0), project(x1, y1, z0), project(x1, y1, z1), project(x0, y1, z1)]) },
    { kind: `${kind}-t`, points: path([project(x0, y0, z1), project(x1, y0, z1), project(x1, y1, z1), project(x0, y1, z1)]) },
  ];
}

function front(x: Range, y: number, z: Range, kind: string): Face {
  return { kind, points: path([project(x[0], y, z[0]), project(x[1], y, z[0]), project(x[1], y, z[1]), project(x[0], y, z[1])]) };
}

function side(x: number, y: Range, z: Range, kind: string): Face {
  return { kind, points: path([project(x, y[0], z[0]), project(x, y[1], z[0]), project(x, y[1], z[1]), project(x, y[0], z[1])]) };
}

function flat(x: Range, y: Range, z: number, kind: string): Face {
  return { kind, points: path([project(x[0], y[0], z), project(x[1], y[0], z), project(x[1], y[1], z), project(x[0], y[1], z)]) };
}

const STATIONS = [-112, -38, 38, 112];

function at(t: number, faces: (dx: number, dy: number) => Face[]): Face[] {
  return faces(t, -t);
}

const plate = (cx: number, cy: number): Face[] => block([cx - 30, cx + 30], [cy - 30, cy + 30], [-7, 0], "plate");

const worksite = (cx: number, cy: number): Face[] => [
  ...plate(cx, cy),
  flat([cx - 24, cx + 2], [cy - 4, cy + 22], 0.2, "pond"),
  ...block([cx + 6, cx + 24], [cy - 22, cy - 6], [0, 7], "earth"),
  ...block([cx + 9, cx + 20], [cy - 19, cy - 9], [7, 12], "earth"),
  ...block([cx - 20, cx - 17], [cy - 24, cy - 21], [0, 26], "tool"),
  ...block([cx - 23, cx - 14], [cy - 24, cy - 22], [0, 8], "tool"),
];

const office = (cx: number, cy: number): Face[] => [
  ...plate(cx, cy),
  ...block([cx - 22, cx + 20], [cy - 16, cy + 18], [0, 26], "wall"),
  front([cx - 15, cx - 6], cy + 18, [11, 19], "pane"),
  front([cx + 2, cx + 11], cy + 18, [11, 19], "pane"),
  front([cx - 4, cx + 1], cy + 18, [0, 9], "door"),
  side(cx + 20, [cy - 10, cy - 2], [11, 19], "pane"),
  side(cx + 20, [cy + 4, cy + 12], [11, 19], "pane"),
  ...block([cx - 25, cx + 23], [cy - 19, cy + 21], [26, 29], "roof"),
  ...block([cx - 1, cx + 1], [cy - 1, cy + 1], [29, 48], "tool"),
  front([cx + 1, cx + 13], cy, [40, 48], "flag"),
];

const bank = (cx: number, cy: number): Face[] => [
  ...plate(cx, cy),
  ...block([cx - 24, cx + 22], [cy - 18, cy + 20], [0, 3], "wall"),
  ...[-18, -8, 2, 12].flatMap((dx) => block([cx + dx, cx + dx + 4], [cy + 12, cy + 16], [3, 23], "wall")),
  ...block([cx - 20, cx + 18], [cy - 16, cy + 10], [3, 23], "wall"),
  ...block([cx - 26, cx + 24], [cy - 20, cy + 22], [23, 27], "roof"),
  ...block([cx - 20, cx + 18], [cy - 15, cy + 16], [27, 31], "roof"),
  ...block([cx - 12, cx + 10], [cy - 9, cy + 10], [31, 34], "roof"),
];

const home = (cx: number, cy: number): Face[] => [
  ...plate(cx, cy),
  ...block([cx - 20, cx + 18], [cy - 14, cy + 18], [0, 22], "wall"),
  front([cx - 13, cx - 4], cy + 18, [9, 17], "pane"),
  front([cx + 3, cx + 11], cy + 18, [0, 14], "door"),
  side(cx + 18, [cy - 8, cy + 6], [9, 17], "pane"),
  ...block([cx - 24, cx + 22], [cy - 18, cy + 22], [22, 25], "roof"),
];

const trail = (from: number, to: number, kind: string): Face[] => {
  const faces: Face[] = [];
  const steps = 5;
  for (let i = 1; i < steps; i++) {
    const t = from + ((to - from) * i) / steps;
    faces.push(flat([t - 2.5, t + 2.5], [-t - 2.5, -t + 2.5], 0.3, kind));
  }
  return faces;
};

const SCENE: Face[] = [
  ...trail(STATIONS[0] + 32, STATIONS[1] - 32, "trail"),
  ...trail(STATIONS[1] + 32, STATIONS[2] - 32, "trail"),
  ...trail(STATIONS[2] + 32, STATIONS[3] - 32, "trail-todo"),
  ...at(STATIONS[0], worksite),
  ...at(STATIONS[1], office),
  ...at(STATIONS[2], bank),
  ...at(STATIONS[3], home),
];

const [coinX, coinY] = project(STATIONS[2], -STATIONS[2], 56);

export function Journey({ labels }: { labels: { title: string; note: string; state: "done" | "stuck" | "todo" }[] }) {
  return (
    <figure className="journey">
      <svg viewBox="26 50 588 150" role="img" aria-label={labels.map((l) => `${l.title}: ${l.note}`).join(". ")}>
        {SCENE.map((f, i) => (
          <polygon key={i} className={`f-${f.kind}`} points={f.points} />
        ))}
        <g transform={`translate(${coinX.toFixed(1)} ${coinY.toFixed(1)})`}>
          <ellipse className="coin-halo" rx="28" ry="14" />
          <g className="coin-bob">
            <ellipse className="coin-side" cy="5" rx="17" ry="8.5" />
            <ellipse className="coin-top" rx="17" ry="8.5" />
            <text className="coin-mark" y="4" textAnchor="middle" fontSize="12">
              ₹
            </text>
            <g className="coin-x" transform="translate(19 -14)">
              <circle r="8" />
              <path d="M-3 -3 L3 3 M3 -3 L-3 3" />
            </g>
          </g>
        </g>
      </svg>
      <figcaption className="journey-labels">
        {labels.map((l) => (
          <span key={l.title} className={`jl jl-${l.state}`}>
            <b>{l.title}</b>
            {l.note}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
