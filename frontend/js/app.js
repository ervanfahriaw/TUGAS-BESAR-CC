"use strict";

const $ = (pilihan) => document.querySelector(pilihan);
const semua = (pilihan) => document.querySelectorAll(pilihan);

const formDaftar = $("#form-daftar");
const formNilai = $("#form-nilai");
const dialogNilai = $("#dialog-nilai");
const dialogHapus = $("#dialog-hapus");

// data yang sedang dikerjakan
let idDiubah = null;
let calonDinilai = null;
let calonDihapus = null;
let statusDipilih = "";
let urutanMuat = 0;

/* ---------- komunikasi dengan API ---------- */

const hitunganKontainer = new Map();

function catatKontainer(id) {
  if (!id) return;
  hitunganKontainer.set(id, (hitunganKontainer.get(id) || 0) + 1);
  $("#pelayan-terakhir").textContent = id;
  tampilkanHitungan();
}

function tampilkanHitungan() {
  const daftar = [...hitunganKontainer].sort().map(([id, jumlah]) => {
    const item = buat("li");
    item.append(buat("code", id), ` ${jumlah}x`);
    return item;
  });
  $("#pelayan-hitung").replaceChildren(...daftar);
}

async function api(path, metode = "GET", isi) {
  const pilihan = { method: metode, cache: "no-store" };
  if (isi) {
    pilihan.headers = { "Content-Type": "application/json" };
    pilihan.body = JSON.stringify(isi);
  }

  let respons;
  try {
    respons = await fetch(path, pilihan);
  } catch {
    return { ok: false, data: { error: "Server tidak bisa dihubungi. Cek koneksinya, ya." } };
  }

  catatKontainer(respons.headers.get("X-Handled-By"));
  // kalau Nginx tidak menemukan backend, balasannya halaman HTML, bukan JSON
  const data = await respons.json().catch(() => ({
    error: `Server lagi tidak siap (kode ${respons.status}). Coba lagi sebentar.`,
  }));
  return { ok: respons.ok, data };
}

/* ---------- alat bantu tampilan ---------- */

// Semua teks dari pengguna masuk lewat textContent, jadi tidak dibaca sebagai HTML
function buat(tag, teks, kelas) {
  const el = document.createElement(tag);
  if (teks !== undefined) el.textContent = teks;
  if (kelas) el.className = kelas;
  return el;
}

function sel(...isi) {
  const td = buat("td");
  td.append(...isi);
  return td;
}

function lencanaStatus(status) {
  return buat("span", status, `status status-${status.toLowerCase().replace(" ", "-")}`);
}

let pewaktuKabar;

function kabari(pesan, gagal = false) {
  const kabar = $("#kabar");
  kabar.textContent = pesan;
  kabar.classList.toggle("gagal", gagal);
  clearTimeout(pewaktuKabar);
  pewaktuKabar = setTimeout(() => (kabar.textContent = ""), 3500);
}

function tampilkanSalah(form, fields = {}) {
  form.querySelectorAll("[data-salah]").forEach((kotak) => {
    const nama = kotak.dataset.salah;
    kotak.textContent = fields[nama] || "";
    form.querySelector(`#${nama}`)?.setAttribute("aria-invalid", Boolean(fields[nama]));
  });
}

/* ---------- pindah halaman ---------- */

function halamanAktif() {
  const nama = location.hash.slice(1);
  return ["dashboard", "daftar", "calon"].includes(nama) ? nama : "dashboard";
}

function tampilkanHalaman() {
  const nama = halamanAktif();
  semua("[data-halaman]").forEach((el) => (el.hidden = el.dataset.halaman !== nama));
  semua("[data-menu]").forEach((el) => {
    if (el.dataset.menu === nama) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  });
  tutupLaci();
  tandaiDivisi();
  window.scrollTo(0, 0);
}

function tutupLaci() {
  document.body.classList.remove("menu-terbuka");
  $("#latar-menu").hidden = true;
}

$("#tombol-menu").addEventListener("click", () => {
  if (window.matchMedia("(max-width: 900px)").matches) {
    const terbuka = document.body.classList.toggle("menu-terbuka");
    $("#latar-menu").hidden = !terbuka;
  } else {
    document.body.classList.toggle("tanpa-menu");
  }
});
$("#latar-menu").addEventListener("click", tutupLaci);
window.addEventListener("hashchange", () => {
  tampilkanHalaman();
  muatSemua();
});

/* ---------- menampilkan data ---------- */

function isiPilihan(select, divisi) {
  const terpilih = select.value;
  const kosong = select.options[0];
  select.replaceChildren(kosong, ...divisi.map((d) => new Option(d.nama, d.id)));
  select.value = terpilih;
}

