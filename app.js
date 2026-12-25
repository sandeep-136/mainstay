/* Mainstay: reads api/v1/summary.json and api/v1/packages.json. No dependencies. */

const state = { summary: null, packages: [], view: document.getElementById("view"), loading: document.getElementById("loading") };
const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => Number(v || 0).toLocaleString("en-IN");
const pct = (v) => `${(Number(v) * 100).toFixed(1)}%`;
const big = (v) => {
  const n = Number(v) || 0;
  if (n >= 1e9) return `${(n / 1e9).toFixed(2)}B`;
  if (n >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)}k`;
  return String(n);
};
const day = (iso) => (iso ? iso.slice(0, 10) : "—");
const ago = (days) => {
  if (days == null) return "no release on record";
  if (days < 30) return `${days} day${days === 1 ? "" : "s"} ago`;
  if (days < 365) return `${Math.round(days / 30)} months ago`;
  const years = (days / 365).toFixed(1);
  return `${years} years ago`;
};
const bucketClass = (label) => (label === "over 2 years" ? "stale" : label === "<30 days" || label === "30-90 days" ? "fresh" : "mid");

function lorenzChart(points) {
  const w = 320, h = 220, pad = 26;
  const x = (v) => pad + v * (w - pad - 8);
  const y = (v) => h - pad - v * (h - pad - 10);
  const line = points.map((p) => `${x(p.packages).toFixed(1)},${y(p.downloads).toFixed(1)}`).join(" ");
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="220" role="img" aria-label="Lorenz curve: packages sorted by downloads, from smallest to largest">
    <line x1="${x(0)}" y1="${y(0)}" x2="${x(1)}" y2="${y(1)}" stroke="#c9c2b6" stroke-width="1.5" stroke-dasharray="4 4"/>
    <polyline points="${line}" fill="none" stroke="#1f4e79" stroke-width="2.5" stroke-linejoin="round"/>
    <line x1="${x(0)}" y1="${y(0)}" x2="${x(1)}" y2="${y(0)}" stroke="#14110f" stroke-width="1"/>
    <line x1="${x(0)}" y1="${y(0)}" x2="${x(0)}" y2="${y(1)}" stroke="#14110f" stroke-width="1"/>
    <text x="${x(0.5)}" y="${h - 6}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="9" fill="#6b645c">packages, smallest first</text>
    <text x="8" y="${y(0.5)}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="9" fill="#6b645c" transform="rotate(-90 8 ${y(0.5)})">share of downloads</text>
  </svg>`;
}

