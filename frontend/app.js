const $ = id => document.getElementById(id);
const state = {
  token: localStorage.getItem("pmm_token") || "",
  user: JSON.parse(localStorage.getItem("pmm_user") || "null"),
  organizerId: Number(localStorage.getItem("pmm_org_id")) || null, // ← ДОБАВИТЬ
  published: [],
  drafts: [],
  registrations: [],
  merch: [],
  orders: [],
  cart: JSON.parse(localStorage.getItem("pmm_cart") || "[]"),
  scanner: null
};
const API = `${location.protocol}//${location.hostname}:8000`;
const ui = {
  toast: $("toast"), headerGuest: $("headerGuest"), headerUser: $("headerUser"),
  headerUserEmail: $("headerUserEmail"), headerUserRole: $("headerUserRole"), headerUserPoints: $("headerUserPoints"),
  showLoginTab: $("showLoginTab"), showRegisterTab: $("showRegisterTab"), logoutBtn: $("logoutBtn"),
  authPanel: $("authPanel"), loginForm: $("loginForm"), registerForm: $("registerForm"),
  catalogPanel: $("catalogPanel"), eventsGrid: $("eventsGrid"),
  participantPanels: $("participantPanels"), registrationsList: $("registrationsList"), historyList: $("historyList"),
  statRegistered: $("statRegistered"), statAttended: $("statAttended"), statSales: $("statSales"), ordersList: $("ordersList"),
  merchPanel: $("merchPanel"), merchGrid: $("merchGrid"), cartList: $("cartList"),
  organizerPanels: $("organizerPanels"), organizerProfilePanel: $("organizerProfilePanel"),
  organizerProfileForm: $("organizerProfileForm"), eventCreateForm: $("eventCreateForm"), merchCreateForm: $("merchCreateForm"),
  organizerEventsList: $("organizerEventsList"), organizerMerchList: $("organizerMerchList"),
  scanResult: $("scanResult"), modalOverlay: $("modalOverlay"), modalContent: $("modalContent"), closeModalBtn: $("closeModalBtn")
};

/* ================= UTILS ================= */
function showToast(msg, err = false) {
  if (!ui.toast) return;
  ui.toast.textContent = msg;
  ui.toast.classList.toggle("error", err);
  ui.toast.classList.add("show");
  setTimeout(() => ui.toast.classList.remove("show"), 3000);
}
function saveState() {
  localStorage.setItem("pmm_token", state.token);
  localStorage.setItem("pmm_user", JSON.stringify(state.user));
  localStorage.setItem("pmm_cart", JSON.stringify(state.cart));
  if (state.organizerId) localStorage.setItem("pmm_org_id", state.organizerId); // ← ДОБАВИТЬ
}
function pts(v) { return `${Number(v||0).toLocaleString("ru-RU")} баллов`; }
function fmt(d) { return new Date(d).toLocaleString("ru-RU"); }
function isOrg() { return !!state.user && ["organizer", "admin"].includes(state.user.role); }
async function api(path, opts = {}, blob = false) {
  const h = { ...(opts.headers||{}) };
  if (!(opts.body instanceof FormData)) h["Content-Type"] = "application/json";
  if (state.token) h.Authorization = `Bearer ${state.token}`;
  const r = await fetch(`${API}${path}`, { ...opts, headers: h });
  if (!r.ok) {
    let m = `Ошибка ${r.status}`;
    try { const b = await r.json(); m = Array.isArray(b.detail) ? b.detail.map(x=>x.msg).join(", ") : b.detail; } catch {}
    throw new Error(m);
  }
  if (r.status === 204) return null;
  return blob ? r.blob() : r.json();
}
function openModal(html) { ui.modalContent.innerHTML = html; ui.modalOverlay?.classList.remove("hidden"); }
function closeModal() { ui.modalOverlay?.classList.add("hidden"); if(ui.modalContent) ui.modalContent.innerHTML = ""; }
if(ui.closeModalBtn) ui.closeModalBtn.onclick = closeModal;
if(ui.modalOverlay) ui.modalOverlay.onclick = e => { if (e.target === ui.modalOverlay) closeModal(); };