function tandaiDivisi() {
  const terpilih = halamanAktif() === "calon" ? $("#filter-divisi").value : "";
  semua("#menu-divisi button").forEach((tombol) => {
    tombol.setAttribute("aria-pressed", tombol.dataset.id === terpilih);
  });
}

function tampilkanDivisi(divisi) {
  isiPilihan($("#division_id"), divisi);
  isiPilihan($("#filter-divisi"), divisi);

  $("#menu-divisi").replaceChildren(
    ...divisi.map((d) => {
      const tombol = buat("button", d.nama, "menu-item");
      tombol.type = "button";
      tombol.title = d.deskripsi;
      tombol.dataset.id = d.id;
      tombol.dataset.demo = `divisi-${d.id}`;
      tombol.append(buat("span", `${d.jumlah_pendaftar}`, "menu-angka"));
      tombol.addEventListener("click", () => {
        $("#filter-divisi").value = d.id;
        if (halamanAktif() === "calon") {
          tutupLaci();
          muatSemua();
        } else {
          location.hash = "calon";
        }
      });
      return tombol;
    }),
  );
  tandaiDivisi();

  $("#kuota-divisi").replaceChildren(
    ...divisi.map((d) => {
      const kotak = buat("div");
      const batang = buat("progress");
      batang.max = d.kuota;
      batang.value = d.jumlah_lolos;
      kotak.append(
        buat("strong", d.nama),
        buat("span", `${d.jumlah_lolos}/${d.kuota}`),
        batang,
        buat("small", d.deskripsi),
      );
      return kotak;
    }),
  );

  const kuota = divisi.reduce((total, d) => total + d.kuota, 0);
  const sisa = divisi.reduce((total, d) => total + Math.max(d.kuota - d.jumlah_lolos, 0), 0);
  $("#stat-sisa").textContent = sisa;
  $("#stat-kuota").textContent = `Dari total ${kuota} kursi`;
}

function tampilkanRingkasan(calon) {
  const jumlah = (...status) => calon.filter((c) => status.includes(c.status)).length;
  $("#stat-total").textContent = calon.length;
  $("#stat-menunggu").textContent = jumlah("Terdaftar", "Wawancara");
  $("#stat-lolos").textContent = jumlah("Lolos");
  $("#jumlah-menu").textContent = calon.length;

  $("#terbaru").replaceChildren(
    ...calon.slice(0, 5).map((c) => {
      const baris = buat("tr");
      baris.append(
        sel(buat("strong", c.nama), buat("small", c.nim)),
        sel(c.divisi),
        sel(lencanaStatus(c.status)),
      );
      return baris;
    }),
  );
  const pesan = $("#pesan-terbaru");
  pesan.textContent = "Belum ada yang daftar. Jadi yang pertama, yuk.";
  pesan.hidden = calon.length > 0;
}

function barisCalon(calon) {
  const baris = buat("tr");
  baris.dataset.nim = calon.nim;

  const divisi = sel(calon.divisi);
  if (/^https?:\/\//i.test(calon.portfolio_url)) {
    const link = buat("a", "Lihat portofolio", "tautan");
    link.href = calon.portfolio_url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    const wadah = buat("small");
    wadah.append(link);
    divisi.append(wadah);
  }

  const nilai = sel();
  const daftarNilai = [
    ["Portofolio", calon.nilai_portofolio],
    ["Wawancara", calon.nilai_wawancara],
    ["Akhir", calon.nilai_akhir],
  ].filter(([, angka]) => angka !== null);
  if (daftarNilai.length) {
    nilai.append(...daftarNilai.map(([label, angka]) => buat("small", `${label}: ${angka}`)));
  } else {
    nilai.append(buat("small", "Belum dinilai"));
  }

  const status = sel(lencanaStatus(calon.status));
  if (calon.catatan) status.append(buat("small", calon.catatan));

  const aksi = buat("div", undefined, "aksi");
  const tombol = (teks, demo, kelas, saatDiklik) => {
    const t = buat("button", teks, `tombol kecil ${kelas}`);
    t.type = "button";
    t.dataset.demo = demo;
    t.addEventListener("click", saatDiklik);
    aksi.append(t);
  };
  if (calon.status === "Terdaftar") {
    tombol("Nilai portofolio", "nilai", "utama", () => bukaNilai(calon, "portofolio"));
  }
  if (calon.status === "Wawancara") {
    tombol("Nilai wawancara", "nilai", "gelap", () => bukaNilai(calon, "wawancara"));
  }
  tombol("Ubah", "ubah", "garis", () => mulaiUbah(calon));
  tombol("Hapus", "hapus", "garis", () => bukaHapus(calon));

  baris.append(sel(buat("strong", calon.nama), buat("small", calon.nim)), divisi, nilai, status, sel(aksi));
  return baris;
}