function overview() {
  const s = state.summary;
  const buckets = s.recency.buckets;
  const maxShare = Math.max(...buckets.map((b) => b.download_share), 0.01);
  const rows = state.packages.slice(0, 40).map((p) => `<tr class="row" data-name="${esc(p.name)}">
      <td class="num muted">${p.rank}</td>
      <td><span class="pkg">${esc(p.name)}</span></td>
      <td class="num">${big(p.downloads)}</td>
      <td class="num">${ago(p.days_since_release)}</td>
    </tr>`).join("");
  return `<h1>${num(s.packages)} packages, and what rests on them</h1>
    <p class="lede">The most-downloaded Python packages, read from PyPI's own 30-day download counts and each package's registry page. Two questions: how concentrated the ecosystem is, and how much of its weight sits in packages that have not shipped in years.</p>
    <div class="grid">
      <div class="stat"><b>${pct(s.concentration.top100_share)}</b><span>of downloads, top 100</span></div>
      <div class="stat"><b>${pct(s.concentration.dormant_download_share)}</b><span>no release in 2 years</span></div>
      <div class="stat"><b>${s.concentration.gini.toFixed(3)}</b><span>Gini of downloads</span></div>
      <div class="stat"><b>${big(s.downloads_total)}</b><span>downloads, 30 days</span></div>
    </div>
    <p class="stamp">downloads from ${esc((s.source && s.source.downloads_updated) || "")} &middot; registry read ${esc(s.built_at.slice(0, 10))}</p>

    <h2>Where the downloads sit</h2>
    <div class="chart-box">
      <p class="chart-cap">Lorenz curve &middot; packages sorted smallest to largest</p>
      ${lorenzChart(s.lorenz)}
      <p class="chart-cap">the straight dashed line is perfect equality; the further the blue line bows, the more the weight sits at the top</p>
    </div>
    <p>The top 10 packages take ${pct(s.concentration.top10_share)} of these downloads, the top 100 take ${pct(s.concentration.top100_share)} and the top 500 take ${pct(s.concentration.top500_share)}. A Gini of ${s.concentration.gini.toFixed(3)} is high for any distribution: this ecosystem's weight sits in a small head.</p>

    <h2>How recently each one shipped</h2>
    <div class="bars">${buckets.map((b) => `<div class="bar-row">
      <span class="label">${esc(b.label)}</span>
      <span class="track"><i style="width:${Math.max(2, Math.round((b.download_share / maxShare) * 100))}%"></i></span>
      <span class="val">${pct(b.download_share)}</span>
    </div>`).join("")}</div>
    <p class="stamp">share of the ${big(s.downloads_total)} downloads, by how long ago the package last shipped a release. ${num(s.recency.dormant_packages)} packages have not shipped in over ${s.recency.dormant_days} days.</p>

    <h2>The biggest of them</h2>
    <input id="q" type="search" placeholder="Filter by name" autocomplete="off">
    <table>
      <thead><tr><th class="num">#</th><th>package</th><th class="num">downloads</th><th class="num">last release</th></tr></thead>
      <tbody id="rows">${rows}</tbody>
    </table>
    <p class="stamp">Showing the top 40. Filter by name, or open any package.</p>
    <p class="stamp" style="margin-top:18px"><a href="#/method">how these numbers are defined</a></p>`;
}

function packageView(name) {
  const p = state.packages.find((row) => row.name === name);
  if (!p) return `<a class="back" href="#/">&larr; all packages</a><h1>Not found</h1><p class="lede">That package is not in this snapshot.</p>`;
  const s = state.summary;
  const share = p.downloads / s.downloads_total;
  return `<a class="back" href="#/">&larr; all packages</a>
    <h1 class="pkg" style="font-family:var(--mono);font-size:26px">${esc(p.name)}</h1>
    <p class="lede">${esc(p.summary || "No summary published on PyPI.")}</p>
    <div class="grid">
      <div class="stat"><b>${big(p.downloads)}</b><span>downloads, 30 days</span></div>
      <div class="stat"><b>${p.rank}</b><span>rank of ${num(s.packages)}</span></div>
      <div class="stat"><b>${pct(share)}</b><span>of all downloads here</span></div>
      <div class="stat"><b>${p.releases}</b><span>releases on PyPI</span></div>
    </div>
    <p style="margin-top:16px"><span class="pill ${bucketClass(p.bucket)}">${esc(p.bucket)}</span>
      <span class="muted"> &middot; last release ${day(p.last_release)}${p.version ? ` (${esc(p.version)})` : ""}, ${ago(p.days_since_release)}</span></p>
    <p>Declares ${p.requires} ${p.requires === 1 ? "dependency" : "dependencies"} of its own.</p>
    ${p.days_since_release != null && p.days_since_release > s.recency.dormant_days ? `<div class="note">No release in over ${s.recency.dormant_days} days, while still taking ${pct(share)} of the downloads measured here. Dormant is not the same as broken: a package that does one thing well can sit still for years.</div>` : ""}
    <h2>What this does not say</h2>
    <div class="method">
    <p>A download is a download: CI pipelines, mirrors, containers and automated installs all count, so this is not a count of people or projects. A package that has not shipped recently may be finished rather than abandoned, and a package with few downloads may be load-bearing for the handful of projects that use it.</p>
    </div>
    <p class="stamp" style="margin-top:16px"><a href="#/method">how these numbers are defined</a></p>`;
}