/* ================= LAYOUT ================= */
// FIX: Безопасное переключение видимости
const toggleUI = (el, cond) => el?.classList.toggle("hidden", cond);

function setAuthTab(tab) {
  const login = tab === "login";
  toggleUI(ui.loginForm, !login);
  toggleUI(ui.registerForm, login);
  ui.showLoginTab?.classList.toggle("btn-ghost", login);
  ui.showRegisterTab?.classList.toggle("btn-ghost", !login);
}
function setLayout() {
  const auth = !!state.user;
  const org = isOrg();
  
  toggleUI(ui.headerGuest, auth);
  toggleUI(ui.headerUser, !auth);
  toggleUI(ui.authPanel, auth);
  toggleUI(ui.catalogPanel, !auth);
  toggleUI(ui.participantPanels, !auth || org);
  toggleUI(ui.merchPanel, !auth || org);
  toggleUI(ui.organizerPanels, !org);
  toggleUI(ui.organizerProfilePanel, !auth || org);
  
  if (auth) {
    if(ui.headerUserEmail) ui.headerUserEmail.textContent = state.user.email;
    if(ui.headerUserRole) ui.headerUserRole.textContent = org ? "Организатор" : "Участник";
    if(ui.headerUserPoints) ui.headerUserPoints.textContent = pts(state.user.points);
  }
}

/* ================= RENDER ================= */
function renderEvents() {
  const org = isOrg();
  const userId = state.user?.id != null ? String(state.user.id) : "";
  const myRegIds = new Set(state.registrations.filter(r => r.status === "active").map(r => r.event_id));
  const list = state.published.filter(e => e.status === "published" && e.status !== "cancelled");
  
  const visible = org ? list.filter(e => String(e.organizer_id) === String(state.organizerId)) : list;

  ui.eventsGrid.innerHTML = visible.map(e => {
    const past = new Date(e.date).getTime() < Date.now();
    const isRegistered = myRegIds.has(e.id);
    let btns = "";
    if (org) {
      btns = `
        <button class="btn btn-ghost btn-icon" data-edit="${e.id}" title="Редактировать">✏️</button>
        <button class="btn btn-danger btn-icon" data-del="${e.id}" title="Удалить">🗑️</button>
      `;
    } else {
      const disabled = past || isRegistered;
      const label = past ? "Завершено" : (isRegistered ? "Вы уже записаны" : "Регистрация");
      btns = `<button class="btn ${disabled ? "btn-ghost" : ""}" data-reg="${e.id}" ${disabled ? "disabled" : ""}>${label}</button>`;
    }
    return `<article class="card" data-id="${e.id}">
      <h3>${e.title}</h3>
      <p class="muted">${fmt(e.date)} • ${e.location}</p>
      <p>${(e.description||"").slice(0,110)}${(e.description||"").length>110?"...":""}</p>
      <div class="row">
        <span class="muted">${e.city||"—"} / ${e.topic||"—"}</span>
        ${btns}
      </div>
    </article>`;
  }).join(" ") || `<p class="hint">${org ? 'Нет созданных событий' : 'Нет опубликованных событий'}</p>`;
}

function renderCreatedEvents() {
  if (!state.user) return;
  const userId = state.user?.id != null ? String(state.user.id) : "";
  const all = [...state.drafts, ...state.published.filter(e => String(e.organizer_id) === String(state.organizerId))];
  ui.organizerEventsList.innerHTML = all.map(e => {
    const past = new Date(e.date).getTime() < Date.now();
    let btns = "";
    if (e.status === "draft") {
      btns = `
        <button class="btn btn-ghost btn-icon" data-edit="${e.id}" title="Редактировать">✏️</button>
        <button class="btn" data-pub="${e.id}">Опубликовать</button>
        <button class="btn btn-danger btn-icon" data-del="${e.id}" title="Удалить">🗑️</button>
      `;
    } else if (e.status === "published" && !past) {
      btns = `
        <button class="btn btn-ghost btn-icon" data-edit="${e.id}" title="Редактировать">✏️</button>
        <button class="btn btn-ghost" data-cancel="${e.id}">Отменить</button>
      `;
    } else {
      btns = `<span class="chip">${e.status}</span>`;
    }
    return `<article class="card">
      <div class="row"><strong>${e.title}</strong><span class="chip">${e.status}</span></div>
      <p class="muted">${fmt(e.date)} • ${e.location} • Лимит: ${e.capacity}</p>
      <div class="row">${btns}</div>
    </article>`;
  }).join(" ") || `<p class="hint">События ещё не созданы</p>`;
}

