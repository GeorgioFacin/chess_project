<script setup>
import { computed, onMounted, ref, watch } from "vue";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

const selectedTimeClass = ref("all");
const chartMode = ref("mode"); // "mode" | "day" | "weekday"
const games = ref([]);
const total = ref(0);
const counts = ref({});
const loading = ref(false);
const error = ref("");
const hoveredBar = ref(null);

const WEEKDAYS_DE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const WEEKDAYS_FULL_DE = [
  "Montag",
  "Dienstag",
  "Mittwoch",
  "Donnerstag",
  "Freitag",
  "Samstag",
  "Sonntag",
];

function parseUtcDate(dateUtcStr) {
  if (!dateUtcStr) return null;
  // Erwartet z. B. "2026-12-25 14:30 UTC"
  const isoCandidate = dateUtcStr.replace(" UTC", "T00:00:00Z").replace(" ", "T");
  const datePart = dateUtcStr.slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(datePart)) return null;
  const d = new Date(`${datePart}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? null : d;
}

function getWeekdayIndex(dateUtcStr) {
  const d = parseUtcDate(dateUtcStr);
  if (!d) return null;
  // JS getUTCDay(): 0 = Sonntag -> auf 0 = Montag..6 = Sonntag mappen
  return (d.getUTCDay() + 6) % 7;
}

const timeClassOptions = computed(() => {
  const knownOrder = ["bullet", "blitz", "rapid", "daily"];
  const keys = Array.from(
    new Set([...knownOrder, ...Object.keys(counts.value || {})])
  );

  return [
    { value: "all", label: "Alle", count: total.value },
    ...keys.map((key) => ({
      value: key,
      label: formatTimeClass(key),
      count: counts.value[key] ?? 0,
    })),
  ];
});

const modeBars = computed(() => {
  const knownOrder = ["bullet", "blitz", "rapid", "daily"];
  const keys = Array.from(
    new Set([...knownOrder, ...Object.keys(counts.value || {})])
  );

  return keys.map((key) => ({
    key,
    label: formatTimeClass(key),
    fullLabel: formatTimeClass(key),
    value: counts.value[key] ?? 0,
    color: colorForTimeClass(key),
    filterValue: key,
  }));
});

const dayBars = computed(() => {
  const map = new Map();
  for (const game of games.value) {
    const day = (game.date_utc || "").slice(0, 10) || "Unbekannt";
    map.set(day, (map.get(day) ?? 0) + 1);
  }

  return Array.from(map.entries())
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([day, value]) => {
      const wdIdx = getWeekdayIndex(day);
      const wdShort = wdIdx !== null ? WEEKDAYS_DE[wdIdx] : "";
      const wdFull = wdIdx !== null ? WEEKDAYS_FULL_DE[wdIdx] : "";
      return {
        key: day,
        label: wdShort ? `${day.slice(5)} (${wdShort})` : day.slice(5),
        fullLabel: wdFull ? `${wdFull}, ${day} (UTC)` : `${day} (UTC)`,
        value,
        color: "#2563eb",
        filterValue: null,
      };
    });
});

const weekdayBars = computed(() => {
  const buckets = Array.from({ length: 7 }, (_, i) => ({
    key: `wd-${i}`,
    label: WEEKDAYS_DE[i],
    fullLabel: `${WEEKDAYS_FULL_DE[i]} (UTC)`,
    value: 0,
    color: i >= 5 ? "#7c3aed" : "#0f766e",
    filterValue: null,
  }));

  for (const game of games.value) {
    const idx = getWeekdayIndex(game.date_utc);
    if (idx !== null) {
      buckets[idx].value += 1;
    }
  }

  return buckets;
});

const activeBars = computed(() => {
  if (chartMode.value === "mode") return modeBars.value;
  if (chartMode.value === "weekday") return weekdayBars.value;
  return dayBars.value;
});

const maxBarValue = computed(() => {
  const max = Math.max(0, ...activeBars.value.map((b) => b.value));
  return max === 0 ? 1 : max;
});

const chartLayout = computed(() => {
  const count = Math.max(activeBars.value.length, 1);
  const leftPad = 64;
  const rightPad = 24;
  const topPad = 36;
  const bottomPad = 56;
  const plotHeight = 360;
  const svgHeight = topPad + plotHeight + bottomPad;

  const slotWidth =
    chartMode.value === "mode"
      ? 180
      : chartMode.value === "weekday"
        ? 155
        : 108;
  const barWidth = Math.min(110, Math.max(32, Math.round(slotWidth * 0.58)));
  const svgWidth = Math.max(760, leftPad + rightPad + count * slotWidth);

  return {
    leftPad,
    rightPad,
    topPad,
    bottomPad,
    plotHeight,
    baselineY: topPad + plotHeight,
    slotWidth,
    barWidth,
    svgWidth,
    svgHeight,
  };
});

function colorForTimeClass(timeClass) {
  switch (timeClass) {
    case "bullet":
      return "#dc2626";
    case "blitz":
      return "#d97706";
    case "rapid":
      return "#16a34a";
    case "daily":
      return "#2563eb";
    default:
      return "#6b7280";
  }
}

function formatTimeClass(value) {
  if (!value) return "Unbekannt";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

async function fetchGames() {
  loading.value = true;
  error.value = "";

  try {
    const params = new URLSearchParams();
    if (selectedTimeClass.value && selectedTimeClass.value !== "all") {
      params.set("time_class", selectedTimeClass.value);
    }

    const query = params.toString();
    const url = `${API_BASE}/api/games${query ? `?${query}` : ""}`;
    const res = await fetch(url);

    if (!res.ok) {
      throw new Error(`HTTP ${res.status}: ${res.statusText}`);
    }

    const data = await res.json();
    total.value = data.total ?? 0;
    counts.value = data.counts ?? {};
    games.value = Array.isArray(data.games) ? data.games : [];
  } catch (err) {
    error.value =
      err instanceof Error ? err.message : "Fehler beim Laden der Partien.";
  } finally {
    loading.value = false;
  }
}

function handleBarClick(bar) {
  if (!bar.filterValue) return;
  selectedTimeClass.value =
    selectedTimeClass.value === bar.filterValue ? "all" : bar.filterValue;
}

watch(selectedTimeClass, () => {
  fetchGames();
});

onMounted(() => {
  fetchGames();
});
</script>

<template>
  <main class="page">
    <header class="header">
      <div>
        <h1>Chess.com Partien</h1>
        <p class="subtitle">Lokales SQLite-Archiv über FastAPI (limotaz)</p>
      </div>
      <button class="btn" :disabled="loading" @click="fetchGames">
        {{ loading ? "Lade..." : "Neu laden" }}
      </button>
    </header>

    <section class="filters" aria-label="Filter nach Zeitkontrolle">
      <button
        v-for="opt in timeClassOptions"
        :key="opt.value"
        class="chip"
        :class="{ active: selectedTimeClass === opt.value }"
        @click="selectedTimeClass = opt.value"
      >
        <span>{{ opt.label }}</span>
        <span class="badge">{{ opt.count }}</span>
      </button>
    </section>

    <p v-if="error" class="error">
      Backend nicht erreichbar oder Fehler: {{ error }}
    </p>

    <section class="card chart-card">
      <div class="chart-header">
        <div>
          <h2>Balkendiagramm</h2>
          <p class="chart-hint">
            {{
              chartMode === "mode"
                ? "Klick auf einen Balken filtert nach Modus."
                : chartMode === "weekday"
                  ? "Verteilung der aktuell geladenen Partien nach Wochentag (Mo–So, UTC)."
                  : "Verteilung der aktuell geladenen Partien pro Tag inkl. Wochentag (UTC)."
            }}
          </p>
        </div>
        <div class="segmented" role="group" aria-label="Diagrammansicht">
          <button
            class="seg-btn"
            :class="{ active: chartMode === 'mode' }"
            @click="chartMode = 'mode'"
          >
            Nach Modus
          </button>
          <button
            class="seg-btn"
            :class="{ active: chartMode === 'weekday' }"
            @click="chartMode = 'weekday'"
          >
            Nach Wochentag
          </button>
          <button
            class="seg-btn"
            :class="{ active: chartMode === 'day' }"
            @click="chartMode = 'day'"
          >
            Nach Tag
          </button>
        </div>
      </div>

      <div v-if="activeBars.length === 0" class="empty">
        Keine Daten für das Diagramm vorhanden.
      </div>

      <div v-else class="chart-wrap">
        <div class="tooltip-slot">
          <div v-if="hoveredBar" class="tooltip">
            <strong>{{ hoveredBar.fullLabel || hoveredBar.label }}</strong>:
            {{ hoveredBar.value }}
            {{ hoveredBar.value === 1 ? "Partie" : "Partien" }}
          </div>
        </div>

        <svg
          class="bar-chart"
          :viewBox="`0 0 ${chartLayout.svgWidth} ${chartLayout.svgHeight}`"
          :style="{ minWidth: `${Math.min(chartLayout.svgWidth, 1320)}px` }"
          role="img"
          aria-label="Balkendiagramm der Schachpartien"
        >
          <!-- Horizontale Rasterlinien -->
          <g class="grid">
            <line
              :x1="chartLayout.leftPad"
              :y1="chartLayout.topPad"
              :x2="chartLayout.svgWidth - chartLayout.rightPad"
              :y2="chartLayout.topPad"
            />
            <line
              :x1="chartLayout.leftPad"
              :y1="chartLayout.topPad + chartLayout.plotHeight * 0.5"
              :x2="chartLayout.svgWidth - chartLayout.rightPad"
              :y2="chartLayout.topPad + chartLayout.plotHeight * 0.5"
            />
            <line
              :x1="chartLayout.leftPad"
              :y1="chartLayout.baselineY"
              :x2="chartLayout.svgWidth - chartLayout.rightPad"
              :y2="chartLayout.baselineY"
            />
            <text :x="chartLayout.leftPad - 12" :y="chartLayout.topPad + 5" text-anchor="end">
              {{ maxBarValue }}
            </text>
            <text
              :x="chartLayout.leftPad - 12"
              :y="chartLayout.topPad + chartLayout.plotHeight * 0.5 + 5"
              text-anchor="end"
            >
              {{ Math.round(maxBarValue / 2) }}
            </text>
            <text :x="chartLayout.leftPad - 12" :y="chartLayout.baselineY + 5" text-anchor="end">
              0
            </text>
          </g>

          <!-- Balken -->
          <g
            v-for="(bar, idx) in activeBars"
            :key="bar.key"
            class="bar-group"
            :class="{ clickable: Boolean(bar.filterValue) }"
            @mouseenter="hoveredBar = bar"
            @mouseleave="hoveredBar = null"
            @click="handleBarClick(bar)"
          >
            <rect
              :x="
                chartLayout.leftPad +
                idx * chartLayout.slotWidth +
                (chartLayout.slotWidth - chartLayout.barWidth) / 2
              "
              :y="
                chartLayout.baselineY -
                (bar.value / maxBarValue) * chartLayout.plotHeight
              "
              :width="chartLayout.barWidth"
              :height="
                Math.max(4, (bar.value / maxBarValue) * chartLayout.plotHeight)
              "
              rx="10"
              :fill="bar.color"
              :opacity="
                selectedTimeClass === 'all' ||
                !bar.filterValue ||
                selectedTimeClass === bar.filterValue
                  ? 1
                  : 0.32
              "
            />
            <text
              :x="
                chartLayout.leftPad +
                idx * chartLayout.slotWidth +
                chartLayout.slotWidth / 2
              "
              :y="
                chartLayout.baselineY -
                (bar.value / maxBarValue) * chartLayout.plotHeight -
                10
              "
              text-anchor="middle"
              class="bar-value"
            >
              {{ bar.value }}
            </text>
            <text
              :x="
                chartLayout.leftPad +
                idx * chartLayout.slotWidth +
                chartLayout.slotWidth / 2
              "
              :y="chartLayout.baselineY + 28"
              text-anchor="middle"
              class="bar-label"
            >
              {{ bar.label }}
            </text>
          </g>
        </svg>
      </div>
    </section>
  </main>
</template>

<style scoped>
.page {
  max-width: 1320px;
  margin: 2rem auto;
  padding: 0 1.5rem;
  font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
  color: #111827;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  margin-bottom: 1.25rem;
}

h1 {
  margin: 0;
  font-size: 1.8rem;
}

h2 {
  margin: 0;
  font-size: 1.25rem;
}

.subtitle,
.chart-hint {
  margin: 0.25rem 0 0;
  color: #6b7280;
  font-size: 0.95rem;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1.25rem;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.9rem;
  border: 1px solid #d1d5db;
  border-radius: 999px;
  background: #fff;
  cursor: pointer;
  font-size: 0.92rem;
}

.chip.active {
  border-color: #111827;
  background: #111827;
  color: #fff;
}

.badge {
  font-size: 0.8rem;
  padding: 0.1rem 0.5rem;
  border-radius: 999px;
  background: rgba(107, 114, 128, 0.16);
}

.chip.active .badge {
  background: rgba(255, 255, 255, 0.22);
}

.card {
  border: 1px solid #e5e7eb;
  border-radius: 14px;
  background: #fff;
}

.chart-card {
  padding: 1.5rem 1.75rem;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 1rem;
  flex-wrap: wrap;
  margin-bottom: 0.75rem;
}

.segmented {
  display: inline-flex;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  overflow: hidden;
}

.seg-btn {
  border: 0;
  background: #fff;
  color: #374151;
  padding: 0.45rem 0.85rem;
  font-size: 0.88rem;
  cursor: pointer;
}

.seg-btn.active {
  background: #111827;
  color: #fff;
}

.chart-wrap {
  width: 100%;
  overflow-x: auto;
}

.tooltip-slot {
  min-height: 2.1rem;
  display: flex;
  align-items: center;
  margin-bottom: 0.25rem;
}

.tooltip {
  display: inline-block;
  padding: 0.35rem 0.75rem;
  border-radius: 8px;
  background: #111827;
  color: #fff;
  font-size: 0.88rem;
}

.bar-chart {
  width: 100%;
  height: 452px;
  display: block;
}

.grid line {
  stroke: #e5e7eb;
  stroke-dasharray: 5 5;
}

.grid text {
  fill: #6b7280;
  font-size: 14px;
}

.bar-group.clickable {
  cursor: pointer;
}

.bar-group rect {
  transition: opacity 0.15s ease;
}

.bar-value {
  fill: #111827;
  font-size: 15px;
  font-weight: 700;
}

.bar-label {
  fill: #374151;
  font-size: 14px;
}

.btn {
  border: 1px solid #d1d5db;
  background: #fff;
  color: #111827;
  border-radius: 8px;
  padding: 0.6rem 1rem;
  font-weight: 600;
  cursor: pointer;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.error {
  padding: 0.85rem 1rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.empty {
  text-align: center;
  color: #6b7280;
  padding: 3rem 1rem;
}
</style>
