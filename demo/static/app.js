const ESTADOS = [
  { clave: "recibida", texto: "Recibida", avance: 20 },
  { clave: "asignada", texto: "Área asignada", avance: 40 },
  { clave: "en_respuesta", texto: "En respuesta", avance: 70 },
  { clave: "respondida", texto: "Respondida", avance: 90 },
  { clave: "cerrada", texto: "Cerrada", avance: 100 },
];
const etiquetaEstado = Object.fromEntries(ESTADOS.map((e) => [e.clave, e.texto]));
const siguienteAccion = { recibida: "Asignar área", asignada: "Iniciar respuesta", en_respuesta: "Marcar respondida", respondida: "Cerrar" };
const HORAS = [9, 10, 11, 14, 15, 16];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

let procesos = [];
let resumen = null;
let asesorias = [];
let filtroArea = "Todas";
let seleccionado = null;
let mesVisto = new Date();
let diaSeleccionado = null;

const $ = (id) => document.getElementById(id);

function esc(texto) {
  const d = document.createElement("div");
  d.textContent = texto ?? "";
  return d.innerHTML;
}

function horasTexto(h) {
  if (h < 1) return `${Math.round(h * 60)} min`;
  if (h < 48) return `${h.toFixed(1)} h`;
  return `${Math.round(h / 24)} d`;
}

function toast(texto) {
  const t = $("toast");
  t.textContent = texto;
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), 2400);
}

async function api(ruta, opciones) {
  const res = await fetch(ruta, opciones);
  const datos = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(datos.detail || datos.error || "Error");
  return datos;
}

/* ---------- Navegación ---------- */
function mostrarVista(nombre) {
  document.querySelectorAll(".vista").forEach((v) => v.classList.toggle("activa", v.id === `vista-${nombre}`));
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("activo", b.dataset.vista === nombre));
  if (nombre === "calendario") pintarCalendario();
}
document.querySelectorAll(".nav-item").forEach((b) =>
  b.addEventListener("click", () => {
    mostrarVista(b.dataset.vista);
    cerrarMenu();
  })
);

function cerrarMenu() {
  document.querySelector(".sidebar").classList.remove("abierto");
  $("menuToggle").setAttribute("aria-expanded", "false");
}
$("menuToggle").addEventListener("click", () => {
  const abierto = document.querySelector(".sidebar").classList.toggle("abierto");
  $("menuToggle").setAttribute("aria-expanded", String(abierto));
});

/* ---------- Carga ---------- */
async function cargar() {
  [procesos, resumen, asesorias] = await Promise.all([
    api("/api/procesos"),
    api("/api/resumen"),
    api("/api/asesorias"),
  ]);
  pintarResumen();
  pintarFiltros();
  pintarTabla();
  pintarAsesorias();
  pintarCalendario();
  if (seleccionado) pintarDetalle(seleccionado);
}

/* ---------- Resumen ---------- */
function pintarResumen() {
  const r = resumen;
  const tarjetas = [
    { label: "Consultas activas", valor: r.activos, sub: `${r.total} en total` },
    { label: "Avance promedio", valor: `${r.avance_promedio}%`, sub: "Todos los procesos", clase: "ok" },
    { label: "En alerta", valor: r.en_alerta, sub: `Plazo: ${r.sla_horas} h`, clase: r.en_alerta ? "alerta" : "" },
    { label: "Primera respuesta", valor: r.tiempo_primera_respuesta_h === null ? "—" : horasTexto(r.tiempo_primera_respuesta_h), sub: "Promedio simulado" },
    { label: "Asesorías", valor: asesorias.filter((a) => a.estado !== "cancelada").length, sub: "Agendadas o confirmadas" },
  ];
  $("kpis").innerHTML = tarjetas
    .map((t) => `<div class="kpi ${t.clase || ""}"><div class="label">${esc(t.label)}</div><div class="valor">${esc(String(t.valor))}</div><div class="sub">${esc(t.sub)}</div></div>`)
    .join("");

  const max = Math.max(1, ...Object.values(r.por_area));
  $("barrasArea").innerHTML = Object.entries(r.por_area)
    .filter(([, n]) => n > 0)
    .map(([area, n]) => `
      <div class="barra-area">
        <span>${esc(area)}</span>
        <div class="track"><div class="fill" style="width:${Math.round((n / max) * 100)}%"></div></div>
        <b>${n}</b>
      </div>`)
    .join("");

  const alertas = procesos.filter((p) => p.alerta);
  $("listaAlertas").innerHTML = alertas.length
    ? alertas.map((p) => `<li><b>${esc(p.codigo)}</b> · ${esc(p.motivo)} <button class="btn ghost" data-ir="${esc(p.codigo)}">Ver</button></li>`).join("")
    : `<li class="muted">Sin alertas por ahora.</li>`;
  $("listaAlertas").querySelectorAll("[data-ir]").forEach((b) =>
    b.addEventListener("click", () => {
      seleccionado = b.dataset.ir;
      mostrarVista("consultas");
      pintarDetalle(seleccionado);
    })
  );

  const n = alertas.length;
  $("badgeAlertas").hidden = n === 0;
  $("badgeAlertas").textContent = n;
}