function pesanKosong() {
  if ($("#cari").value.trim() || statusDipilih) return "Tidak ada yang cocok dengan pencarian ini.";
  if ($("#filter-divisi").value) return "Belum ada yang daftar di divisi ini.";
  return "Belum ada yang daftar. Jadi yang pertama, yuk.";
}

function tampilkanDaftar(hasil) {
  const pesan = $("#pesan-daftar");
  pesan.classList.toggle("gagal", !hasil.ok);
  const calon = hasil.ok ? hasil.data.data : [];
  pesan.textContent = hasil.ok ? pesanKosong() : hasil.data.error;
  pesan.hidden = calon.length > 0;
  $("#jumlah-tampil").textContent = hasil.ok ? `Menampilkan ${calon.length} data` : "";
  $("#daftar-calon").replaceChildren(...calon.map(barisCalon));
}

async function muatSemua() {
  const urutan = ++urutanMuat;
  const query = new URLSearchParams();
  const saringan = {
    q: $("#cari").value.trim(),
    division: $("#filter-divisi").value,
    status: statusDipilih,
  };
  Object.entries(saringan).forEach(([kunci, nilai]) => nilai && query.set(kunci, nilai));

  const [divisi, seluruh] = await Promise.all([api("/divisions"), api("/candidates")]);
  const tersaring = query.size ? await api(`/candidates?${query}`) : seluruh;
  // jawaban lama diabaikan kalau sudah ada permintaan yang lebih baru
  if (urutan !== urutanMuat) return;

  if (divisi.ok) tampilkanDivisi(divisi.data.data);
  if (seluruh.ok) {
    tampilkanRingkasan(seluruh.data.data);
  } else {
    const pesan = $("#pesan-terbaru");
    pesan.textContent = seluruh.data.error;
    pesan.hidden = false;
  }
  tampilkanDaftar(tersaring);
}

/* ---------- daftar dan ubah data ---------- */

function perbaruiPratinjau() {
  const { nama, nim, division_id: divisi, alasan } = formDaftar.elements;
  const inisial = nama.value.trim().split(/\s+/).slice(0, 2).map((kata) => kata.charAt(0)).join("");
  $("#pratinjau-inisial").textContent = inisial.toUpperCase() || "?";
  $("#pratinjau-nama").textContent = nama.value.trim() || "Nama kamu";
  $("#pratinjau-nim").textContent = nim.value.trim() || "NIM";
  $("#pratinjau-divisi").textContent = divisi.value
    ? divisi.options[divisi.selectedIndex].text
    : "Belum pilih divisi";
  $("#pratinjau-alasan").textContent = alasan.value.trim() || "Belum diisi.";
}

function selesaiUbah() {
  idDiubah = null;
  formDaftar.reset();
  tampilkanSalah(formDaftar);
  perbaruiPratinjau();
  $("#judul-form").textContent = "Daftar jadi panitia";
  $("#tombol-kirim").textContent = "Kirim pendaftaran";
  $("#batal-ubah").textContent = "Kosongkan";
}

function mulaiUbah(calon) {
  selesaiUbah();
  idDiubah = calon.id;
  for (const nama of ["nama", "nim", "division_id", "portfolio_url", "alasan"]) {
    formDaftar.elements[nama].value = calon[nama];
  }
  perbaruiPratinjau();
  $("#judul-form").textContent = "Ubah data pendaftar";
  $("#tombol-kirim").textContent = "Simpan perubahan";
  $("#batal-ubah").textContent = "Batal";
  location.hash = "daftar";
}

formDaftar.addEventListener("input", (event) => {
  // begitu kolomnya diperbaiki, pesan salahnya langsung hilang
  const kotak = formDaftar.querySelector(`[data-salah="${event.target.name}"]`);
  if (kotak) {
    kotak.textContent = "";
    event.target.removeAttribute("aria-invalid");
  }
  perbaruiPratinjau();
});

formDaftar.addEventListener("submit", async (event) => {
  event.preventDefault();
  const isian = Object.fromEntries(new FormData(formDaftar));
  isian.division_id = isian.division_id ? Number(isian.division_id) : null;

  const tombol = $("#tombol-kirim");
  tombol.disabled = true;
  const { ok, data } = idDiubah
    ? await api(`/candidates/${idDiubah}`, "PUT", isian)
    : await api("/register", "POST", isian);
  tombol.disabled = false;

  tampilkanSalah(formDaftar, data.fields);
  if (!ok) {
    kabari(data.error, true);
    return;
  }
  kabari(idDiubah ? "Perubahan sudah disimpan." : `Pendaftaran ${data.data.nama} sudah masuk.`);
  selesaiUbah();
  // pindah ke daftar supaya hasilnya langsung kelihatan
  $("#cari").value = "";
  $("#filter-divisi").value = "";
  pilihStatus("");
  location.hash = "calon";
});

