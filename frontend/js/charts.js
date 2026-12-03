/**
 * Lightweight, zero-dependency responsive SVG multi-series chart.
 */
export function renderTelemetryChart(container, rows) {
  container.innerHTML = "";

  if (!rows || rows.length === 0) {
    const empty = document.createElement("div");
    empty.className = "chart-empty";
    empty.textContent = "Ingest sensor readings or sign in to visualize telemetry trends.";
    container.appendChild(empty);
    return;
  }

  // Chronological order (oldest -> newest)
  const ordered = [...rows].slice(0, 20).reverse();
  const width = 680;
  const height = 260;
  const pad = { top: 20, right: 20, bottom: 32, left: 40 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const series = [
    { key: "Soil_Moisture", color: "#14b8a6", label: "Soil Moisture" },
    { key: "Soil_Humidity", color: "#38bdf8", label: "Soil Humidity" },
    { key: "Air_temperature_C", color: "#f59e0b", label: "Air Temp" },
  ];

  const maxY = 100;
  const xFor = (i) =>
    ordered.length === 1
      ? pad.left + plotW / 2
      : pad.left + (i / (ordered.length - 1)) * plotW;
  const yFor = (val) => {
    const clamped = Math.max(0, Math.min(maxY, Number(val ?? 0)));
    return pad.top + plotH - (clamped / maxY) * plotH;
  };

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.style.width = "100%";
  svg.style.height = "100%";

  // Horizontal grid lines
  [0, 25, 50, 75, 100].forEach((tick) => {
    const y = yFor(tick);
    const line = document.createElementNS(svgNS, "line");
    line.setAttribute("x1", pad.left);
    line.setAttribute("x2", width - pad.right);
    line.setAttribute("y1", y);
    line.setAttribute("y2", y);
    line.setAttribute("stroke", "rgba(148,163,184,0.18)");
    line.setAttribute("stroke-dasharray", "3 4");
    svg.appendChild(line);

    const txt = document.createElementNS(svgNS, "text");
    txt.setAttribute("x", pad.left - 8);
    txt.setAttribute("y", y + 4);
    txt.setAttribute("text-anchor", "end");
    txt.setAttribute("fill", "#93aab5");
    txt.setAttribute("font-size", "11");
    txt.textContent = String(tick);
    svg.appendChild(txt);
  });

  // Series lines and points
  series.forEach((s) => {
    const points = ordered.map((row, i) => `${xFor(i).toFixed(1)},${yFor(row[s.key]).toFixed(1)}`);
    const polyline = document.createElementNS(svgNS, "polyline");
    polyline.setAttribute("fill", "none");
    polyline.setAttribute("stroke", s.color);
    polyline.setAttribute("stroke-width", "2.5");
    polyline.setAttribute("stroke-linejoin", "round");
    polyline.setAttribute("stroke-linecap", "round");
    polyline.setAttribute("points", points.join(" "));
    svg.appendChild(polyline);

    ordered.forEach((row, i) => {
      const circle = document.createElementNS(svgNS, "circle");
      circle.setAttribute("cx", xFor(i).toFixed(1));
      circle.setAttribute("cy", yFor(row[s.key]).toFixed(1));
      circle.setAttribute("r", "3.6");
      circle.setAttribute("fill", s.color);
      const title = document.createElementNS(svgNS, "title");
      title.textContent = `#${row.id ?? i + 1} ${s.label}: ${row[s.key]}`;
      circle.appendChild(title);
      svg.appendChild(circle);
    });
  });

  // X-axis labels (first, middle, last)
  const labelIndices =
    ordered.length <= 3
      ? ordered.map((_, idx) => idx)
      : [0, Math.floor((ordered.length - 1) / 2), ordered.length - 1];

  labelIndices.forEach((idx) => {
    const row = ordered[idx];
    const txt = document.createElementNS(svgNS, "text");
    txt.setAttribute("x", xFor(idx).toFixed(1));
    txt.setAttribute("y", height - 8);
    txt.setAttribute("text-anchor", "middle");
    txt.setAttribute("fill", "#93aab5");
    txt.setAttribute("font-size", "11");
    txt.textContent = row.id ? `#${row.id}` : `T${idx + 1}`;
    svg.appendChild(txt);
  });

  container.appendChild(svg);
}