function renderRegs() {
  if (!state.user) { if(ui.registrationsList) ui.registrationsList.innerHTML = ""; if(ui.historyList) ui.historyList.innerHTML = ""; return; }
  const map = new Map(state.published.concat(state.drafts).map(e=>[e.id,e]));
  const active = state.registrations.filter(r=>r.status==="active");
  const hist = state.registrations.filter(r=>r.status==="attended");
  
  ui.registrationsList.innerHTML = active.map(r => {
    const ev = map.get(r.event_id);
    const evDate = ev ? new Date(ev.date) : null;
    const canCancel = evDate && (evDate.getTime() - Date.now() > 7200000);
    return `<article class="card">
      <h3>${ev?.title||"Событие #"+r.event_id}</h3>
      <p class="muted">Статус: ${r.status}</p>
      <div class="row">
        <button class="btn btn-ghost" data-toggle-qr="${r.id}">Показать QR</button>
        <button class="btn btn-ghost" data-cancel-reg="${r.id}" ${canCancel?"":"disabled"}>Отменить</button>
      </div>
    </article>`;
  }).join(" ") || `<p class="hint">Нет активных билетов</p>`;

  ui.historyList.innerHTML = hist.map(r => {
    const ev = map.get(r.event_id);
    return `<article class="card"><strong>${ev?.title||"Событие #"+r.event_id}</strong><p class="muted">Посещено</p></article>`;
  }).join(" ") || `<p class="hint">История пуста</p>`;
}

function renderMerch() {
  ui.merchGrid.innerHTML = state.merch.filter(i=>i.is_active).map(i => {
    const inC = state.cart.find(c=>c.id===i.id);
    return `<article class="card">
      <h3>${i.name}</h3><p>${i.description||"Без описания"}</p>
      <p class="muted">${i.category||"—"} • Остаток: ${i.stock}</p>
      <div class="row"><strong>${pts(i.price)}</strong>
        <button class="btn" data-add="${i.id}" ${i.stock<=0?"disabled":""}>${inC?`В корзине (${inC.quantity})`:"В корзину"}</button>
      </div>
    </article>`;
  }).join(" ") || `<p class="hint">Товары не найдены</p>`;
}

function renderCart() {
  if (!state.cart.length) { ui.cartList.innerHTML = `<p class="hint">Корзина пуста</p>`; return; }
  let total = 0;
  let html = state.cart.map(c => {
    const item = state.merch.find(m=>m.id===c.id);
    if (!item) return "";
    const sub = item.price * c.quantity;
    total += sub;
    return `<article class="card"><div class="row"><div><strong>${item.name}</strong><p class="muted">${pts(item.price)} × ${c.quantity} = <b>${pts(sub)}</b></p></div><button class="btn btn-ghost" data-rm="${c.id}">Удалить</button></div></article>`;
  }).join("");
  html += `<div class="card" style="border-color:var(--accent); margin-top:8px"><div class="row"><strong>Итого к оплате:</strong><span class="chip chip-accent">${pts(total)}</span></div></div>`;
  ui.cartList.innerHTML = html;
}

function renderOrders() {
  if (!state.user) { ui.ordersList.innerHTML = ""; return; }
  ui.ordersList.innerHTML = state.orders.map(o => `<article class="card"><div class="row"><strong>Заказ #${o.id}</strong><span class="muted">${o.status}</span></div><p class="muted">${fmt(o.created_at)}</p><p>Сумма: ${pts(o.total_price)}</p></article>`).join("") || `<p class="hint">Заказов нет</p>`;
}

