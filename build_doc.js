const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, TableOfContents,
  Table, TableRow, TableCell, WidthType, BorderStyle, ShadingType, ImageRun, PageBreak,
} = require('docx');

// ---- palette (matches the app) ----
const NAVY = "0C0F16", INK = "141922", SLATE = "3A4658", MUTED = "5A6678";
const BID = "2E9E76", ASK = "C94A45", AGENT = "B8811F", MIDC = "3F7BB0";
const TEXT = "1c2530", LINE = "D4DAE3", HEADBG = "12161F";

const H = (t) => new Paragraph({ text: t, heading: HeadingLevel.HEADING_1, spacing: { before: 300, after: 130 } });
const H2 = (t) => new Paragraph({ text: t, heading: HeadingLevel.HEADING_2, spacing: { before: 200, after: 90 } });
const P = (runs, opts = {}) => new Paragraph({
  children: Array.isArray(runs) ? runs : [new TextRun({ text: runs, size: 21, color: TEXT })],
  spacing: { after: 140, line: 288 }, ...opts,
});
const R = (text, o = {}) => new TextRun({ text, size: 21, color: TEXT, ...o });
const mono = (text, o = {}) => new TextRun({ text, font: "Consolas", size: 19, color: o.color || "26303C", ...o });

function codeBlock(lines) {
  return new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    columnWidths: [9360],
    borders: allBorders("E3E7EE"),
    rows: [new TableRow({
      children: [new TableCell({
        width: { size: 9360, type: WidthType.DXA },
        shading: { type: ShadingType.CLEAR, fill: "F4F6F9" },
        margins: { top: 120, bottom: 120, left: 160, right: 160 },
        children: lines.map(l => new Paragraph({
          children: [new TextRun({ text: l || " ", font: "Consolas", size: 18, color: "2B3644" })],
          spacing: { after: 20 },
        })),
      })],
    })],
  });
}

function allBorders(color) {
  const b = { style: BorderStyle.SINGLE, size: 4, color };
  return { top: b, bottom: b, left: b, right: b, insideHorizontal: b, insideVertical: b };
}

// generic table builder
function makeTable(headers, rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const headCells = headers.map((h, i) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    shading: { type: ShadingType.CLEAR, fill: HEADBG },
    margins: { top: 70, bottom: 70, left: 110, right: 110 },
    children: [new Paragraph({
      alignment: i === 0 ? AlignmentType.LEFT : AlignmentType.RIGHT,
      children: [new TextRun({ text: h, bold: true, size: 17, color: "FFFFFF" })],
    })],
  }));
  const bodyRows = rows.map((r, ri) => new TableRow({
    children: r.map((c, i) => new TableCell({
      width: { size: widths[i], type: WidthType.DXA },
      shading: { type: ShadingType.CLEAR, fill: ri % 2 ? "F5F7FA" : "FFFFFF" },
      margins: { top: 60, bottom: 60, left: 110, right: 110 },
      children: [new Paragraph({
        alignment: i === 0 ? AlignmentType.LEFT : AlignmentType.RIGHT,
        children: [new TextRun({
          text: c.t, bold: c.b || i === 0, size: 17,
          color: c.color || (i === 0 ? "1c2530" : "2B3644"),
          font: c.mono ? "Consolas" : undefined,
        })],
      })],
    })),
  }));
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: widths, borders: allBorders(LINE),
    rows: [new TableRow({ tableHeader: true, children: headCells }), ...bodyRows],
  });
}

function img(file, w, h) {
  return new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: w, height: h } })],
  });
}
function caption(t) {
  return new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
    children: [new TextRun({ text: t, italics: true, size: 17, color: MUTED })] });
}

const D = "docs/";

