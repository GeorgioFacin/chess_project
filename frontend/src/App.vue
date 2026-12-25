<script setup>
import { computed, onMounted, ref, watch } from "vue";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

const username = ref("limotaz");
const activeUsername = ref("limotaz");
const year = ref(2026);
const month = ref(12);

const selectedTimeClass = ref("all");
const chartMode = ref("day"); // "day" | "weekday"
const games = ref([]);
const total = ref(0);
const counts = ref({});
const loading = ref(false);
const syncing = ref(false);
const error = ref("");
const statusMessage = ref("");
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
  const datePart = dateUtcStr.slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(datePart)) return null;
  const d = new Date(`${datePart}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? null : d;
}

function getWeekdayIndex(dateUtcStr) {
  const d = parseUtcDate(dateUtcStr);
  if (!d) return null;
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
  }));

  for (const game of games.value) {
    const idx = getWeekdayIndex(game.date_utc);
    if (idx !== null) {
      buckets[idx].value += 1;
    }
  }

  return buckets;
});

const activeBars = computed(() =>
  chartMode.value === "weekday" ? weekdayBars.value : dayBars.value
);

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

  const slotWidth = chartMode.value === "weekday" ? 155 : 108;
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

function formatTimeClass(value) {
  if (!value) return "Unbekannt";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

async function fetchGames(shouldSync = false) {
  const cleanedUser = username.value.trim().toLowerCase();
  if (!cleanedUser) {
    error.value = "Bitte einen gültigen Chess.com-Benutzernamen eingeben.";
    return;
  }

  loading.value = true;
  if (shouldSync) syncing.value = true;
  error.value = "";
  statusMessage.value = "";

  try {
    const params = new URLSearchParams({
      username: cleanedUser,
    });

    if (selectedTimeClass.value && selectedTimeClass.value !== "all") {
      params.set("time_class", selectedTimeClass.value);
    }

    if (shouldSync) {
      params.set("sync", "true");
      params.set("year", String(year.value));
      params.set("month", String(month.value));
    }

    const url = `${API_BASE}/api/games?${params.toString()}`;
    const res = await fetch(url);

    if (!res.ok) {
      let detail = `${res.status}: ${res.statusText}`;
      try {
        const errBody = await res.json();
        if (errBody?.detail) detail = errBody.detail;
      } catch {
        // Fallback auf HTTP-Status
      }
      throw new Error(detail);
    }

    const data = await res.json();
    activeUsername.value = data.username ?? cleanedUser;
    total.value = data.total ?? 0;
    counts.value = data.counts ?? {};
    games.value = Array.isArray(data.games) ? data.games : [];

    if (shouldSync) {
      statusMessage.value = `Synchronisiert für "${activeUsername.value}" (${year.value}-${String(month.value).padStart(2, "0")}).`;
    }
  } catch (err) {
    error.value =
      err instanceof Error ? err.message : "Fehler beim Laden der Partien.";
  } finally {
    loading.value = false;
    syncing.value = false;
  }
}

function handleUserSubmit() {
  selectedTimeClass.value = "all";
  fetchGames(true);
}

watch(selectedTimeClass, () => {
  fetchGames(false);
});

onMounted(() => {
  fetchGames(false);
});
</script>

<template>
  <main class="page">
    <header class="header">
      <div>
        <h1>Chess.com Partien</h1>
        <p class="subtitle">
          Lokales SQLite-Archiv über FastAPI ({{ activeUsername }})
        </p>
      </div>
      <button class="btn" :disabled="loading" @click="fetchGames(false)">
        {{ loading && !syncing ? "Lade..." : "Neu laden" }}
      </button>
    </header>

    <!-- Benutzer- & Zeitraum-Abfrage -->
    <form class="query-bar" @submit.prevent="handleUserSubmit">
      <label class="field field--user">
        <span>Benutzername</span>
        <input
          v-model="username"
          type="text"
          placeholder="z. B. limotaz"
          required
        />
      </label>

      <label class="field field--num">
        <span>Jahr</span>
        <input
          v-model.number="year"
          type="number"
          min="2007"
          max="2100"
          required
        />
      </label>

      <label class="field field--num">
        <span>Monat</span>
        <input
          v-model.number="month"
          type="number"
          min="1"
          max="12"
          required
        />
      </label>

      <button class="btn btn--primary" type="submit" :disabled="loading">
        {{ syncing ? "Synchronisiere..." : "Laden & Sync" }}
      </button>
    </form>

    <p v-if="statusMessage" class="status">{{ statusMessage }}</p>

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
              chartMode === "weekday"
                ? "Verteilung der aktuell geladenen Partien nach Wochentag (Mo–So, UTC)."
                : "Verteilung der aktuell geladenen Partien pro Tag inkl. Wochentag (UTC)."
            }}
          </p>
        </div>
        <div class="segmented" role="group" aria-label="Diagrammansicht">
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
        Keine Daten für "{{ activeUsername }}" vorhanden. Klicke auf „Laden & Sync“, um Partien von Chess.com zu laden.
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
            <text
              :x="chartLayout.leftPad - 12"
              :y="chartLayout.topPad + 5"
              text-anchor="end"
            >
              {{ maxBarValue }}
            </text>
            <text
              :x="chartLayout.leftPad - 12"
              :y="chartLayout.topPad + chartLayout.plotHeight * 0.5 + 5"
              text-anchor="end"
            >
              {{ Math.round(maxBarValue / 2) }}
            </text>
            <text
              :x="chartLayout.leftPad - 12"
              :y="chartLayout.baselineY + 5"
              text-anchor="end"
            >
              0
            </text>
          </g>

          <!-- Balken -->
          <g
            v-for="(bar, idx) in activeBars"
            :key="bar.key"
            class="bar-group"
            @mouseenter="hoveredBar = bar"
            @mouseleave="hoveredBar = null"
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

.query-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.75rem;
  margin-bottom: 1rem;
  padding: 1rem;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  background: #f9fafb;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  font-size: 0.85rem;
  color: #374151;
}

.field--user {
  flex: 1 1 220px;
}

.field--num {
  width: 110px;
}

.field input {
  padding: 0.55rem 0.75rem;
  border: 1px solid #d1d5db;
  border-radius: 8px;
  font-size: 0.95rem;
  background: #fff;
  color: #111827;
}

.status {
  margin: 0 0 1rem;
  padding: 0.65rem 0.9rem;
  border-radius: 8px;
  background: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
  font-size: 0.9rem;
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

.btn--primary {
  background: #111827;
  border-color: #111827;
  color: #fff;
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