function renderOrgMerch() {
  ui.organizerMerchList.innerHTML = state.merch.map(i => `
    <article class="card"><div class="row"><strong>${i.name}</strong><span class="chip">${i.is_active?"active":"архив"}</span></div>
    <p class="muted">${i.stock} шт • ${pts(i.price)}</p>
    <div class="row"><button class="btn btn-ghost btn-icon" data-edit-m="${i.id}" title="Изменить">✏️</button>
    <button class="btn btn-ghost" data-arc="${i.id}" ${!i.is_active?"disabled":""}>Архивировать</button></div></article>
  `).join("") || `<p class="hint">Товаров нет</p>`;
}

function refreshStats() {
  if (!state.user) return;
  const att = state.registrations.filter(r=>r.status==="attended").length;
  if(ui.statRegistered) ui.statRegistered.textContent = state.registrations.length;
  if(ui.statAttended) ui.statAttended.textContent = att;
  if(ui.statSales) ui.statSales.textContent = pts(state.orders.reduce((s,o)=>s+Number(o.total_price||0),0));
}

/* ================= LOADERS ================= */
async function loadMe() {
  if (!state.token) { state.user = null; setLayout(); return; }
  try { state.user = await api("/api/v1/auth/me"); } catch { state.token=""; state.user=null; showToast("Сессия истекла", true); }
  saveState(); setLayout();
}
async function loadEvents() {
  const p = new URLSearchParams();
  if ($("filterCity")?.value.trim()) p.set("city", $("filterCity").value.trim());
  if ($("filterTopic")?.value.trim()) p.set("topic", $("filterTopic").value.trim());
  if ($("filterDateFrom")?.value) p.set("date_from", $("filterDateFrom").value);
  if ($("filterDateTo")?.value) p.set("date_to", `${$("filterDateTo").value}T23:59:59`);
  state.published = await api(`/api/v1/events${p.toString()?"?"+p:""}`);
  renderEvents(); renderCreatedEvents();
}
async function loadRegs() { if(!state.user){state.registrations=[];renderRegs();return;} state.registrations=await api("/api/v1/registrations/my"); renderRegs(); }
async function loadMerch() { const c=$("merchCategory")?.value.trim(); state.merch=await api(`/api/v1/merch${c?"?category="+c:""}`); renderMerch(); renderCart(); renderOrgMerch(); }
async function loadOrders() { if(!state.user){state.orders=[];renderOrders();return;} state.orders=await api("/api/v1/orders/my"); renderOrders(); }
async function reload() { await loadMe(); await Promise.all([loadEvents(), loadMerch()]); if(state.user) await Promise.all([loadRegs(), loadOrders()]); refreshStats(); }

/* ================= SCANNER ================= */
async function scanQR(code) {
  const box = $("scanner");
  if(box) { box.style.borderColor = ""; box.style.background = ""; }
  ui.scanResult.innerHTML = `<p class="hint">Обработка...</p>`;
  try {
    const res = await api("/api/v1/registrations/scan", { method: "POST", body:JSON.stringify({qr_code:code}) });
    if(box) { box.style.borderColor = "var(--accent-2)"; box.style.background = "rgba(44,200,164,0.15)"; }
    ui.scanResult.innerHTML = `<article class="card" style="border-color:var(--accent-2)"><strong>✅ Успешно</strong><p class="muted">Участник ${res.user_id} отмечен. +${res.points_awarded} баллов</p></article>`;
    showToast("QR обработан"); await reload();
  } catch(e) {
    if(box) { box.style.borderColor = "var(--danger)"; box.style.background = "rgba(255,90,90,0.15)"; }
    ui.scanResult.innerHTML = `<article class="card" style="border-color:var(--danger)"><strong>❌ Ошибка</strong><p class="muted">${e.message}</p></article>`;
    showToast(e.message, true);
  }
}