function method() {
  const s = state.summary;
  return `<a class="back" href="#/">&larr; all packages</a>
    <h1>What these numbers are</h1>
    <div class="method">
    <p>The list is the ${num(s.packages)} most-downloaded Python packages in the public top-pypi-packages dataset, which is built from PyPI's own download logs. Each package's registry page supplies the rest: last release date, number of releases, and how many dependencies it declares.</p>
    <ul>
      <li><b>Downloads</b> are a 30-day count of files downloaded from PyPI, not a count of people. Continuous integration, mirrors and automated installs are all in there, and a single busy pipeline can outweigh thousands of developers.</li>
      <li><b>Concentration</b> is the share of those downloads held by the top 10, 100 and 500 packages, with the Gini coefficient over all ${num(s.packages)} and the Herfindahl-Hirschman index beside it. All three say the same thing in different units: how much of the weight sits in the head.</li>
      <li><b>Recency</b> is days since the newest release on PyPI, bucketed. Over ${s.recency.dormant_days} days is called dormant here, and ${num(s.recency.dormant_packages)} packages qualify while still holding ${pct(s.recency.dormant_download_share)} of the downloads measured.</li>
      <li><b>Dormant is not abandoned</b>. A small, finished package can be correct for years. This page measures shipping, not maintenance effort, security or code quality.</li>
      <li><b>Dependencies</b> are what a package declares in its metadata, which is not the same as what actually gets installed: extras, conditional requirements and transitive trees are not counted here.</li>
      <li><b>The list is bounded</b>: ${num(s.packages)} packages out of the hundreds of thousands on PyPI, chosen by download count. The long tail is invisible by construction, and so is anything installed from a git URL or an internal mirror.</li>
    </ul>
    <p>Sources: the top-pypi-packages 30-day dataset (updated ${esc((s.source && s.source.downloads_updated) || "unknown")}) and pypi.org/pypi/&lt;package&gt;/json, read ${esc(s.built_at.slice(0, 10))}.</p>
    </div>`;
}

function paint() {
  const hash = location.hash.replace(/^#/, "") || "/";
  if (hash === "/method") {
    document.title = "What these numbers are · Mainstay";
    view.innerHTML = method();
  } else if (hash.startsWith("/p/")) {
    const name = decodeURIComponent(hash.slice(3));
    document.title = `${name} · Mainstay`;
    view.innerHTML = packageView(name);
  } else {
    document.title = "Mainstay · the Python packages everything rests on";
    view.innerHTML = overview();
    wire();
  }
  window.scrollTo(0, 0);
}

function wire() {
  document.querySelectorAll("tr.row").forEach((row) => {
    row.addEventListener("click", () => { location.hash = `#/p/${encodeURIComponent(row.dataset.name)}`; });
  });
  const input = document.getElementById("q");
  if (!input) return;
  input.addEventListener("input", () => {
    const term = input.value.trim().toLowerCase();
    const matches = term ? state.packages.filter((p) => p.name.toLowerCase().includes(term)).slice(0, 40) : state.packages.slice(0, 40);
    document.getElementById("rows").innerHTML = matches.length
      ? matches.map((p) => `<tr class="row" data-name="${esc(p.name)}">
          <td class="num muted">${p.rank}</td><td><span class="pkg">${esc(p.name)}</span></td>
          <td class="num">${big(p.downloads)}</td><td class="num">${ago(p.days_since_release)}</td></tr>`).join("")
      : `<tr><td colspan="4" class="muted">Nothing matches “${esc(term)}”.</td></tr>`;
    document.querySelectorAll("tr.row").forEach((row) => {
      row.addEventListener("click", () => { location.hash = `#/p/${encodeURIComponent(row.dataset.name)}`; });
    });
  });
}

async function boot() {
  try {
    const [summary, packages] = await Promise.all([
      fetch("api/v1/summary.json").then((r) => r.json()),
      fetch("api/v1/packages.json").then((r) => r.json()),
    ]);
    state.summary = summary;
    state.packages = packages;
  } catch (error) {
    loading.textContent = `Could not read the snapshot (${error.message}).`;
    return;
  }
  loading.hidden = true;
  view.hidden = false;
  window.addEventListener("hashchange", paint);
  paint();
}

boot();
