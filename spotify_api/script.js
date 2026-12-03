const $ = (id) => document.getElementById(id);
const TYPES = ["Studio Album","Mini Album","Single","Remix","Repackage","Mixtape","Soundtrack","Promo Single","Unknown"];
const SLOW_MAX = 100, MEDIUM_MAX = 130; // keep in sync with predictor.py
const api = () => $("apiUrl").value.trim().replace(/\/+$/, "");

// Album type chips
$("types").innerHTML = TYPES.map((t, i) =>
  `<label><input type="radio" name="type" value="${t}" ${i === 1 ? "checked" : ""}><span>${t}</span></label>`).join("");

// Live labels for sliders
function syncLabels() {
  const bpm = +$("bpm").value;
  $("bpmOut").textContent = `${bpm} bpm`;
  $("tempoTag").textContent = bpm < SLOW_MAX ? "Slow" : bpm < MEDIUM_MAX ? "Medium" : "Fast";
  $("playOut").textContent = `${$("played").value}%`;
}
$("bpm").addEventListener("input", syncLabels);
$("played").addEventListener("input", syncLabels);
syncLabels();

// API status + album list
async function connect() {
  const dot = $("dot"), label = $("apiState");
  try {
    const [h, a] = await Promise.all([
      fetch(api() + "/health").then(r => {
        if (!r.ok) throw new Error(`Health check failed (${r.status})`);
        return r.json();
      }),
      fetch(api() + "/albums").then(r => {
        if (!r.ok) throw new Error(`Album list failed (${r.status})`);
        return r.json();
      }),
    ]);
    $("albums").replaceChildren(...a.map(name => {
      const option = document.createElement("option");
      option.value = name;
      return option;
    }));
    dot.className = "dot ok"; label.textContent = `Connected · ${h.known_albums} albums`;
  } catch (err) {
    dot.className = "dot bad"; label.textContent = "API offline";
  }
}
$("apiUrl").addEventListener("change", connect);
connect();

$("album").addEventListener("input", () => {
  const known = [...$("albums").options].some(o => o.value === $("album").value);
  $("albumHint").textContent = $("album").value && !known
    ? "New album — the model will use the average across all albums."
    : "Albums the model has seen give the sharpest results.";
});

function countUp(el, to) {
  const start = performance.now(), dur = 900;
  const tick = (now) => {
    const p = Math.min((now - start) / dur, 1), e = 1 - Math.pow(1 - p, 3);
    el.textContent = (to * e).toFixed(1);
    if (p < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function showError(msg) {
  $("empty").hidden = true; $("result").hidden = true;
  $("error").hidden = false; $("error").textContent = msg;
}

$("form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!$("form").reportValidity()) return;
  const album = $("album").value.trim();
  if (!album) return showError("Enter an album name to continue.");
  const selectedType = document.querySelector("input[name=type]:checked");
  if (!selectedType) return showError("Choose an album type.");

  const body = {
    album_name: album,
    album_type: selectedType.value,
    release_year: +$("year").value,
    bpm: +$("bpm").value,
    avg_percent_song_played: +$("played").value,
    song_length_sec: +$("length").value,
  };

  const btn = $("go"); btn.disabled = true; btn.textContent = "Predicting…";
  try {
    const res = await fetch(api() + "/predict", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      const detail = Array.isArray(err.detail) ? err.detail.map(d => `${d.loc.slice(1).join(".")}: ${d.msg}`).join("; ") : "";
      throw new Error(detail || `The server returned an error (${res.status}).`);
    }
    render(await res.json());
  } catch (err) {
    showError(err instanceof TypeError
      ? `Can't reach the API at ${api()}. Start it with "uvicorn main:app" and check the address above.`
      : err.message);
  } finally {
    btn.disabled = false; btn.textContent = "Predict streams";
  }
});

function render(r) {
  const values = [r.predicted_streams, r.gb_prediction, r.rf_prediction];
  if (values.some(value => !Number.isFinite(value))) {
    showError("The server returned an invalid prediction.");
    return;
  }
  $("error").hidden = true; $("empty").hidden = true; $("result").hidden = false;
  countUp($("bigNum"), r.predicted_streams);
  const max = Math.max(r.predicted_streams, r.gb_prediction, r.rf_prediction) * 1.15;
  [["Blend", r.predicted_streams], ["Gb", r.gb_prediction], ["Rf", r.rf_prediction]].forEach(([k, v]) => {
    $("v" + k).textContent = v.toFixed(1) + " M";
    requestAnimationFrame(() => { $("b" + k).style.width = (v / max * 100) + "%"; });
  });
  $("albumNote").textContent = r.album_known
    ? "Based on this album's past performance."
    : "This album is new to the model, so the average across all albums was used.";
  const diff = Math.abs(r.gb_prediction - r.rf_prediction);
  const relativeDiff = r.predicted_streams > 0 ? diff / r.predicted_streams : 0;
  $("spread").textContent = relativeDiff < 0.15
    ? "Both models agree closely, so this estimate is steady."
    : `The models differ by ${diff.toFixed(1)} M, so treat this as a range rather than a single number.`;
}