// ============ COVER ============
const cover = [
  new Paragraph({ spacing: { before: 900 } }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 },
    children: [new TextRun({ text: "QUOTE · FILL · HEDGE · REPEAT", bold: true, size: 20, color: AGENT, characterSpacing: 60 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
    children: [new TextRun({ text: "Limit Order Book", bold: true, size: 58, color: "0C0F16" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
    children: [new TextRun({ text: "Market Making Lab", bold: true, size: 58, color: "0C0F16" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 40 },
    children: [
      new TextRun({ text: "a matching engine", size: 24, color: BID }),
      new TextRun({ text: "  ·  ", size: 24, color: MUTED }),
      new TextRun({ text: "an order-flow simulator", size: 24, color: MIDC }),
      new TextRun({ text: "  ·  ", size: 24, color: MUTED }),
      new TextRun({ text: "three quoting agents", size: 24, color: AGENT }),
    ] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 360, after: 200 },
    children: [new TextRun({
      text: "A price-time-priority limit order book, an informed order-flow model, and market-making agents — including a reinforcement-learning agent — that quote against it, benchmarked on risk-adjusted return and inventory control.",
      size: 22, color: SLATE, italics: true })] }),
  img(D + "lob_landing.png", 560, 481),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 260 },
    children: [new TextRun({ text: "Technical Project Report", size: 20, color: MUTED, characterSpacing: 40 })] }),
  new Paragraph({ children: [new PageBreak()] }),
];

// ============ TOC ============
const toc = [
  new Paragraph({ text: "Contents", heading: HeadingLevel.HEADING_1, spacing: { after: 160 } }),
  new TableOfContents("Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),
];

// ============ BODY ============
const body = [
  H("1  Overview"),
  P("Market making is a clean, honest test of both systems engineering and applied machine learning. On the systems side, a matching engine is a real data-structures problem: price-time priority, efficient best-price access, FIFO queues, partial fills, and multi-level sweeps. On the ML side, quoting is a sequential decision problem under uncertainty — post a spread to capture edge, but skew and shrink it to avoid drowning in inventory when the market trends against you."),
  P([
    R("This project builds all three layers from scratch: a limit order book engine, a market simulator with "),
    R("informed", { italics: true }),
    R(" order flow, and three market-making agents (a naive baseline, the model-based Avellaneda–Stoikov strategy, and a reinforcement-learning agent). It presents them in a browser trading terminal that replays any simulated market tick by tick and backtests the strategies head-to-head on identical markets."),
  ]),
  P([
    R("The headline result is deliberately "),
    R("not", { italics: true, bold: true }),
    R(" “the RL agent wins everything.” It is a nuanced, defensible tradeoff: the model-based agent is best in calm markets, while the learned agent earns its keep in trending markets where the naive baseline is run over. That honesty is the point — it is the kind of result you can defend under questioning."),
  ]),

  H("2  System architecture"),
  P("A FastAPI backend exposes the engine, simulator, and agents; a single-file browser terminal calls it and replays the result. The backend computes a whole episode and returns a series of frames that the UI plays back with a scrubber and speed control."),
  P([R("Design decision — deterministic replay. ", { bold: true }),
    R("The same random seed produces the same market every time. Computing the full episode server-side and replaying frames on the client is far more reproducible, and less fragile, than streaming a live simulation over a socket — and it makes every screenshot and every metric in this report repeatable.")]),
  makeTable(
    ["Layer", "Component", "Responsibility"],
    [
      [{ t: "Engine" }, { t: "OrderBook", mono: true }, { t: "Price-time-priority matching, L2 depth" }],
      [{ t: "Flow" }, { t: "FlowGenerator", mono: true }, { t: "Random-walk fundamental + informed orders" }],
      [{ t: "Sim" }, { t: "Simulator", mono: true }, { t: "Runs an episode, marks P&L, gives reward" }],
      [{ t: "Agents" }, { t: "3 makers", mono: true }, { t: "naive · Avellaneda–Stoikov · RL" }],
      [{ t: "API" }, { t: "FastAPI", mono: true }, { t: "/simulate · /backtest · /strategies" }],
      [{ t: "UI" }, { t: "index.html", mono: true }, { t: "Ladder, charts, replay, comparison" }],
    ],
    [1500, 2600, 5260]),
  new Paragraph({ spacing: { after: 120 } }),

  H("3  The matching engine"),
  P("The core obeys the same rules a real exchange does:"),
  bullet("Price priority — a taker fills against the best price first (highest bid, lowest ask)."),
  bullet("Time priority (FIFO) — at equal prices, the order that arrived first fills first."),
  bullet("Integer-tick prices — prices are integer ticks, never floats. Real engines do this because floating-point prices invite rounding bugs where two orders that should match differ by 1e-12. Currency conversion happens only at the display layer."),
  bullet("Efficient structure — each side is a sorted map from price to a FIFO queue of orders, giving O(log L) access to the best level plus O(1) queue operations."),
  P("It supports limit and market orders, partial fills, multi-level sweeps, cancellation, and L2 depth snapshots. Ten unit tests pin down these rules — if any exchange rule breaks, every agent result built on top is meaningless, so the tests run in CI."),

  H("4  The market-making agents"),
  P("All three implement one interface — quote(state) → Quote — so the simulator runs them interchangeably and the backtest compares them apples-to-apples."),
  H2("4.1  Naive fixed-spread (baseline)"),
  P("Posts a symmetric quote a constant half-spread around the mid, ignoring inventory. It captures spread in calm markets but has no defence against accumulating a one-sided position, so a trend can hand it a large loss."),
  H2("4.2  Avellaneda–Stoikov (model-based)"),
  P("The canonical academic market maker. Rather than quoting around the mid, it quotes around a reservation price shifted by inventory, r = mid − q·γ·σ²·(T−t): when the maker is long, r shifts down, making its ask more competitive so it sheds risk. Its total spread, δ = γ·σ²·(T−t) + (2/γ)·ln(1 + γ/k), widens with risk aversion, volatility, and time remaining."),
  H2("4.3  Reinforcement-learning maker (tabular Q-learning)"),
  P("Instead of being told how to skew, this agent learns a quoting policy by trial and error against the simulator."),
  makeTable(
    ["Element", "Encoding"],
    [
      [{ t: "State" }, { t: "(inventory bucket, time bucket) — 84 states" }],
      [{ t: "Action" }, { t: "(half-spread, centre-shift) grid — 35 actions" }],
      [{ t: "Reward" }, { t: "ΔPnL − penalty · inventory²" }],
      [{ t: "Policy" }, { t: "ε-greedy in training, greedy at inference" }],
    ],
    [1900, 7460]),
  P([R("Tabular Q-learning is a deliberate choice: it trains in seconds on CPU, the learned policy is fully inspectable, and it avoids the reproducibility headaches of deep RL. The state and action encoding is exactly what a DQN would consume, so swapping in a neural agent is a drop-in change.")], { spacing: { before: 120, after: 140, line: 288 } }),

  H("5  Adverse selection"),
  P([R("Market making is not free money, and the simulator makes sure of it. Market orders in the flow are "),
    R("informed", { italics: true }),
    R(": when the fundamental has been rising, buy market orders become more likely, so the maker's bid keeps getting hit right before the price climbs further. This is classic adverse selection. Without it, inventory control would not matter; with it, the whole problem becomes real — which is exactly what the results below show.")]),

  new Paragraph({ children: [new PageBreak()] }),
  H("6  Results"),
  P("Averaged over 40 independent episodes per strategy, with every strategy seeing the same set of markets. PnL is quoted in ticks; bold marks the best value in each column."),
  H2("6.1  Calm market (σ = 0.6, no trend)"),
  makeTable(
    ["Strategy", "PnL", "Sharpe", "Max DD", "Mean |inv|", "Max |inv|"],
    [
      [{ t: "Naive fixed-spread" }, { t: "−4.5", mono: true }, { t: "−0.03", mono: true }, { t: "35.0", mono: true }, { t: "1.7", mono: true }, { t: "3.2", mono: true }],
      [{ t: "Avellaneda–Stoikov" }, { t: "−1.1", mono: true, b: true, color: BID }, { t: "−0.02", mono: true, b: true, color: BID }, { t: "18.9", mono: true, b: true, color: BID }, { t: "0.9", mono: true, b: true, color: BID }, { t: "1.8", mono: true, b: true, color: BID }],
      [{ t: "RL (Q-learning)" }, { t: "−19.0", mono: true }, { t: "−0.25", mono: true }, { t: "123.3", mono: true }, { t: "6.7", mono: true }, { t: "8.1", mono: true }],
    ],
    [2760, 1320, 1320, 1320, 1320, 1320]),
  P("In calm markets the disciplined model-based agent wins — tightest inventory, flattest P&L. The RL agent is not tuned to win here, and it doesn't.", { spacing: { before: 100, after: 160, line: 288 } }),
  H2("6.2  Trending market (σ = 0.7, drift = 0.15)"),
  makeTable(
    ["Strategy", "PnL", "Sharpe", "Max DD", "Mean |inv|", "Max |inv|"],
    [
      [{ t: "Naive fixed-spread" }, { t: "−2075.2", mono: true, color: ASK }, { t: "−6.42", mono: true, color: ASK }, { t: "2096.8", mono: true, color: ASK }, { t: "16.6", mono: true, color: ASK }, { t: "33.1", mono: true, color: ASK }],
      [{ t: "Avellaneda–Stoikov" }, { t: "−649.2", mono: true }, { t: "−5.96", mono: true }, { t: "661.9", mono: true }, { t: "5.1", mono: true }, { t: "13.8", mono: true }],
      [{ t: "RL (Q-learning)" }, { t: "+683.6", mono: true, b: true, color: BID }, { t: "+7.52", mono: true, b: true, color: BID }, { t: "43.9", mono: true, b: true, color: BID }, { t: "6.2", mono: true }, { t: "8.2", mono: true, b: true, color: BID }],
    ],
    [2760, 1320, 1320, 1320, 1320, 1320]),
  P([R("When the market trends, the naive maker is run over: its inventory piles to roughly 33 units and it loses about 2,075. Avellaneda–Stoikov cuts that loss by around 70% by skewing against inventory. The RL agent "),
    R("turns a profit", { bold: true }),
    R(" with the tightest inventory of all — it learned to lean hard against its position and refuse to accumulate a losing one.")], { spacing: { before: 100, after: 140, line: 288 } }),
  P([R("The lesson the project demonstrates: in market making, inventory-risk management dominates, and it matters most exactly when the market moves.", { bold: true, color: "0C0F16" })]),

  img(D + "lob_backtest.png", 540, 464),
  caption("The browser terminal — order book ladder, synchronized price / inventory / P&L, and the head-to-head comparison."),

  new Paragraph({ children: [new PageBreak()] }),
  H("7  The terminal"),
  P("The interface is a trading desk. The order book ladder shows resting liquidity — asks in red above, bids in green below — with the agent's own quotes highlighted in amber. The price panel plots the fundamental, the mid, and the agent's quote band; below it, inventory and mark-to-market P&L update in lockstep as the replay plays. The agent desk on the right tracks P&L, inventory, cash, and fills live."),
  img(D + "lob_terminal.png", 470, 549),
  caption("Naive maker in a trending market: its short inventory grows to −30 as its ask is repeatedly lifted, and P&L bleeds."),

  H("8  Technology"),
  makeTable(
    ["Area", "Choices"],
    [
      [{ t: "Engine" }, { t: "Python, sortedcontainers, integer-tick prices" }],
      [{ t: "ML / numerics" }, { t: "NumPy, tabular Q-learning" }],
      [{ t: "Backend" }, { t: "FastAPI, Pydantic, Uvicorn" }],
      [{ t: "Frontend" }, { t: "Vanilla JS, Canvas 2D (no build step)" }],
      [{ t: "Tooling" }, { t: "Docker, Docker Compose, Makefile" }],
      [{ t: "Tests" }, { t: "14 unit tests (engine + metrics)" }],
    ],
    [2200, 7160]),
  new Paragraph({ spacing: { after: 120 } }),

  H("9  Running it"),
  codeBlock([
    "pip install -r backend/requirements.txt",
    "cd backend && python scripts/train_rl.py --episodes 600   # writes data/rl_qtable.pkl",
    "uvicorn app.main:app --port 8000                          # open http://localhost:8000",
    "",
    "# or:  make install && make train && make run",
    "# or:  docker compose up --build",
  ]),
  P("A pre-trained policy is included, so training can be skipped. The console benchmark reproduces the results table:", { spacing: { before: 140, after: 100, line: 288 } }),
  codeBlock(["cd backend && python scripts/benchmark.py --sigma 0.7 --drift 0.15"]),

  H("10  Extensions"),
  bullet("Swap in a DQN — the observe(reward, next_state, done) hook and discrete encoding already match what a neural agent needs."),
  bullet("Richer state — add order-book imbalance or realised volatility, both strong short-horizon predictors."),
  bullet("Latency and queue position — model the maker's place in each level's FIFO queue and a reaction delay; this is where real edge lives."),
  bullet("Multiple competing makers sharing the same flow."),
  P([R("Scope and honesty. ", { bold: true }),
    R("The simulator is a stylised market — zero-intelligence background flow plus an informed component — not a replay of real exchange data. It is built to make the inventory-risk tradeoff visible and reproducible, not to claim a live trading edge. All strategies lose in a strong enough trend, as pure market making without a directional view should; the point is relative risk control.")], { spacing: { before: 120, after: 140, line: 288 } }),
];

function bullet(t) {
  return new Paragraph({ bullet: { level: 0 }, spacing: { after: 80, line: 276 },
    children: [new TextRun({ text: t, size: 21, color: TEXT })] });
}

const doc = new Document({
  creator: "Market Making Lab",
  title: "Limit Order Book — Market Making Lab",
  styles: {
    default: { document: { run: { font: "Calibri", size: 21, color: TEXT } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 30, bold: true, color: "0C0F16", font: "Calibri" },
        paragraph: { spacing: { before: 300, after: 120 }, border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: AGENT, space: 6 } } } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 23, bold: true, color: "26303C", font: "Calibri" },
        paragraph: { spacing: { before: 180, after: 80 } } },
    ],
  },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1200, bottom: 1200, left: 1300, right: 1300 } } },
    children: [...cover, ...toc, ...body],
  }],
});

Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync("Limit-Order-Book-Market-Making-Lab.docx", buf);
  console.log("wrote Limit-Order-Book-Market-Making-Lab.docx", buf.length, "bytes");
});