/* ================= EDIT MODAL ================= */
function openEditEventModal(ev) {
  openModal(`<h2>Редактирование события</h2>
    <form id="editEvForm" class="form-stack">
      <input type="text" name="title" value="${ev.title}" required>
      <input type="datetime-local" name="date" value="${ev.date.slice(0,16)}" required>
      <input type="text" name="location" value="${ev.location}" required>
      <input type="number" name="capacity" value="${ev.capacity}" required>
      <input type="text" name="city" value="${ev.city||""}">
      <input type="text" name="topic" value="${ev.topic||""}">
      <textarea name="description">${ev.description||""}</textarea>
      <button type="submit" class="btn full-width">Сохранить изменения</button>
    </form>`);
  $("editEvForm").onsubmit = async e => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const updated = await api(`/api/v1/events/${ev.id}`, { method: "PUT", body:JSON.stringify({
      title:fd.get("title"), date:new Date(fd.get("date")).toISOString(), location:fd.get("location"), city:fd.get("city"), topic:fd.get("topic"), capacity:+fd.get("capacity"), description:fd.get("description")
    })});
    const idx = state.published.findIndex(x=>x.id===updated.id);
    if (idx !== -1) state.published[idx] = updated;
    else {
      const idxD = state.drafts.findIndex(x=>x.id===updated.id);
      if (idxD !== -1) state.drafts[idxD] = updated;
    }
    closeModal(); renderEvents(); renderCreatedEvents(); showToast("Обновлено");
  };
}

