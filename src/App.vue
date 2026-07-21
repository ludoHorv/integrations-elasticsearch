<template>
  <DlThemeProvider :is-dark="isDark">
    <div id="app">
      <div id="mainContent">
        <div class="search-row">
          <div class="search-input">
            <DlInput
              v-model="query"
              placeholder="Search images..."
              :disabled="loading"
              @keyup.enter="runSearch"
            />
          </div>
          <div class="search-mode">
            <DlSelect
              v-model="mode"
              :options="modeOptions"
              :disabled="loading"
              emit-value
            />
          </div>
          <DlButton
            label="Search"
            :disabled="loading || !datasetId"
            @click="runSearch"
          />
        </div>

        <DlAlert
          v-if="errorMessage"
          type="error"
          :text="errorMessage"
          fluid
          class="margin-alert"
        />

        <div v-if="loading" class="state-box">
          <DlSpinner size="50px" />
        </div>
        <div v-else-if="searched && results.length === 0" class="state-box">
          No images found
        </div>
        <div v-else class="results-grid">
          <img
            v-for="item in results"
            :key="item.id"
            loading="lazy"
            :src="item.thumbnail"
          />
        </div>
      </div>
    </div>
  </DlThemeProvider>
</template>

<script setup lang="ts">
import {
  DlThemeProvider,
  DlInput,
  DlSelect,
  DlButton,
  DlAlert,
  DlSpinner,
} from "@dataloop-ai/components";
import { DlEvent, ThemeType } from "@dataloop-ai/jssdk";
import { ref, onMounted, computed, watch } from "vue";

const currentTheme = ref<ThemeType>(ThemeType.LIGHT);
const isDark = computed<boolean>(() => currentTheme.value === ThemeType.DARK);

function getSafeApiBase(): string {
  const origin = window.location.origin;
  try {
    const url = new URL(origin);
    if (!["https:", "http:"].includes(url.protocol)) {
      throw new Error("Invalid protocol");
    }
    return url.origin + "/api";
  } catch {
    return "/api";
  }
}

const API_BASE = getSafeApiBase();

type SearchMode = "match" | "embedding" | "hybrid";

const modeOptions = [
  { label: "Match", value: "match" },
  { label: "Embedding", value: "embedding" },
  { label: "Hybrid (RRF)", value: "hybrid" },
];

const datasetId = ref<string>("");
const query = ref<string>("");
const mode = ref<SearchMode>("match");
const loading = ref<boolean>(false);
const searched = ref<boolean>(false);
const errorMessage = ref<string>("");
const results = ref<any[]>([]);

async function runSearch() {
  if (loading.value || !datasetId.value) return;
  loading.value = true;
  errorMessage.value = "";
  try {
    const response = await fetch(`${API_BASE}/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query: query.value,
        mode: mode.value,
        dataset_id: datasetId.value,
      }),
    });
    if (!response.ok) {
      throw new Error(`Search failed: ${response.status}`);
    }
    const { item_ids } = await response.json();
    results.value = await Promise.all(
      item_ids.map((id: string) => window.dl.items.get(id)),
    );
  } catch (error: unknown) {
    errorMessage.value = error instanceof Error ? error.message : String(error);
    results.value = [];
  } finally {
    loading.value = false;
    searched.value = true;
  }
}

onMounted(() => {
  window.dl.on(DlEvent.READY, async () => {
    const settings = await window.dl.settings.get();
    currentTheme.value = settings.theme;
    const dataset = await window.dl.datasets.get();
    datasetId.value = dataset?.id ?? "";
  });
  window.dl.on(DlEvent.THEME, (theme) => {
    currentTheme.value = theme;
  });
});

watch(currentTheme, (t) => {
  document.body.setAttribute(
    "data-theme",
    t === ThemeType.DARK ? "dark-mode" : "light-mode",
  );
});
</script>

<style>
* {
  box-sizing: border-box;
}

body {
  background-color: var(--dl-color-bg);
  font-weight: 400;
  font-style: normal;
  margin: 0;
}

#mainContent {
  padding: 16px;
  max-width: 1200px;
  margin: 0 auto;
}

h2 {
  color: var(--dl-color-darker);
}

.search-row {
  display: flex;
  gap: 10px;
  align-items: center;
  margin-bottom: 16px;
}

.search-input {
  flex: 1;
  min-width: 0;
}

.search-mode {
  width: 180px;
  flex: none;
}

.search-input > *,
.search-mode > * {
  width: 100%;
}

.margin-alert {
  margin-bottom: 12px;
}

.state-box {
  display: flex;
  justify-content: center;
  padding: 40px 0;
  color: var(--dl-color-medium);
}

.results-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 10px;
}

.results-grid img {
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
  border-radius: 4px;
  background-color: var(--dl-color-fill);
}
</style>