$("#batal-ubah").addEventListener("click", () => {
  const sedangUbah = idDiubah !== null;
  selesaiUbah();
  if (sedangUbah) location.hash = "calon";
});

/* ---------- penilaian ---------- */

function bukaNilai(calon, tahap) {
  calonDinilai = { ...calon, tahap };
  formNilai.reset();
  tampilkanSalah(formNilai);
  $("#judul-nilai").textContent = tahap === "portofolio" ? "Penilaian portofolio" : "Penilaian wawancara";
  $("#info-nilai").textContent =
    tahap === "portofolio"
      ? `${calon.nama}. Minimal 60 supaya lanjut ke wawancara.`
      : `${calon.nama}. Nilai akhir = 40% portofolio + 60% wawancara, minimal 75 untuk lolos.`;
  dialogNilai.showModal();
  $("#nilai").focus();
}

const HASIL_NILAI = {
  Wawancara: "lanjut ke wawancara.",
  Lolos: "dinyatakan lolos.",
  Cadangan: "masuk cadangan karena kuota sudah penuh.",
  "Belum Lolos": "belum lolos kali ini.",
};

formNilai.addEventListener("submit", async (event) => {
  event.preventDefault();
  const angka = $("#nilai").value;
  const { ok, data } = await api(`/candidates/${calonDinilai.id}/score`, "PUT", {
    tahap: calonDinilai.tahap,
    nilai: angka === "" ? null : Number(angka),
    catatan: $("#catatan").value,
  });

  tampilkanSalah(formNilai, data.fields);
  if (!ok) {
    // salah isian: dialog tetap terbuka. Selain itu datanya sudah berubah
    if (data.fields) return;
    kabari(data.error, true);
  } else {
    kabari(`${data.data.nama} ${HASIL_NILAI[data.data.status]}`);
  }
  dialogNilai.close();
  muatSemua();
});

/* ---------- hapus ---------- */

function bukaHapus(calon) {
  calonDihapus = calon;
  $("#info-hapus").textContent = `Hapus pendaftaran ${calon.nama}? Data ini tidak bisa dikembalikan.`;
  dialogHapus.showModal();
}

$("#konfirmasi-hapus").addEventListener("click", async () => {
  const calon = calonDihapus;
  dialogHapus.close();
  const { ok, data } = await api(`/candidates/${calon.id}`, "DELETE");
  kabari(ok ? `Pendaftaran ${calon.nama} sudah dihapus.` : data.error, !ok);
  if (ok && idDiubah === calon.id) selesaiUbah();
  muatSemua();
});

/* ---------- saringan dan panel kontainer ---------- */

function pilihStatus(status) {
  statusDipilih = status;
  semua("#tab-status button").forEach((tombol) => {
    tombol.setAttribute("aria-pressed", tombol.dataset.status === status);
  });
}

semua("#tab-status button").forEach((tombol) => {
  tombol.addEventListener("click", () => {
    pilihStatus(tombol.dataset.status);
    muatSemua();
  });
});

let pewaktuCari;

$("#cari").addEventListener("input", () => {
  clearTimeout(pewaktuCari);
  pewaktuCari = setTimeout(() => {
    // kotak cari ada di menu, jadi hasilnya dibuka di halaman daftar
    if (halamanAktif() === "calon") muatSemua();
    else location.hash = "calon";
  }, 300);
});
$("#filter-divisi").addEventListener("change", () => {
  tandaiDivisi();
  muatSemua();
});
$("#segarkan").addEventListener("click", muatSemua);

$("#cek-10").addEventListener("click", async (event) => {
  const tombol = event.currentTarget;
  tombol.disabled = true;
  // satu per satu dengan jeda, supaya pergantian kontainernya kelihatan
  for (let i = 0; i < 10; i++) {
    await api("/health");
    await new Promise((lanjut) => setTimeout(lanjut, 250));
  }
  tombol.disabled = false;
});

$("#reset-hitungan").addEventListener("click", () => {
  hitunganKontainer.clear();
  $("#pelayan-terakhir").textContent = "belum ada";
  tampilkanHitungan();
});

semua("[data-tutup]").forEach((tombol) => {
  tombol.addEventListener("click", () => tombol.closest("dialog").close());
});

tampilkanHalaman();
muatSemua();
