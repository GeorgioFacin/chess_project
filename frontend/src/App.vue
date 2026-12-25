
//npm run dev -- --host
<script setup>
import { onMounted, ref } from "vue";

const API_BASE = "http://localhost:8000";

const username = ref("limotaz");
const year = ref(2026);
const month = ref(12);
const timeClassFilter = ref("all");

const games = ref([]);
const counts = ref({});
const total = ref(0);
const syncing = ref(false);
const loading = ref(false);
const statusMessage = ref("");
const errorMessage = ref("");

async function fetchGames() {
  loading.value = true;
  errorMessage.value = "";
  try {
    const params = new URLSearchParams({ time_class: timeClassFilter.value });
    const res = await fetch(`${API_BASE}/api/games?${params}`);
    if (!res.ok) throw new Error(`Failed to load games (${res.status})`);
    const data = await res.json();
    games.value = data.games;
    counts.value = data.counts;
    total.value = data.total;
  } catch (err) {
    errorMessage.value = err.message;
  } finally {
    loading.value = false;
  }
}

async function syncFromChessCom() {
  syncing.value = true;
  errorMessage.value = "";
  statusMessage.value = "";
  try {
    const params = new URLSearchParams({
      username: username.value,
      year: String(year.value),
      month: String(month.value),
    });
    const res = await fetch(`${API_BASE}/api/sync?${params}`, { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Sync failed");
    statusMessage.value = `Fetched ${data.fetched} games, inserted ${data.inserted} new rows into SQLite.`;
    await fetchGames();
  } catch (err) {
    errorMessage.value = err.message;
  } finally {
    syncing.value = false;
  }
}

onMounted(fetchGames);
</script>

<template>
  <main class="page">
    <header class="header">
      <h1>Chess.com SQLite Viewer</h1>
      <p>Sync monthly archives into <code>chess_games.db</code> and inspect stored games.</p>
    </header>

    <form class="controls" @submit.prevent="syncFromChessCom">
      <label>
        Player
        <input v-model="username" type="text" required />
      </label>
      <label>
        Year
        <input v-model.number="year" type="number" min="2007" max="2030" required />
      </label>
      <label>
        Month
        <input v-model.number="month" type="number" min="1" max="12" required />
      </label>
      <button type="submit" :disabled="syncing">
        {{ syncing ? "Syncing..." : "Sync to SQLite" }}
      </button>
    </form>

    <p v-if="statusMessage" class="status ok">{{ statusMessage }}</p>
    <p v-if="errorMessage" class="status err">{{ errorMessage }}</p>

    <section class="summary">
      <button
        type="button"
        :class="{ active: timeClassFilter === 'all' }"
        @click="timeClassFilter = 'all'; fetchGames()"
      >
        All ({{ total }})
      </button>
      <button
        v-for="(cnt, cls) in counts"
        :key="cls"
        type="button"
        :class="{ active: timeClassFilter === cls }"
        @click="timeClassFilter = cls; fetchGames()"
      >
        {{ cls }} ({{ cnt }})
      </button>
    </section>

    <section class="table-wrap">
      <p v-if="loading">Loading stored games...</p>
      <table v-else>
        <thead>
          <tr>
            <th>UUID</th>
            <th>End Time (UTC)</th>
            <th>Time Class</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="game in games" :key="game.uuid">
            <td class="mono">{{ game.uuid }}</td>
            <td>{{ game.date_utc }}</td>
            <td><span class="badge">{{ game.time_class }}</span></td>
          </tr>
          <tr v-if="games.length === 0">
            <td colspan="3" class="empty">No games in SQLite for this filter.</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>

<style scoped>
.page {
  max-width: 900px;
  margin: 2rem auto;
  padding: 0 1rem;
  font-family: system-ui, -apple-system, sans-serif;
}
.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: end;
  margin-bottom: 1rem;
}
label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.875rem;
}
input, button {
  padding: 0.5rem 0.75rem;
  border-radius: 6px;
  border: 1px solid #cbd5e1;
}
button {
  background: #0f172a;
  color: #fff;
  cursor: pointer;
}
button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.summary {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.summary button {
  background: #f1f5f9;
  color: #0f172a;
}
.summary button.active {
  background: #2563eb;
  color: #fff;
}
.status {
  padding: 0.6rem 0.8rem;
  border-radius: 6px;
  margin-bottom: 1rem;
}
.status.ok { background: #dcfce7; color: #166534; }
.status.err { background: #fee2e2; color: #991b1b; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
th, td {
  text-align: left;
  padding: 0.6rem;
  border-bottom: 1px solid #e2e8f0;
}
.mono { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.85rem; }
.badge {
  background: #e2e8f0;
  padding: 0.2rem 0.5rem;
  border-radius: 999px;
  font-size: 0.8rem;
}
.empty { text-align: center; color: #64748b; }
</style>
