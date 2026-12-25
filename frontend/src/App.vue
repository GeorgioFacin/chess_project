<script setup>
import { computed, onMounted, ref, watch } from "vue";

const API_BASE = "http://localhost:8000";

const selectedTimeClass = ref("all");
const games = ref([]);
const total = ref(0);
const counts = ref({});
const loading = ref(false);
const error = ref("");
const copiedUuid = ref("");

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
    // Fallback ignorieren, falls Clipboard-Rechte fehlen
  }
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
:root {
  color-scheme: light;
}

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

.subtitle {
  margin: 0.25rem 0 0;
  color: #6b7280;
  font-size: 0.92rem;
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