/* ---------- Consultas ---------- */
function pintarFiltros() {
  const opciones = ["Todas", ...resumen.areas, "Sin área"];
  $("filtros").innerHTML = opciones
    .map((a) => {
      const n = a === "Todas" ? procesos.length : procesos.filter((p) => p.area === a).length;
      return `<button class="filtro ${a === filtroArea ? "activo" : ""}" data-area="${esc(a)}">${esc(a)} · ${n}</button>`;
    })
    .join("");
  $("filtros").querySelectorAll(".filtro").forEach((b) =>
    b.addEventListener("click", () => {
      filtroArea = b.dataset.area;
      pintarFiltros();
      pintarTabla();
    })
  );
}

function pintarTabla() {
  const filas = filtroArea === "Todas" ? procesos : procesos.filter((p) => p.area === filtroArea);
  $("contador").textContent = `${filas.length} de ${procesos.length} consultas`;
  $("vacio").hidden = filas.length > 0;
  $("cuerpo").innerHTML = filas
    .map((p) => {
      const estado = p.alerta && !p.motivo.startsWith("Lleva")
        ? `<span class="chip alerta">${esc(p.motivo)}</span>`
        : `<span class="chip ${esc(p.estado)}">${esc(etiquetaEstado[p.estado])}</span>`;
      const vencido = p.alerta && p.motivo.startsWith("Lleva");
      let accion = "";
      if (p.area === "Sin área") accion = `<button class="btn ghost" data-detalle="${esc(p.codigo)}">Asignar área</button>`;
      else if (p.estado !== "cerrada") accion = `<button class="btn ghost" data-avanzar="${esc(p.codigo)}">${esc(siguienteAccion[p.estado])}</button>`;
      return `
        <tr data-codigo="${esc(p.codigo)}">
          <td class="codigo">${esc(p.codigo)}</td>
          <td class="aspirante">${esc(p.aspirante)}<small>${esc(p.programa || "Sin programa")}</small></td>
          <td>${esc(p.area)}</td>
          <td><div class="barra"><div class="track"><div class="fill" style="width:${p.avance}%"></div></div><span>${p.avance}%</span></div></td>
          <td>${estado}</td>
          <td class="tiempo ${vencido ? "vencido" : ""}">${horasTexto(p.horas)}</td>
          <td>${accion}</td>
        </tr>`;
    })
    .join("");
  $("cuerpo").querySelectorAll("tr").forEach((tr) =>
    tr.addEventListener("click", (e) => {
      if (e.target.dataset.avanzar || e.target.dataset.detalle) return;
      seleccionado = tr.dataset.codigo;
      pintarDetalle(seleccionado);
    })
  );
  $("cuerpo").querySelectorAll("[data-avanzar]").forEach((b) =>
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      avanzar(b.dataset.avanzar);
    })
  );
  $("cuerpo").querySelectorAll("[data-detalle]").forEach((b) =>
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      seleccionado = b.dataset.detalle;
      pintarDetalle(seleccionado);
    })
  );
}

function pintarDetalle(codigo) {
  const p = procesos.find((x) => x.codigo === codigo);
  const caja = $("detalle");
  if (!p) {
    caja.hidden = true;
    return;
  }
  const indiceActual = ESTADOS.findIndex((e) => e.clave === p.estado);
  const pasos = ESTADOS.map((e, i) => {
    const clase = i < indiceActual ? "hecho" : i === indiceActual ? "actual" : "";
    return `<div class="paso ${clase}">${esc(e.texto)}<br><small>${e.avance}%</small></div>`;
  }).join("");
  caja.hidden = false;
  caja.innerHTML = `
    <h2>${esc(p.codigo)} · ${esc(p.aspirante)}</h2>
    <p class="muted">${esc(p.canal)} · creado hace ${horasTexto(p.horas)}</p>
    ${p.alerta ? `<p class="alerta-texto">⚠ ${esc(p.motivo)}</p>` : ""}
    <div class="mensaje">${esc(p.mensaje)}</div>
    <p><strong>Área:</strong> ${esc(p.area)} · <strong>Programa:</strong> ${esc(p.programa || "No indicado")}</p>
    <div class="pasos">${pasos}</div>
    ${p.area === "Sin área" ? `
      <div class="acciones">
        <select class="select" id="selectArea">${resumen.areas.map((a) => `<option>${esc(a)}</option>`).join("")}</select>
        <button class="btn" id="asignarArea">Asignar área</button>
      </div>` : ""}
    <div class="acciones">
      ${p.estado === "cerrada" ? `<span class="chip cerrada">Proceso cerrado</span>`
        : p.area === "Sin área" ? "" : `<button class="btn" data-avanzar="${esc(p.codigo)}">${esc(siguienteAccion[p.estado])}</button>`}
      <button class="btn ghost" id="cerrarDetalle">Cerrar</button>
    </div>`;
  caja.querySelector("[data-avanzar]")?.addEventListener("click", () => avanzar(p.codigo));
  caja.querySelector("#asignarArea")?.addEventListener("click", () => asignarArea(p.codigo, $("selectArea").value));
  $("cerrarDetalle").addEventListener("click", () => {
    seleccionado = null;
    caja.hidden = true;
  });
}