/* ================= BIND ================= */
function bind() {
  ui.showLoginTab.onclick = () => setAuthTab("login");
  ui.showRegisterTab.onclick = () => setAuthTab("register");
  ui.loginForm.onsubmit = async e => {
    e.preventDefault(); const fd = new FormData(e.target);
    try { const t = await api("/api/v1/auth/login", {method: "POST", body:JSON.stringify({email:fd.get("email"), password:fd.get("password")})});
      state.token = t.access_token; saveState(); await reload(); showToast("Вы вошли"); e.target.reset();
    } catch(err) { showToast(err.message, true); }
  };
  ui.registerForm.onsubmit = async e => {
    e.preventDefault(); const fd = new FormData(e.target);
    try { await api("/api/v1/auth/register", {method: "POST", body:JSON.stringify({name:fd.get("name"), email:fd.get("email"), password:fd.get("password")})});
      showToast("Регистрация успешна. Проверьте почту."); setAuthTab("login"); e.target.reset();
    } catch(err) { showToast(err.message, true); }
  };
  ui.logoutBtn.onclick = () => { state.token=""; state.user=null; state.cart=[]; saveState(); reload(); showToast("Вы вышли"); };
  $("refreshEvents").onclick = loadEvents;
  $("applyEventFilters").onclick = loadEvents;
  $("refreshRegs").onclick = () => { loadRegs(); loadOrders(); refreshStats(); };
  $("refreshDashboard").onclick = () => { loadRegs(); loadOrders(); refreshStats(); showToast("Метрики обновлены"); };
  $("applyMerchFilter").onclick = loadMerch;

  ui.eventsGrid.onclick = async e => {
    const reg = e.target.closest("[data-reg]");
    if (reg) {
      if (!state.user) return showToast("Войдите для регистрации", true);
      if (state.registrations.some(r => r.event_id == reg.dataset.reg && r.status === "active")) return showToast("Вы уже зарегистрированы", true);
      try { await api(`/api/v1/events/${reg.dataset.reg}/register`, {method: "POST"}); await loadRegs(); renderEvents(); refreshStats(); showToast("Вы зарегистрированы"); } catch(err) { showToast(err.message, true); }
      return;
    }
    const edit = e.target.closest("[data-edit]");
    if (edit) {
      const ev = state.published.find(x=>x.id==edit.dataset.edit) || state.drafts.find(x=>x.id==edit.dataset.edit);
      if (ev) openEditEventModal(ev); return;
    }
    const del = e.target.closest("[data-del]");
    if (del) {
      try { await api(`/api/v1/events/${del.dataset.del}`, {method: "DELETE"});
        state.published = state.published.filter(x=>x.id!=del.dataset.del);
        state.drafts = state.drafts.filter(x=>x.id!=del.dataset.del);
        renderCreatedEvents(); renderEvents(); showToast("Удалено");
      } catch(err) { showToast(err.message, true); } return;
    }
  };

  ui.registrationsList.onclick = async e => {
    const toggle = e.target.closest("[data-toggle-qr]");
    if (toggle) {
      openModal(`<h2>Ваш QR-код</h2><div id="modal-qr-container" style="text-align:center; min-height:200px;"><p class="hint">Загрузка...</p></div>`);
      const container = document.getElementById("modal-qr-container");
      try {
        const b = await api(`/api/v1/registrations/${toggle.dataset.toggleQr}/qr`, {}, true);
        container.innerHTML = `<img src="${URL.createObjectURL(b)}" alt="QR" class="modal-qr"><p class="hint" style="margin-top:12px;">Покажите этот код на входе</p>`;
      } catch(err) { container.innerHTML = `<p class="hint" style="color:var(--danger)">${err.message}</p>`; }
      return;
    }
    const can = e.target.closest("[data-cancel-reg]");
    if (can) {
      try { await api(`/api/v1/registrations/${can.dataset.cancelReg}`, {method: "DELETE"}); await loadRegs(); renderEvents(); refreshStats(); showToast("Отменено"); } catch(err) { showToast(err.message, true); }
    }
  };

  ui.merchGrid.onclick = e => {
    const btn = e.target.closest("[data-add]"); if(!btn) return;
    if(!state.user) return showToast("Войдите для покупок", true);
    const id=+btn.dataset.add; const row=state.cart.find(c=>c.id===id);
    row ? row.quantity++ : state.cart.push({id, quantity:1}); saveState(); renderCart(); showToast("Добавлено");
  };
  ui.cartList.onclick = e => {
    const btn = e.target.closest("[data-rm]");
    if(btn) { state.cart=state.cart.filter(c=>c.id!==+btn.dataset.rm); saveState(); renderCart(); }
  };
  $("checkoutBtn").onclick = async () => {
    if(!state.user) return showToast("Войдите для заказа", true);
    if(!state.cart.length) return showToast("Корзина пуста", true);
    try { await api("/api/v1/orders", {method: "POST", body:JSON.stringify({items:state.cart.map(i=>({merch_item_id:i.id, quantity:i.quantity}))})});
      state.cart=[]; saveState(); renderCart(); await loadOrders(); await loadMe(); refreshStats(); showToast("Заказ создан");
    } catch(err) { showToast(err.message, true); }
  };
  ui.organizerProfileForm.onsubmit = async e => {
    e.preventDefault(); const fd=new FormData(e.target);
    try { 
      const org = await api("/api/v1/auth/organizer-profile", {method: "POST", body:JSON.stringify({display_name:fd.get("display_name"), organization:fd.get("organization")||""})});
      state.organizerId = org.id; // ← Сохраняем ID профиля
      saveState();
      await loadMe(); showToast("Профиль создан"); 
    } catch(err) { showToast(err.message, true); }
  };
  ui.eventCreateForm.onsubmit = async e => {
    e.preventDefault(); const fd=new FormData(e.target);
    try {
      const c = await api("/api/v1/events", {method: "POST", body:JSON.stringify({title:fd.get("title"), description:fd.get("description")||"", date:new Date(fd.get("date")).toISOString(), location:fd.get("location"), city:fd.get("city")||"", topic:fd.get("topic")||"", capacity:+fd.get("capacity")})});
      if (fd.get("publish_now")) {
        await api(`/api/v1/events/${c.id}`, { method: "PUT", body: JSON.stringify({ status: "published" }) });
        await loadEvents();
      } else {
        state.drafts.push({ ...c, status: "draft" });
        renderCreatedEvents();
        renderEvents();
      }
      e.target.reset();
      renderCreatedEvents(); 
      renderEvents(); // Обновляем UI (для черновика)
      showToast("Событие сохранено");
    } catch(err) { showToast(err.message, true); }
  };
  ui.organizerEventsList.onclick = async e => {
    const edit = e.target.closest("[data-edit]");
    if (edit) {
      const ev = state.published.find(x=>x.id==edit.dataset.edit) || state.drafts.find(x=>x.id==edit.dataset.edit);
      if (ev) openEditEventModal(ev); return;
    }
    const del = e.target.closest("[data-del]");
    if (del) {
      try { await api(`/api/v1/events/${del.dataset.del}`, {method: "DELETE"});
        state.published = state.published.filter(x=>x.id!=del.dataset.del);
        state.drafts = state.drafts.filter(x=>x.id!=del.dataset.del);
        renderCreatedEvents(); renderEvents(); showToast("Удалено");
      } catch(err) { showToast(err.message, true); } return;
    }
    const pub = e.target.closest("[data-pub]");
    if (pub) {
      const id = pub.dataset.pub;
      try {
        // 1. Публикуем на сервере
        const updated = await api(`/api/v1/events/${id}`, { method: "PUT", body: JSON.stringify({ status: "published" }) });
        
        // 2. Безопасно удаляем из черновиков (приводим к строке)
        state.drafts = state.drafts.filter(d => String(d.id) !== String(id));
        
        // 3. Добавляем в published локально, чтобы не ждать повторного запроса
        if (!state.published.some(p => String(p.id) === String(id))) {
          state.published.push(updated);
        }
        
        // 4. Синхронизируем с сервером и перерисовываем
        await loadEvents();
        showToast("Опубликовано");
      } catch(err) { showToast(err.message, true); }
      return;
    }
    const can = e.target.closest("[data-cancel]");
    if(can) { 
      try { 
        const updated = await api(`/api/v1/events/${can.dataset.cancel}`, {method: "PUT", body:JSON.stringify({status: "cancelled"})});
        const idx = state.published.findIndex(x=>x.id==can.dataset.cancel);
        if(idx!==-1) state.published[idx] = updated;
        renderCreatedEvents(); renderEvents(); showToast("Отменено"); 
      } catch(err){showToast(err.message,true);} return; 
    }
  };
  ui.merchCreateForm.onsubmit = async e => {
    e.preventDefault(); const fd=new FormData(e.target); const img=fd.get("image");
    try {
      const item = await api("/api/v1/merch", {method: "POST", body:JSON.stringify({name:fd.get("name"), description:fd.get("description")||"", price:+fd.get("price"), stock:+fd.get("stock"), category:fd.get("category")||""})});
      if(img?.size>0) { const f=new FormData(); f.append("file", img); await api(`/api/v1/merch/${item.id}/image`, {method: "POST", body:f}); }
      e.target.reset(); await loadMerch(); showToast("Товар добавлен");
    } catch(err) { showToast(err.message, true); }
  };
  ui.organizerMerchList.onclick = async e => {
    const arc = e.target.closest("[data-arc]"); 
    if(arc){ try{await api(`/api/v1/merch/${arc.dataset.arc}`,{method: "DELETE"}); await loadMerch(); showToast("Архивировано");}catch(err){showToast(err.message,true);} return; }
    const em = e.target.closest("[data-edit-m]"); 
    if(em){
      const it = state.merch.find(x=>x.id==em.dataset.editM);
      if(it) openModal(`<h2>Редактирование товара</h2><form id="editMForm" class="form-stack"><input type="text" name="name" value="${it.name}" required><input type="number" name="price" value="${it.price}" step="1" required><input type="number" name="stock" value="${it.stock}" required><input type="text" name="category" value="${it.category||""}"><textarea name="description">${it.description||""}</textarea><button type="submit" class="btn full-width">Сохранить</button></form>`);
      $("editMForm").onsubmit = async ev => { 
        ev.preventDefault(); const fd=new FormData(ev.target); 
        const updated = await api(`/api/v1/merch/${it.id}`, {method: "PUT", body:JSON.stringify({name:fd.get("name"), price:+fd.get("price"), stock:+fd.get("stock"), category:fd.get("category"), description:fd.get("description")})});
        const idx = state.merch.findIndex(x=>x.id===updated.id);
        if(idx!==-1) state.merch[idx] = updated;
        closeModal(); renderMerch(); renderOrgMerch(); showToast("Обновлено"); 
      };
    }
  };
  $("startScannerBtn").onclick = async () => {
    if(!window.Html5Qrcode) return showToast("Библиотека не загружена", true);
    if(state.scanner) return;
    state.scanner = new Html5Qrcode("scanner");
    try { await state.scanner.start({facingMode: "environment"}, {fps:10, qrbox:{width:220,height:220}}, scanQR); showToast("Камера запущена"); } catch(e) { state.scanner=null; showToast(e.message, true); }
  };
  $("stopScannerBtn").onclick = async () => { if(!state.scanner) return; try{await state.scanner.stop(); await state.scanner.clear(); state.scanner=null; showToast("Камера остановлена");}catch(e){showToast(e.message,true);} };
}
async function init() { bind(); setAuthTab("login"); await reload(); }
init();