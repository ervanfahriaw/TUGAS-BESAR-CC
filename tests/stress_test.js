// Stress test lewat Nginx.
//   docker compose run --rm -e LABEL=2replika_run1 k6 run /scripts/stress_test.js
//   MODE=demo  -> versi pendek (40 detik) untuk video
import http from "k6/http";
import { check, sleep } from "k6";
import exec from "k6/execution";

const BASE = __ENV.BASE_URL || "http://nginx";
const DEMO = __ENV.MODE === "demo";
const LABEL = __ENV.LABEL || "";
const PUNCAK = Number(__ENV.VUS || 100);
const JEDA = Number(__ENV.JEDA || 0.1);

// semua data uji memakai NIM berawalan ini, supaya gampang dibersihkan
const AWALAN = "88";
const DATA_AWAL = 30;
const JSON_HEADER = { headers: { "Content-Type": "application/json" } };

// naik bertahap ke 20%, 50%, lalu 100% dari puncak, ditahan, lalu turun
const tahap = DEMO ? ["5s", "5s", "5s", "20s", "5s"] : ["20s", "20s", "20s", "50s", "10s"];

export const options = {
  stages: [
    { duration: tahap[0], target: Math.round(PUNCAK * 0.2) },
    { duration: tahap[1], target: Math.round(PUNCAK * 0.5) },
    { duration: tahap[2], target: PUNCAK },
    { duration: tahap[3], target: PUNCAK },
    { duration: tahap[4], target: 0 },
  ],
  thresholds: {
    http_req_duration: ["p(95)<300"],
    http_req_failed: ["rate<0.01"],
  },
};

function calon(nim, divisi) {
  return JSON.stringify({
    nama: "Data Uji Beban",
    nim: nim,
    division_id: divisi,
    portfolio_url: "https://contoh.com/uji-beban",
  });
}

function bersihkan() {
  const respons = http.get(`${BASE}/candidates?q=${AWALAN}`);
  if (respons.status !== 200) return;
  for (const c of respons.json("data")) {
    if (c.nim.startsWith(AWALAN)) http.del(`${BASE}/candidates/${c.id}`);
  }
}

export function setup() {
  bersihkan();
  // isi daftar dulu supaya yang dibaca bukan tabel kosong, sama di semua skenario
  for (let i = 0; i < DATA_AWAL; i++) {
    const nim = `${AWALAN}00${String(i).padStart(10, "0")}`;
    const respons = http.post(`${BASE}/register`, calon(nim, (i % 5) + 1), JSON_HEADER);
    if (respons.status !== 201) exec.test.abort(`gagal menyiapkan data: ${respons.status}`);
  }
}

export default function () {
  if (Math.random() < 0.05) {
    // 5% menulis: daftar lalu langsung hapus, jumlah data tetap
    const nim = `${AWALAN}${String(exec.vu.idInTest).padStart(4, "0")}${String(exec.vu.iterationInInstance).padStart(8, "0")}`;
    const daftar = http.post(`${BASE}/register`, calon(nim, 1), JSON_HEADER);
    if (check(daftar, { "daftar 201": (r) => r.status === 201 })) {
      const hapus = http.del(`${BASE}/candidates/${daftar.json("data.id")}`, null, {
        tags: { name: "DELETE /candidates/{id}" },
      });
      check(hapus, { "hapus 200": (r) => r.status === 200 });
    }
  } else {
    // 95% membaca
    const path = Math.random() < 0.7 ? "/candidates" : "/divisions";
    const respons = http.get(`${BASE}${path}`);
    check(respons, {
      "baca 200": (r) => r.status === 200,
      "ada X-Handled-By": (r) => Boolean(r.headers["X-Handled-By"]),
    });
  }
  sleep(JEDA);
}

export function teardown() {
  bersihkan();
}

export function handleSummary(data) {
  const m = data.metrics;
  const ambang = (metrik) => (Object.values(m[metrik].thresholds).every((t) => t.ok) ? "LOLOS" : "GAGAL");
  const hasil = {
    label: LABEL,
    vus: PUNCAK,
    jeda_detik: JEDA,
    mode: DEMO ? "demo" : "penuh",
    durasi_detik: Math.round(data.state.testRunDurationMs / 1000),
    total_request: m.http_reqs.values.count,
    rps: m.http_reqs.values.rate,
    latency_avg_ms: m.http_req_duration.values.avg,
    latency_med_ms: m.http_req_duration.values.med,
    latency_p95_ms: m.http_req_duration.values["p(95)"],
    latency_max_ms: m.http_req_duration.values.max,
    error_rate: m.http_req_failed.values.rate,
  };

  const teks = [
    "",
    `Hasil uji beban ${LABEL}`,
    `  VU puncak        : ${PUNCAK}`,
    `  Total request    : ${hasil.total_request}`,
    `  Throughput (RPS) : ${hasil.rps.toFixed(1)}`,
    `  Latency rata-rata: ${hasil.latency_avg_ms.toFixed(1)} ms`,
    `  Latency p(95)    : ${hasil.latency_p95_ms.toFixed(1)} ms   target < 300 ms  -> ${ambang("http_req_duration")}`,
    `  Error rate       : ${(hasil.error_rate * 100).toFixed(2)} %      target < 1 %     -> ${ambang("http_req_failed")}`,
    "",
    "",
  ].join("\n");

  const keluaran = { stdout: teks };
  if (LABEL) keluaran[`/scripts/hasil/${LABEL}.json`] = JSON.stringify(hasil, null, 2);
  return keluaran;
}
