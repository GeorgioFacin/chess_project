<script setup>
import { computed, onMounted, ref, watch } from "vue";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

const selectedTimeClass = ref("all");
const chartMode = ref("mode"); // "mode" | "day"
const games = ref([]);
const total = ref(0);
const counts = ref({});
const loading = ref(false);
const error = ref("");
const copiedUuid = ref("");
const hoveredBar = ref(null);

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
    .map(([day, value]) => ({
      key: day,
      label: day.slice(5), // MM-DD
      fullLabel: `${day} (UTC)`,
      value,
      color: "#2563eb",
      filterValue: null,
    }));
});

const activeBars = computed(() =>
  chartMode.value === "mode" ? modeBars.value : dayBars.value
);

const maxBarValue = computed(() => {
  const max = Math.max(0, ...activeBars.value.map((b) => b.value));
  return max === 0 ? 1 : max;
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

async function copyUuid(uuid) {
  try {
    await navigator.clipboard.writeText(uuid);
    copiedUuid.value = uuid;
    setTimeout(() => {
      if (copiedUuid.value === uuid) copiedUuid.value = "";
    }, 1500);
  } catch {
    // Ignorieren, falls Clipboard nicht verfügbar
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
        <p class="subtitle">Lokales SQLite-Archiv über FastAPI (`limotaz`)</p>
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

    <!-- Balkendiagramm -->
    <section class="card chart-card">
      <div class="chart-header">
        <div>
          <h2>Balkendiagramm</h2>
          <p class="chart-hint">
            {{
              chartMode === "mode"
                ? "Klick auf einen Balken filtert nach Modus."
                : "Verteilung der aktuell geladenen Partien pro Tag (UTC)."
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
        <div v-if="hoveredBar" class="tooltip">
          <strong>{{ hoveredBar.fullLabel || hoveredBar.label }}</strong>:
          {{ hoveredBar.value }} {{ hoveredBar.value === 1 ? "Partie" : "Partien" }}
        </div>

        <svg
          class="bar-chart"
          :viewBox="`0 0 ${Math.max(480, activeBars.length * 90)} 240`"
          role="img"
          aria-label="Balkendiagramm der Schachpartien"
        >
          <!-- Horizontale Rasterlinien -->
          <g class="grid">
            <line x1="48" y1="24" x2="100%" y2="24" />
            <line x1="48" y1="106" x2="100%" y2="106" />
            <line x1="48" y1="188" x2="100%" y2="188" />
            <text x="40" y="28" text-anchor="end">{{ maxBarValue }}</text>
            <text x="40" y="110" text-anchor="end">{{ Math.round(maxBarValue / 2) }}</text>
            <text x="40" y="192" text-anchor="end">0</text>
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
              :x="68 + idx * 88"
              :y="188 - (bar.value / maxBarValue) * 164"
              width="52"
              :height="Math.max(2, (bar.value / maxBarValue) * 164)"
              rx="6"
              :fill="bar.color"
              :opacity="
                selectedTimeClass === 'all' ||
                !bar.filterValue ||
                selectedTimeClass === bar.filterValue
                  ? 1
                  : 0.35
              "
            />
            <text
              :x="94 + idx * 88"
              :y="182 - (bar.value / maxBarValue) * 164"
              text-anchor="middle"
              class="bar-value"
            >
              {{ bar.value }}
            </text>
            <text
              :x="94 + idx * 88"
              y="214"
              text-anchor="middle"
              class="bar-label"
            >
              {{ bar.label }}
            </text>
          </g>
        </svg>
      </div>
    </section>

    <!-- Tabelle -->
    <section class="card">
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Datum (UTC)</th>
              <th>Modus</th>
              <th>UUID</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading && games.length === 0">
              <td colspan="3" class="empty">Partien werden geladen…</td>
            </tr>
            <tr v-else-if="games.length === 0">
              <td colspan="3" class="empty">Keine Partien für diesen Filter gefunden.</td>
            </tr>
            <tr v-for="game in games" :key="game.uuid">
              <td class="nowrap">{{ game.date_utc }}</td>
              <td>
                <span class="pill" :class="`pill--${game.time_class}`">
                  {{ formatTimeClass(game.time_class) }}
                </span>
              </td>
              <td class="uuid-cell">
                <code>{{ game.uuid }}</code>
                <button class="btn-small" @click="copyUuid(game.uuid)">
                  {{ copiedUuid === game.uuid ? "Kopiert" : "Kopieren" }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </main>
</template>

<style scoped>
.page {
  max-width: 960px;
  margin: 2rem auto;
  padding: 0 1rem;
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
  font-size: 1.6rem;
}

h2 {
  margin: 0;
  font-size: 1.1rem;
}

.subtitle,
.chart-hint {
  margin: 0.25rem 0 0;
  color: #6b7280;
  font-size: 0.9rem;
}

.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

.chip {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.45rem 0.8rem;
  border: 1px solid #d1d5db;
  border-radius: 999px;
  background: #fff;
  cursor: pointer;
  font-size: 0.9rem;
}

.chip.active {
  border-color: #111827;
  background: #111827;
  color: #fff;
}

.badge {
  font-size: 0.78rem;
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  background: rgba(107, 114, 128, 0.16);
}

.chip.active .badge {
  background: rgba(255, 255, 255, 0.22);
}

.card {
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  overflow: hidden;
  background: #fff;
  margin-bottom: 1rem;
}

.chart-card {
  padding: 1rem 1.25rem;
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
  padding: 0.4rem 0.75rem;
  font-size: 0.85rem;
  cursor: pointer;
}

.seg-btn.active {
  background: #111827;
  color: #fff;
}

.chart-wrap {
  position: relative;
  overflow-x: auto;
}

.tooltip {
  display: inline-block;
  margin-bottom: 0.5rem;
  padding: 0.3rem 0.65rem;
  border-radius: 6px;
  background: #111827;
  color: #fff;
  font-size: 0.82rem;
}

.bar-chart {
  width: 100%;
  min-width: 420px;
  height: 240px;
  display: block;
}

.grid line {
  stroke: #e5e7eb;
  stroke-dasharray: 4 4;
}

.grid text {
  fill: #6b7280;
  font-size: 12px;
}

.bar-group.clickable {
  cursor: pointer;
}

.bar-group rect {
  transition: opacity 0.15s ease, transform 0.15s ease;
}

.bar-value {
  fill: #111827;
  font-size: 12px;
  font-weight: 700;
}

.bar-label {
  fill: #374151;
  font-size: 12px;
}

.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  text-align: left;
  padding: 0.75rem 1rem;
  border-bottom: 1px solid #f3f4f6;
}

th {
  background: #f9fafb;
  font-size: 0.82rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #4b5563;
}

.nowrap {
  white-space: nowrap;
}

.pill {
  display: inline-block;
  padding: 0.2rem 0.55rem;
  border-radius: 6px;
  font-size: 0.82rem;
  font-weight: 600;
  background: #e5e7eb;
  color: #1f2937;
}

.pill--bullet {
  background: #fee2e2;
  color: #991b1b;
}

.pill--blitz {
  background: #fef3c7;
  color: #92400e;
}

.pill--rapid {
  background: #dcfce7;
  color: #166534;
}

.pill--daily {
  background: #dbeafe;
  color: #1e40af;
}

.uuid-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

code {
  font-size: 0.83rem;
  word-break: break-all;
}

.btn,
.btn-small {
  border: 1px solid #d1d5db;
  background: #fff;
  color: #111827;
  border-radius: 8px;
  cursor: pointer;
}

.btn {
  padding: 0.55rem 0.95rem;
  font-weight: 600;
}

.btn-small {
  padding: 0.25rem 0.55rem;
  font-size: 0.78rem;
  flex-shrink: 0;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.error {
  padding: 0.75rem 1rem;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.empty {
  text-align: center;
  color: #6b7280;
  padding: 2rem 1rem;
}
</style>