async function avanzar(codigo) {
  try {
    const p = await api(`/api/procesos/${encodeURIComponent(codigo)}/avanzar`, { method: "POST" });
    toast(`${codigo} · ${etiquetaEstado[p.estado]}`);
    await cargar();
  } catch (e) {
    toast(e.message);
  }
}

async function asignarArea(codigo, area) {
  try {
    await api(`/api/procesos/${encodeURIComponent(codigo)}/area?area=${encodeURIComponent(area)}`, { method: "POST" });
    toast(`${codigo} · asignado a ${area}`);
    await cargar();
  } catch (e) {
    toast(e.message);
  }
}

/* ---------- Asesorías ---------- */
function pintarAsesorias() {
  $("asesorias").innerHTML = asesorias.length
    ? asesorias.map((a) => `
        <tr>
          <td class="codigo">${esc(a.codigo)}</td>
          <td class="aspirante">${esc(a.aspirante)}<small>${esc(a.canal)}</small></td>
          <td>${esc(a.fecha)}</td>
          <td>${esc(a.hora)}</td>
          <td><span class="chip ${esc(a.estado)}">${esc(a.estado)}</span></td>
          <td><span class="muted">${esc(a.enlace)}</span></td>
        </tr>`).join("")
    : `<tr><td colspan="6" class="vacio">Aún no hay asesorías.</td></tr>`;
}

/* ---------- Calendario ---------- */
function fechaISO(anio, mes, dia) {
  return `${anio}-${String(mes + 1).padStart(2, "0")}-${String(dia).padStart(2, "0")}`;
}

function pintarCalendario() {
  const anio = mesVisto.getFullYear();
  const mes = mesVisto.getMonth();
  $("mesTitulo").textContent = `${MESES[mes]} ${anio}`;
  const primero = new Date(anio, mes, 1);
  const inicio = (primero.getDay() + 6) % 7; // lunes = 0
  const dias = new Date(anio, mes + 1, 0).getDate();
  const hoy = new Date();
  const celdas = [];
  for (let i = 0; i < inicio; i++) celdas.push('<div class="dia vacio-dia"></div>');
  for (let d = 1; d <= dias; d++) {
    const iso = fechaISO(anio, mes, d);
    const fecha = new Date(anio, mes, d);
    const finde = fecha.getDay() === 0 || fecha.getDay() === 6;
    const citas = asesorias.filter((a) => a.fecha === iso && a.estado !== "cancelada");
    const esHoy = fecha.toDateString() === hoy.toDateString();
    const sel = diaSeleccionado === iso ? "seleccionado" : "";
    celdas.push(`
      <button class="dia ${finde ? "finde" : ""} ${esHoy ? "hoy" : ""} ${sel}" data-dia="${iso}" ${finde ? "disabled" : ""}>
        <span>${d}</span>
        <div class="puntos">${citas.slice(0, 3).map((c) => `<i class="pt ${esc(c.estado)}"></i>`).join("")}</div>
      </button>`);
  }
  $("calGrid").innerHTML = celdas.join("");
  $("calGrid").querySelectorAll("[data-dia]").forEach((b) =>
    b.addEventListener("click", () => {
      diaSeleccionado = b.dataset.dia;
      pintarCalendario();
      pintarDia();
    })
  );
  if (diaSeleccionado) pintarDia();
}

async function pintarDia() {
  if (!diaSeleccionado) return;
  const f = new Date(`${diaSeleccionado}T12:00:00`);
  $("diaTitulo").textContent = `${f.getDate()} de ${MESES[f.getMonth()]} de ${f.getFullYear()}`;
  const horarios = await api(`/api/asesorias/horarios?fecha=${diaSeleccionado}`);
  $("horas").innerHTML = horarios
    .map((h) => {
      const hora = `${String(h.hora).padStart(2, "0")}:00`;
      if (h.estado === "libre") {
        return `<div class="hora libre"><span>${hora}</span><span class="chip libre-chip">Libre</span>
          <form class="agendar" data-hora="${hora}"><input name="aspirante" placeholder="Nombre del aspirante" required maxlength="60"><button class="btn" type="submit">Agendar</button></form></div>`;
      }
      const cita = asesorias.find((a) => a.codigo === h.codigo);
      return `<div class="hora ${h.estado}">
        <span>${hora}</span>
        <div><b>${esc(h.aspirante)}</b><small class="muted">${esc(h.codigo)} · ${esc(h.estado)}</small></div>
        <div class="acciones-hora">
          ${h.estado === "agendada" ? `<button class="btn ghost" data-confirmar="${esc(h.codigo)}">Confirmar</button>` : ""}
          <select class="select" data-aplazar-sel="${esc(h.codigo)}">
            <option value="">Aplazar a…</option>
            ${HORAS.filter((x) => x !== h.hora).map((x) => `<option value="${x}">${String(x).padStart(2, "0")}:00</option>`).join("")}
          </select>
          <button class="btn ghost" data-cancelar="${esc(h.codigo)}">Cancelar</button>
        </div>
      </div>`;
    })
    .join("");

  $("horas").querySelectorAll(".agendar").forEach((f) =>
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      const hora = parseInt(f.dataset.hora, 10);
      try {
        const cita = await api("/api/asesorias/agendar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ aspirante: f.aspirante.value.trim(), fecha: `${diaSeleccionado}T${String(hora).padStart(2, "0")}:00` }),
        });
        toast(`${cita.codigo} agendada a las ${cita.hora}`);
        await cargar();
      } catch (err) {
        toast(err.message);
      }
    })
  );
  $("horas").querySelectorAll("[data-confirmar]").forEach((b) =>
    b.addEventListener("click", () => accionAsesoria(b.dataset.confirmar, { accion: "confirmar" }, "Asesoría confirmada"))
  );
  $("horas").querySelectorAll("[data-cancelar]").forEach((b) =>
    b.addEventListener("click", () => accionAsesoria(b.dataset.cancelar, { accion: "cancelar" }, "Asesoría cancelada"))
  );
  $("horas").querySelectorAll("[data-aplazar-sel]").forEach((s) =>
    s.addEventListener("change", () => {
      if (!s.value) return;
      const hora = String(s.value).padStart(2, "0");
      accionAsesoria(s.dataset.aplazarSel, { accion: "aplazar", fecha: `${diaSeleccionado}T${hora}:00` }, "Asesoría aplazada");
    })
  );
}

async function accionAsesoria(codigo, cuerpo, mensaje) {
  try {
    await api(`/api/asesorias/${encodeURIComponent(codigo)}/accion`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo),
    });
    toast(`${mensaje} · ${codigo}`);
    await cargar();
  } catch (e) {
    toast(e.message);
  }
}

$("mesAnt").addEventListener("click", () => {
  mesVisto = new Date(mesVisto.getFullYear(), mesVisto.getMonth() - 1, 1);
  pintarCalendario();
});
$("mesSig").addEventListener("click", () => {
  mesVisto = new Date(mesVisto.getFullYear(), mesVisto.getMonth() + 1, 1);
  pintarCalendario();
});

/* ---------- Asistente (RAG) ---------- */
function burbuja(clase, html) {
  const div = document.createElement("div");
  div.className = `burbuja ${clase}`;
  div.innerHTML = html;
  $("hilo").appendChild(div);
  $("hilo").scrollTop = $("hilo").scrollHeight;
}

$("formPregunta").addEventListener("submit", async (e) => {
  e.preventDefault();
  const pregunta = $("pregunta").value.trim();
  if (!pregunta) return;
  burbuja("usuario", esc(pregunta));
  $("pregunta").value = "";
  burbuja("bot pensando", "Buscando en el sitio…");
  try {
    const r = await api("/api/preguntar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pregunta }),
    });
    document.querySelector(".bot.pensando")?.remove();
    const etiqueta = { gemini: "Respuesta redactada con IA", extractivo: "Fragmento del sitio", sin_informacion: "Sin información publicada" }[r.modo];
    const origen = r.origen === "demo" ? " · dato ficticio (demo)" : r.origen === "real" ? " · publicado en infortecr.edu.co" : "";
    const fuentes = r.fuentes.length
      ? `<div class="fuentes">Fuente: ${r.fuentes.map((u) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace("https://infortecr.edu.co", ""))}</a>`).join(" ")}</div>`
      : "";
    burbuja("bot", `<span class="modo">${esc(etiqueta + origen)}</span><p>${esc(r.respuesta)}</p>${fuentes}`);
  } catch (err) {
    document.querySelector(".bot.pensando")?.remove();
    burbuja("bot", "No pude responder en este momento.");
  }
});

cargar();
setInterval(cargar, 30000);
